"""Run pre-registration family2 v1.0 on DEVELOPMENT only. Verifies lock + code first."""
import sys, glob, json, time, itertools, hashlib
import numpy as np, pandas as pd
from datetime import date
ROOT = "/home/claude/forex_research"; sys.path.insert(0, ROOT)
from forex_study.bars import load_pair
from forex_study.cond import HYPS, entries_for, build_panel_cond
from forex_study.sim import simulate_cell, resolve_entry_idx, PIP, AMBIGUOUS, DISCARD
from forex_study.stats import maxt_bootstrap
OUT = "/home/claude/results_dev_f2"; DATA = "/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"
import os; os.makedirs(OUT, exist_ok=True)
lp = f"{ROOT}/preregistration/family2_v1.0_LOCKED.json"; raw = open(lp).read(); pre = json.loads(raw)
assert hashlib.sha256(raw.encode()).hexdigest() == open(lp.replace(".json", ".sha256")).read().split()[0], "LOCK HASH MISMATCH"
for k, v in pre["code_sha256"].items(): assert hashlib.sha256(open(f"{ROOT}/{k}", "rb").read()).hexdigest() == v, f"CODE CHANGED: {k}"
ev = np.load(f"{ROOT}/calendar/events_tier1_epoch_min.npy")
assert hashlib.sha256(ev.tobytes()).hexdigest() == pre["news"]["events_array_sha256"]
print("lock, code and event hashes verified; trials", pre["trial_count"], flush=True)
H_IDS, PAIRS = pre["hypotheses"], pre["pairs"]; T_, S_, HZ = pre["targets_pips"], pre["stops_pips"], pre["horizons_minutes"]
d0, d1 = date(2020, 1, 1), date(2023, 12, 31); t0 = time.time()
bars = {p: load_pair(p, sorted(glob.glob(DATA + f"*{p.lower()}_1m_20*.csv")), stage="development") for p in PAIRS}
print(f"loaded [{time.time()-t0:.0f}s]", flush=True)

def panel(mode, markup=0.7, slip=0.2):
    keys, cols, amb = [], [], []
    for p in PAIRS:
        ords, k, X, codes = build_panel_cond(bars[p], p, H_IDS, T_, S_, HZ, markup, d0, d1, ev, news_mode=mode, slippage_pips=slip)
        keys += k; cols.append(X); amb += [(codes[kk] == AMBIGUOUS).sum() / max(1, ((codes[kk] != DISCARD) & (codes[kk] != 9)).sum()) for kk in k]
    return keys, np.hstack(cols), np.array(amb)

keys, X, amb = panel("exclude")
keep = ~np.isnan(X).all(1); res = maxt_bootstrap(X[keep], B=pre["bootstrap"]["B"], mean_block=5, min_n=300, seed=pre["bootstrap"]["seed"])
print(f"primary + bootstrap [{time.time()-t0:.0f}s]", flush=True)

# direction-shuffle placebo: same entries, long and short both simulated, random direction per trade
rng = np.random.default_rng(pre["placebo"]["seed"]); p90 = {}
for p in PAIRS:
    for hid in H_IDS:
        e = entries_for(bars[p], p, HYPS[hid], d0, d1, ev); sel = ~e["news"]
        idx = resolve_entry_idx(bars[p].a, e["idx"][sel]) if sel.any() else e["idx"][sel]
        for T, S, H in itertools.product(T_, S_, HZ):
            if len(idx) == 0: p90[(p, hid, T, S, H)] = np.nan; continue
            L = simulate_cell(bars[p].a, idx, "long", T, S, H, PIP[p], 0.7, slippage_pips=0.2).net_r["primary"]
            Sh = simulate_cell(bars[p].a, idx, "short", T, S, H, PIP[p], 0.7, slippage_pips=0.2).net_r["primary"]
            ok = ~np.isnan(L) & ~np.isnan(Sh); L, Sh = L[ok], Sh[ok]
            coin = rng.random((pre["placebo"]["draws"], len(L))) < 0.5
            m = np.where(coin, L, Sh).mean(1); p90[(p, hid, T, S, H)] = np.percentile(m, 90)
print(f"placebo [{time.time()-t0:.0f}s]", flush=True)

df = pd.DataFrame(keys, columns=["pair", "hyp", "T", "S", "H"])
for c in ("n", "mean", "se", "t", "p_unadj", "p_adj", "q_bh"): df[c if c != "mean" else "mean_net_R"] = res[c]
df["placebo_p90"] = [p90[k] for k in keys]; df["ambiguous_share"] = amb
df["pass_dev"] = (df.n >= 300) & (df.mean_net_R > 0) & (df.p_adj < 0.05) & (df.mean_net_R > df.placebo_p90)
df.to_csv(f"{OUT}/primary_cells_f2.csv", index=False)
print("\n=== FAMILY 2 PRIMARY (development 2020-2023, news-excluded, scenario B) ===")
print(f"cells {len(df)} | n>=300: {(df.n>=300).sum()} | positive mean: {(df.mean_net_R>0).sum()} | unadj p<0.05: {(df.p_unadj<0.05).sum()} | ADJ p<0.05: {(df.p_adj<0.05).sum()} | p_adj<0.10: {(df.p_adj<0.10).sum()}")
print(f"DEVELOPMENT SURVIVORS: {int(df.pass_dev.sum())} | median mean R {df.mean_net_R.median():+.3f} | best {df.mean_net_R.max():+.3f} | median n {int(df.n.median())}")
print("\nTop 12 by t:"); print(df.sort_values("t", ascending=False).head(12).round(4).to_string(index=False))
print("\nBy hypothesis:"); print(df.groupby("hyp").agg(n=("n", "median"), mean_R=("mean_net_R", "mean"), best=("mean_net_R", "max")).round(3).to_string())
# reporting-only
rows = []
for name, (mode, mk, sl) in {"news_excluded_B": ("exclude", 0.7, 0.2), "all_days_B": ("all", 0.7, 0.2), "news_only_B": ("only", 0.7, 0.2),
                             "excl_A_raw": ("exclude", 0.0, 0.2), "excl_C_1.3": ("exclude", 1.3, 0.2), "excl_slip0.5": ("exclude", 0.7, 0.5)}.items():
    _, XX, _ = panel(mode, mk, sl); mm = np.nanmean(XX, axis=0)
    rows.append(dict(scenario=name, mean_of_cells=round(float(np.nanmean(mm)), 4), share_pos=round(float(np.nanmean(mm > 0)), 3), best=round(float(np.nanmax(mm)), 4)))
s = pd.DataFrame(rows); s.to_csv(f"{OUT}/sensitivities_reporting_only_f2.csv", index=False)
print("\n=== REPORTING-ONLY ==="); print(s.to_string(index=False))
json.dump({"lock": hashlib.sha256(raw.encode()).hexdigest(), "survivors": int(df.pass_dev.sum()), "days": int(keep.sum())}, open(f"{OUT}/run_metadata_f2.json", "w"), indent=2)
print(f"TOTAL {time.time()-t0:.0f}s")
