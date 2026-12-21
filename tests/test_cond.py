import numpy as np, pytest
from datetime import date
from forex_study.cond import *
from forex_study.cond import decide, Hyp, mids
from forex_study.synth import gen_bars

PIP4 = 1e-4
def M(n=300, base=1.1000):
    z = np.full(n, base)
    return {"o": z.copy(), "h": z.copy(), "l": z.copy(), "c": z.copy()}
def hyp(rule, variant, window=60): return Hyp("X", rule, variant, "00:00", 0, "00:00", window)

# ---- drift
def test_drift_sign_and_variants():
    m = M(); m["o"][0:60] = 1.1000; m["c"][0:60] = 1.1000; m["c"][59] = 1.1012          # +12 pips over O=[0,60)
    assert decide(m, 0, 60, hyp("drift", "cont"), PIP4) == (60, 1)
    assert decide(m, 0, 60, hyp("drift", "rev"), PIP4) == (60, -1)
    m["c"][59] = 1.0990
    assert decide(m, 0, 60, hyp("drift", "cont"), PIP4) == (60, -1)

def test_drift_zero_skips_and_uses_only_bars_before_t0():
    m = M(); assert decide(m, 0, 60, hyp("drift", "cont"), PIP4) is None
    m["c"][60:] = 1.2                                                                     # future bars must not matter
    assert decide(m, 0, 60, hyp("drift", "cont"), PIP4) is None

def test_poor_coverage_skips():
    m = M(); m["c"][0:40] = np.nan; m["c"][59] = 1.1010
    assert decide(m, 0, 60, hyp("drift", "cont"), PIP4) is None                           # 20/60 < 50% coverage

# ---- range
def rng_arrays():
    m = M(); m["h"][0:60] = 1.1000; m["l"][0:60] = 1.1000; m["h"][10] = 1.1010; m["l"][20] = 1.0995   # range 15 pips
    return m
def test_breakout_up_enters_next_bar_and_variants():
    m = rng_arrays(); m["c"][65] = 1.10101                                                # closes 0.1 pip above high at minute 65
    assert decide(m, 0, 60, hyp("range", "break"), PIP4) == (66, 1)
    assert decide(m, 0, 60, hyp("range", "fade"), PIP4) == (66, -1)
def test_breakout_down():
    m = rng_arrays(); m["c"][62] = 1.0994
    assert decide(m, 0, 60, hyp("range", "break"), PIP4) == (63, -1)
def test_touch_without_close_beyond_does_not_trigger():
    m = rng_arrays(); m["h"][65] = 1.1050; m["c"][65] = 1.1010                            # close exactly AT the high: not beyond
    assert decide(m, 0, 60, hyp("range", "break"), PIP4) is None
def test_breakout_outside_window_ignored_and_first_break_wins():
    m = rng_arrays(); m["c"][125] = 1.12
    assert decide(m, 0, 60, hyp("range", "break", 60), PIP4) is None                      # beyond 60-min window
    assert decide(m, 0, 60, hyp("range", "break", 120), PIP4) == (126, 1)
    m["c"][70] = 1.0990; assert decide(m, 0, 60, hyp("range", "break", 120), PIP4) == (71, -1)
def test_narrow_range_skipped():
    m = M(); m["h"][5] = 1.10040; m["c"][70] = 1.2
    assert decide(m, 0, 60, hyp("range", "break"), PIP4) is None                          # 4-pip range < 5

# ---- integration against a naive pandas reference on synthetic bars
def test_entries_match_naive_pandas_reference():
    import pandas as pd
    from datetime import datetime, timezone
    b = gen_bars("2022-01-02", "2022-03-31", seed=3, vol_pips=1.2)
    m = mids(b.a)
    idxs = pd.date_range("2022-01-02", periods=b.n, freq="min", tz="UTC")
    s = pd.DataFrame({k: m[k] for k in "ohlc"}, index=idxs.tz_convert("America/New_York"))
    for hid in ("D_NY_C", "D_LC_R", "B_NY_B", "B_ASL_F"):
        h = HYPS[hid]; e = entries_for(b, "EURUSD", h, date(2022, 1, 4), date(2022, 3, 30))
        got = {int(o): (int(i), int(d)) for o, i, d in zip(e["ord"], e["idx"], e["dir"])}
        exp = {}
        for day in pd.date_range("2022-01-04", "2022-03-30"):
            if day.weekday() >= 5: continue
            t0 = pd.Timestamp(f"{day.date()} {h.t0}", tz="America/New_York")
            os_ = pd.Timestamp(f"{(day + pd.Timedelta(days=h.o_day_offset)).date()} {h.o_start}", tz="America/New_York")
            seg = s.loc[os_: t0 - pd.Timedelta(minutes=1)].dropna()
            if len(seg) < 0.5 * ((t0 - os_).total_seconds() / 60): continue
            if h.rule == "drift":
                r = round((seg.c.iloc[-1] - seg.o.iloc[0]) / 1e-4, 6)
                if r == 0: continue
                dd = 1 if r > 0 else -1; exp[day.toordinal()] = (int((t0.tz_convert("UTC").value // 60_000_000_000) - b.t0), dd if h.variant == "cont" else -dd)
            else:
                hi, lo = seg.h.max(), seg.l.min()
                if round((hi - lo) / 1e-4, 6) < 5: continue
                post = s.loc[t0: t0 + pd.Timedelta(minutes=h.window - 1)].dropna()
                up = ((post.c - hi) / 1e-4).round(6) > 0; dn = ((post.c - lo) / 1e-4).round(6) < 0
                hit = post[up | dn]
                if hit.empty: continue
                bd = 1 if up.loc[hit.index[0]] else -1
                exp[day.toordinal()] = (int((hit.index[0].tz_convert("UTC").value // 60_000_000_000) - b.t0) + 1, bd if h.variant == "break" else -bd)
        assert got == exp, (hid, len(got), len(exp))
        assert len(exp) > 30

# ---- news filter and mixed-direction simulation
def test_news_exclusion_flags_window_events_only():
    b = gen_bars("2022-01-02", "2022-01-31", seed=1)
    d = date(2022, 1, 12)
    from forex_study.sim import local_to_utc_minute
    ev = int(local_to_utc_minute(d, "08:30").timestamp() // 60)                          # 08:30 NY on 12 Jan
    e = entries_for(b, "EURUSD", HYPS["D_NY_C"], date(2022, 1, 4), date(2022, 1, 28), np.array([ev]))
    flagged = {o for o, n in zip(e["ord"], e["news"]) if n}
    assert flagged == {d.toordinal()}                                                    # window 07:00..08:00+120min contains 08:30
    e2 = entries_for(b, "EURUSD", HYPS["D_NY_C"], date(2022, 1, 4), date(2022, 1, 28), np.array([ev + 24 * 60]))
    assert not any(e2["news"][e2["ord"] == date(2022, 1, 12).toordinal()])
def test_panel_news_modes_partition_the_days():
    b = gen_bars("2022-01-02", "2022-03-31", seed=2)
    from forex_study.sim import local_to_utc_minute
    ev = np.array(sorted(int(local_to_utc_minute(date(2022, 2, x), "08:30").timestamp() // 60) for x in (3, 10, 17)))
    kw = dict(hyp_ids=["D_NY_C"], targets=[10], stops=[10], horizons=[60], markup_pips=0.0, d0=date(2022, 1, 4), d1=date(2022, 3, 30), events_min=ev)
    n = {m: int((~np.isnan(build_panel_cond(b, "EURUSD", news_mode=m, **kw)[2][:, 0])).sum()) for m in ("all", "exclude", "only")}
    assert n["exclude"] + n["only"] == n["all"] and n["only"] == 3
def test_mixed_direction_equals_separate_runs():
    b = gen_bars("2022-01-02", "2022-02-28", seed=4)
    idx = np.array([5000, 9000, 12000, 20000, 30000]); dirs = np.array([1, -1, 1, -1, 1])
    net, oc = simulate_mixed(b.a, idx, dirs, 10, 10, 60, 1e-4, 0.7, 0.2)
    for i, (ix, dv) in enumerate(zip(idx, dirs)):
        r = simulate_cell(b.a, np.array([ix]), "long" if dv == 1 else "short", 10, 10, 60, 1e-4, 0.7)
        assert net[i] == pytest.approx(r.net_r["primary"][0], nan_ok=True) and oc[i] == r.outcome[0]
