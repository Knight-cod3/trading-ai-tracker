import sys, os, numpy as np, pandas as pd, pytest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from datetime import date, datetime, timezone, timedelta
from forex_phase5.discovery import scan, SearchLog, submit_leads, run_scan, BASE_BURDEN, FREEZE_DATE
from forex_phase4 import Phase4Store
from forex_phase4.db import QueueError

def table(effect=0.0, n_days=600, seed=0):
    rng = np.random.default_rng(seed); rows = []
    for k in range(n_days):
        d = date(2022, 1, 3) + timedelta(days=k); f = rng.choice(["up", "down"]); up = rng.random() < (0.5 + (effect if f == "up" else 0))
        rows.append(dict(pair="EURUSD", day=d, win="LONDON_02-05", net=8.0 if up else -8.0, scored=True, pre3h_sign=f, pre3h_size="small", pre30_sign="up", day_color="up", close_loc="mid",
                         trend5="up", trend20="up", weekday="Mon", vol_tercile="mid", other1_pre3h="up", other2_pre3h="down", month_edge="mid"))
    return pd.DataFrame(rows)

def test_noise_rarely_produces_leads_and_never_strong():
    res = [scan(table(0.0, seed=s), BASE_BURDEN) for s in range(60)]
    share = np.mean([len(L) > 0 for P, L in res]); assert share <= 0.15                    # nominal 5%; measured ~8% because identical probes move together
    assert sum(int(P.strong.sum()) for P, L in res) == 0                                      # the burden-adjusted flag never fires on noise

def test_planted_effect_is_found_and_strong():
    P, L = scan(table(0.15), BASE_BURDEN); assert len(L) >= 1 and L.iloc[0].feature == "pre3h_sign" and L.iloc[0].call == "up"; assert bool(L.iloc[0].strong)

def test_burden_only_grows_and_chain_detects_tampering(tmp_path):
    log = SearchLog(str(tmp_path / "s.jsonl")); b0 = log.burden(); log.append(dict(at_utc="x", probes=100)); log.append(dict(at_utc="y", probes=50))
    assert log.burden() == b0 + 150 and log.verify() == []
    rows = open(log.path).read().splitlines(); r = __import__("json").loads(rows[0]); r["probes"] = 1; rows[0] = __import__("json").dumps(r, sort_keys=True); open(log.path, "w").write("\n".join(rows) + "\n"); assert log.verify()

def test_leads_queue_for_human_and_cannot_self_approve(tmp_path):
    P, L = scan(table(0.15), BASE_BURDEN); S4 = Phase4Store(str(tmp_path / "p4.db")); ids = submit_leads(S4, L, "history", "2022", "2023")
    assert ids and all(S4.queue_state(i) == "PENDING_HUMAN_REVIEW" for i in ids)
    with pytest.raises(QueueError): S4.advance(ids[0], "APPROVED", "analysis", "self-approve")
    assert submit_leads(S4, L, "history", "2022", "2023") == []                      # idempotent: same lead is not queued twice

def test_forward_scan_refuses_old_data(tmp_path):
    with pytest.raises(ValueError): run_scan({}, FREEZE_DATE - timedelta(days=1), FREEZE_DATE, "forward", SearchLog(str(tmp_path / "s.jsonl")), datetime.now(timezone.utc))
