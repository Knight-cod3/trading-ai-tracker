"""Nightly cross-check of the live price file (Twelve Data, mid-only with an assumed spread) against Dukascopy's public candles for one finished UTC day.
Read-only: it never changes the live data. Compares MID prices only, because the live bid/ask are built from an assumed half-spread."""
import numpy as np, pandas as pd
from forex_study.sim import PIP

def _mid_open(df):
    d = df.copy(); d["time"] = pd.to_datetime(d["time"])
    for c in ("bid_o", "ask_o", "bid_c", "ask_c"): d[c] = pd.to_numeric(d[c])
    d["mid_o"] = (d.bid_o + d.ask_o) / 2; d["mid_c"] = (d.bid_c + d.ask_c) / 2
    return d.drop_duplicates("time").set_index("time").sort_index()

def compare(pair, duka_rows, live_df, day_start, day_end, cols=("time", "bid_o", "bid_h", "bid_l", "bid_c", "ask_o", "ask_h", "ask_l", "ask_c")):
    """Return a dict of checks for one pair. duka_rows: list of research-format rows; live_df: the live CSV as a DataFrame; day_start/end: naive UTC timestamps (end exclusive)."""
    pip = PIP[pair]
    if not duka_rows: return dict(pair=pair, status="SKIPPED", note="No Dukascopy data for this day (market closed, or the public feed was unavailable).")
    D = _mid_open(pd.DataFrame(duka_rows, columns=cols)); L = _mid_open(live_df)
    D = D[(D.index >= day_start) & (D.index < day_end)]; L = L[(L.index >= day_start) & (L.index < day_end)]
    if len(D) < 60: return dict(pair=pair, status="SKIPPED", note=f"Only {len(D)} Dukascopy minutes for this day; too few to compare.")
    both = D.index.intersection(L.index); missing = D.index.difference(L.index); extra = L.index.difference(D.index)
    cov = len(both) / len(D); diff = (L.loc[both, "mid_o"] - D.loc[both, "mid_o"]) / pip; adiff = diff.abs()
    # Timestamp alignment: does shifting the live minutes by -2..+2 line them up better with Dukascopy? (closes of consecutive minutes, in pips)
    best_shift, best_err = 0, None; errs = {}; after = {}
    for sh in (-4, -3, -2, -1, 0, 1, 2):
        s_ = L["mid_o"].copy(); s_.index = s_.index + pd.Timedelta(minutes=sh); j = D.index.intersection(s_.index)
        if len(j) < 60: continue
        e_ = (s_.loc[j] - D.loc[j, "mid_o"]).abs() / pip; err = float(e_.mean()); errs[sh] = round(err, 3); after[sh] = (round(float(e_.median()), 3), round(float(e_.quantile(0.95)), 3))
        if best_err is None or err < best_err - 1e-9: best_shift, best_err = sh, err
    errs_c = {}; corr = {}
    for sh in (-4, -3, -2, -1, 0, 1, 2):
        s_ = L["mid_c"].copy(); s_.index = s_.index + pd.Timedelta(minutes=sh); j = D.index.intersection(s_.index)
        if len(j) >= 60: errs_c[sh] = round(float(((s_.loc[j] - D.loc[j, "mid_c"]).abs() / pip).mean()), 3)
        r1 = L["mid_c"].diff().copy(); r1.index = r1.index + pd.Timedelta(minutes=sh); r2 = D["mid_c"].diff(); j2 = r2.index.intersection(r1.index)
        if len(j2) >= 60: corr[sh] = round(float(np.corrcoef(r1.loc[j2].fillna(0), r2.loc[j2].fillna(0))[0, 1]), 3)
    out = dict(pair=pair, mean_abs_diff_close_by_shift=errs_c, return_correlation_by_shift=corr, minutes_dukascopy=int(len(D)), minutes_live=int(len(L)), coverage=round(cov, 4), missing_in_live=int(len(missing)), extra_in_live=int(len(extra)),
               median_abs_diff_pips=round(float(adiff.median()), 3), p95_abs_diff_pips=round(float(adiff.quantile(0.95)), 3), max_abs_diff_pips=round(float(adiff.max()), 3),
               mean_signed_diff_pips=round(float(diff.mean()), 3), best_time_shift_min=int(best_shift), mean_abs_diff_by_shift=errs, median_p95_at_best_shift=after.get(best_shift))
    issues = []; known = best_shift in (-1, -2)   # known since 30 Dec 2026: Twelve Data minute labels run about 1.5 minutes behind Dukascopy's
    p95b = (after.get(best_shift) or (None, out["p95_abs_diff_pips"]))[1]
    sh_ = L["mid_o"].copy(); sh_.index = sh_.index + pd.Timedelta(minutes=best_shift); jb = D.index.intersection(sh_.index); signed_b = float(((sh_.loc[jb] - D.loc[jb, "mid_o"]) / pip).mean()) if len(jb) else out["mean_signed_diff_pips"]
    out["mean_signed_diff_at_best_shift_pips"] = round(signed_b, 3)
    if cov < 0.95: issues.append(f"only {cov:.1%} of Dukascopy's minutes are in the live file")
    elif cov < 0.98: issues.append(f"{cov:.1%} of Dukascopy's minutes are in the live file")
    if p95b > 2.0: issues.append(f"even after aligning the clocks, prices differ by up to {p95b} pips (95th percentile)")
    elif p95b > 1.0 and not known: issues.append(f"prices differ by up to {p95b} pips (95th percentile)")
    if abs(signed_b) > 0.3: issues.append(f"live prices sit {signed_b:+.2f} pips from Dukascopy on average")
    if best_shift != 0 and not known: issues.append(f"the live minutes line up better when shifted {best_shift:+d} min (NEW or changed timestamp offset; mean error {errs.get(0)} pip now vs {errs.get(best_shift)} pip shifted)")
    out["known_clock_offset_min"] = best_shift if known else 0
    out["issues"] = issues; out["status"] = "OK" if not issues else ("FAIL" if (cov < 0.95 or p95b > 3.0 or (best_shift != 0 and not known)) else "WARN")
    return out

def render(day, results):
    L = [f"# Nightly price cross-check: {day} (UTC)", "", "Live file (Twelve Data) vs Dukascopy public candles. Mid prices only; live bid/ask are built from an assumed spread. Read-only: nothing is changed.", "",
         "| Pair | Status | Coverage | Missing | Median diff | 95th pct | Max | Time shift | Notes |", "|---|---|---|---|---|---|---|---|---|"]
    for r in results:
        if r["status"] == "SKIPPED": L.append(f"| {r['pair']} | SKIPPED | | | | | | | {r['note']} |"); continue
        L.append(f"| {r['pair']} | {r['status']} | {r['coverage']:.1%} | {r['missing_in_live']} | {r['median_abs_diff_pips']} pip | {r['p95_abs_diff_pips']} pip | {r['max_abs_diff_pips']} pip | {r['best_time_shift_min']:+d} min{' (known offset)' if r.get('known_clock_offset_min') else ''} | {'; '.join(r['issues']) or 'all good'} |")
    return "\n".join(L) + "\n"
