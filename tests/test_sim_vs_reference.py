import itertools, numpy as np, pytest
from forex_study.sim import *
from forex_study.synth import gen_bars
from reference_sim import ref_trade

CODE = {"T": TARGET, "S": STOP, "TO": TIMEOUT, "A": AMBIGUOUS}

def test_vectorised_equals_reference_on_random_trades_all_cells():
    b = gen_bars("2022-01-03", "2022-03-31", seed=5, vol_pips=1.5, spread_pips=0.4)   # high vol => many stops/ambiguous bars
    a = {k: v.copy() for k, v in b.a.items()}
    rng = np.random.default_rng(1)
    holes = rng.choice(len(a["bid_o"]), 3000, replace=False)                          # extra missing minutes
    for k in PRICE_KEYS: a[k][holes] = np.nan
    wide = rng.choice(len(a["bid_o"]), 4000, replace=False)                           # news-spike bars: 24-pip range
    for side in ("bid", "ask"):
        a[f"{side}_h"][wide] += 12e-4; a[f"{side}_l"][wide] -= 12e-4
    valid = np.flatnonzero(~np.isnan(a["bid_o"]))
    idx = np.concatenate([rng.choice(valid, 400, replace=False), [-1, len(a["bid_o"]) - 3, int(holes[0])]])
    seen = {"T": 0, "S": 0, "TO": 0, "A": 0}
    for direction, T, S, H, markup, extra in itertools.product(("long", "short"), (5, 10, 15), (5, 10, 15), (60, 120), (0.0, 0.7, 1.3), (0.0, 0.1)):
        r = simulate_cell(a, idx, direction, T, S, H, 1e-4, markup, target_extra_pips=extra)
        for n, i0 in enumerate(idx):
            kind, ref = ref_trade(a, int(i0), direction, T, S, H, 1e-4, markup, target_extra=extra)
            if ref is None:
                assert r.outcome[n] == DISCARD and np.isnan(r.net_r["primary"][n]) and r.discard_reason[n] == kind
                continue
            seen[kind] += 1
            assert r.outcome[n] == CODE[kind], (direction, T, S, H, markup, n)
            for m in ("primary", "ambig_win", "ambig_split"):
                assert r.net_r[m][n] == pytest.approx(ref[m], abs=1e-9), (m, direction, T, S, H, markup, n)
    assert all(v > 500 for v in seen.values()), seen        # every outcome type was actually exercised
