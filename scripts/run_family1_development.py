"""Run pre-registration family1 v1.2 on the DEVELOPMENT stage only. Verifies the lock first."""
import sys, glob, json, time, itertools, hashlib, os
import numpy as np, pandas as pd
from datetime import date
ROOT = "/home/claude/forex_research"; sys.path.insert(0, ROOT)
from forex_study.bars import load_pair
from forex_study.panel import build_panel
from forex_study.stats import maxt_bootstrap
from forex_study.sim import AMBIGUOUS, DISCARD, TARGET, STOP, TIMEOUT

OUT = "/home/claude/results_dev"; DATA = "/mnt/user-data/attachments/a6083973-6cf1-5610-be2d-c25be6c0264c/"
lock_path = f"{ROOT}/preregistration/family1_v1.2_LOCKED.json"
raw = open(lock_path).read(); pre = json.loads(raw)
want = open(lock_path.replace(".json", ".sha256")).read().split()[0]
assert hashlib.sha256(raw.encode()).hexdigest() == want, "LOCK FILE HASH MISMATCH"
for k, v in pre["code_sha256"].items():
    assert hashlib.sha256(open(f"{ROOT}/{k}", "rb").read()).hexdigest() == v, f"CODE CHANGED SINCE LOCK: {k}"
print("lock + code hashes verified; trial_count", pre["trial_count"], flush=True)

PAIRS = pre["data"]["pairs"]; STARTS = pre["entry_start_times_new_york_clock"]
GRID = dict(directions=pre["directions"], targets=pre["targets_pips"], stops=pre["stops_pips"], horizons=pre["horizons_minutes"])
d0, d1 = date(2020, 1, 1), date(2023, 12, 31)
t0 = time.time(); bars = {}
for p in PAIRS:
    files = sorted(glob.glob(DATA + f"*{p.lower()}_1m_20*.csv"))
    bars[p] = load_pair(p, files, stage="development")        # holdout/validation rows are never loaded
    print(p, "loaded dev rows:", int(np.sum(~np.isnan(bars[p].a['bid_o']))), f"[{time.time()-t0:.0f}s]", flush=True)

def panel_all(starts, markup, slip=0.2, mode="primary"):
    keys, cols, amb = [], [], []
    for p in PAIRS:
        mk = markup[p] if isinstance(markup, dict) else markup
        ords, k, X, codes = build_panel(bars[p], p, starts, markup_pips=mk, d0=d0, d1=d1, slippage_pips=slip, mode=mode, **GRID)
        keys += k; cols.append(X); amb += [(codes[kk] == AMBIGUOUS).sum() / max(1, (codes[kk] != DISCARD).sum()) for kk in k]
    return ords, keys, np.hstack(cols), np.array(amb)

# ---------- PRIMARY (scenario B, +0.7 pips markup, slippage 0.2) ----------
ords, keys, X, amb = panel_all(STARTS, 0.7)
keep = ~np.isnan(X).all(1); Xk = X[keep]
print("cells", len(keys), "| trading days in panel", Xk.shape[0], f"[{time.time()-t0:.0f}s]", flush=True)
res = maxt_bootstrap(Xk, B=10000, mean_block=5, min_n=300, seed=20261214)
print(f"bootstrap done [{time.time()-t0:.0f}s]", flush=True)

# ---------- PLACEBO (40 arbitrary start times, development only) ----------
pl_starts = {f"P_{h.replace(':','')}": h for h in pre["placebo"]["starts_new_york_clock"]}
_, pkeys, PX, _ = panel_all(pl_starts, 0.7)
pmean = np.nanmean(PX, axis=0)
pl = {}
for k, m in zip(pkeys, pmean): pl.setdefault((k[0],) + k[2:], []).append(m)
p90 = np.array([np.nanpercentile(pl[(k[0],) + k[2:]], 90) for k in keys])
print(f"placebo done [{time.time()-t0:.0f}s]", flush=True)

df = pd.DataFrame(keys, columns=["pair", "start", "dir", "T", "S", "H"])
df["n"] = res["n"]; df["mean_net_R"] = res["mean"]; df["se"] = res["se"]; df["t"] = res["t"]
df["p_unadj"] = res["p_unadj"]; df["p_adj"] = res["p_adj"]; df["q_bh"] = res["q_bh"]; df["placebo_p90"] = p90
df["ambiguous_share"] = amb
df["pass_dev"] = (df.n >= 300) & (df.mean_net_R > 0) & (df.p_adj < 0.05) & (df.mean_net_R > df.placebo_p90)
df.to_csv(f"{OUT}/primary_cells_scenarioB.csv", index=False)

print("\n=== PRIMARY RESULT (development 2020-2023, scenario B) ===")
print(f"cells {len(df)} | cells with n>=300: {(df.n>=300).sum()} | positive mean net R: {(df.mean_net_R>0).sum()} ({(df.mean_net_R>0).mean():.1%})")
print(f"unadjusted p<0.05: {(df.p_unadj<0.05).sum()} | BH q<0.10: {(df.q_bh<0.10).sum()} | FAMILY-ADJUSTED p<0.05: {(df.p_adj<0.05).sum()} | p_adj<0.10: {(df.p_adj<0.10).sum()}")
print(f"DEVELOPMENT SURVIVORS (all gates): {int(df.pass_dev.sum())}")
print(f"median cell mean net R {df.mean_net_R.median():+.3f} | best {df.mean_net_R.max():+.3f} | worst {df.mean_net_R.min():+.3f} | median n {int(df.n.median())}")
print(f"ambiguous-bar share: median {df.ambiguous_share.median():.3%}, max {df.ambiguous_share.max():.2%}")
print("\nTop 12 cells by t-statistic:"); print(df.sort_values("t", ascending=False).head(12).round(4).to_string(index=False))
print("\nMean net R by start time (avg over pair/dir/T/S/H):"); print(df.groupby("start").mean_net_R.agg(["mean", "max"]).round(3).to_string())
print("\nMean net R by direction:", df.groupby("dir").mean_net_R.mean().round(3).to_dict())
print("Mean net R by pair:", df.groupby("pair").mean_net_R.mean().round(3).to_dict())
print("Mean net R by stop S (pips):", df.groupby("S").mean_net_R.mean().round(3).to_dict())
pairs_diff = {}
for a_, b_, nm in (("ASIAN_1900", "ASIAN_2000", "Asian 20:00 minus 19:00"), ("LONDON_0200", "LONDON_0300", "London 03:00 (open) minus 02:00 (pre-open)"), ("NY_0700", "NY_0800", "NY 08:00 (open) minus 07:00 (pre-open)")):
    m = df.pivot_table(index=["pair", "dir", "T", "S", "H"], columns="start", values="mean_net_R")
    d = (m[b_] - m[a_]); pairs_diff[nm] = (round(float(d.mean()), 4), round(float((d > 0).mean()), 3))
print("\nPre-open vs open (descriptive; mean difference in net R, share of cells where later start is better):"); [print("  ", k, v) for k, v in pairs_diff.items()]

# ---------- REPORTING-ONLY SENSITIVITIES (cannot change survivors) ----------
dukas = {"EURUSD": 0.3, "GBPUSD": 0.9, "USDJPY": 0.5}       # median feed spreads from the data audit
def xm(mid): return {p: max(0.0, mid[p] - dukas[p]) for p in PAIRS}
scn = {"A_raw_feed": (0.0, 0.2, "primary"), "B_primary_0.7": (0.7, 0.2, "primary"), "C_wider_1.3": (1.3, 0.2, "primary"),
       "D_XM_UltraLow_unverified": (xm({"EURUSD": 0.95, "GBPUSD": 1.15, "USDJPY": 1.1}), 0.2, "primary"),
       "D_XM_Standard_unverified": (xm({"EURUSD": 1.85, "GBPUSD": 2.2, "USDJPY": 2.2}), 0.2, "primary"),
       "stress_slippage_0.5": (0.7, 0.5, "primary"), "B_ambig_as_win": (0.7, 0.2, "ambig_win"), "B_ambig_split": (0.7, 0.2, "ambig_split")}
rows = []
for name, (mk, slip, mode) in scn.items():
    _, kk, XX, _ = panel_all(STARTS, mk, slip, mode); mm = np.nanmean(XX, axis=0)
    rows.append(dict(scenario=name, mean_of_cells=round(float(mm.mean()), 4), share_cells_positive=round(float((mm > 0).mean()), 3), best_cell=round(float(mm.max()), 4)))
sens = pd.DataFrame(rows); sens.to_csv(f"{OUT}/sensitivities_reporting_only.csv", index=False)
print("\n=== REPORTING-ONLY SENSITIVITIES (no inference; cannot change survivors) ==="); print(sens.to_string(index=False))
json.dump({"lock_sha256": want, "stage": "development", "range": [str(d0), str(d1)], "days_in_panel": int(Xk.shape[0]), "survivors": int(df.pass_dev.sum()),
           "bootstrap": {"B": 10000, "mean_block": 5, "seed": 20261214}}, open(f"{OUT}/run_metadata.json", "w"), indent=2)
print(f"\nTOTAL {time.time()-t0:.0f}s")
