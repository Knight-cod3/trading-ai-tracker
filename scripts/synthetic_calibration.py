"""Null calibration + power check of the family-wise procedure on SYNTHETIC data only."""
import sys, time, itertools, numpy as np
from datetime import date
sys.path.insert(0, ".")
from forex_study.synth import gen_bars
from forex_study.panel import build_panel
from forex_study.stats import maxt_bootstrap

STARTS = {"LONDON_0300": "03:00", "NY_0800": "08:00"}
GRID = dict(directions=("long", "short"), targets=(5, 10, 15), stops=(5, 10, 15), horizons=(60, 120))
d0, d1 = date(2021, 1, 4), date(2023, 12, 29)

def one(seed, edge=None, B=1000, costs=True):
    bars = gen_bars("2021-01-03", "2023-12-31", seed=seed, edge=edge, spread_pips=0.3 if costs else 0.0)
    ords, keys, X, _ = build_panel(bars, "EURUSD", STARTS, markup_pips=0.7 if costs else 0.0,
                                   slippage_pips=0.2 if costs else 0.0, d0=d0, d1=d1, **GRID)
    keep = ~np.isnan(X).all(1)
    r = maxt_bootstrap(X[keep], B=B, mean_block=5, min_n=300, seed=seed + 1)
    return keys, r

if __name__ == "__main__":
    K = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    t0 = time.time(); fw = un = 0; minps = []
    for s in range(K):
        keys, r = one(100 + s, costs=False)
        fw += r["p_adj"].min() < 0.10; un += r["p_unadj"].min() < 0.05; minps.append(r["p_adj"].min())
    print(f"NULL (zero-cost random walk, {len(keys)} cells, {K} datasets): family-wise false-alarm rate at adj p<0.10 = {fw}/{K} = {fw/K:.2f} (nominal <= 0.10)")
    print(f"   WITHOUT correction, datasets with some cell at unadjusted p<0.05 = {un}/{K} = {un/K:.2f}   <- why the correction matters")
    print(f"   cell count {len(keys)}, mean R of cells under zero-cost null: median {np.median(r['mean']):+.3f}R (expected ~0)")
    keys, r = one(999, edge=("03:00", "05:00", 0.06))
    sig = [(k, round(float(m), 3), round(float(p), 4)) for k, m, p in zip(keys, r["mean"], r["p_adj"]) if p < 0.10]
    print(f"PLANTED EDGE (+0.06 pip/min = 7.2 pips per 2h, 03:00-05:00 NY, WITH realistic costs): {len(sig)} cells with adj p<0.10")
    for x in sig[:12]: print("   ", x)
    print(f"elapsed {time.time()-t0:.0f}s")
