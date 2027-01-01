import json, sqlite3
from datetime import datetime, timezone, timedelta, date
import numpy as np
from forex_phase5.audit import build_bars, rescore, audit_day, summarize, render, load_predictions
from forex_study.bars import Bars

START = datetime(2026, 12, 23, tzinfo=timezone.utc)
def rows_from(px, start=START, spread=0.0001):
    out = []
    for m, v in enumerate(px):
        t = (start + timedelta(minutes=m)).strftime("%Y-%m-%d %H:%M"); b = v - spread / 2; a = v + spread / 2
        out.append([t, f"{b:.5f}", f"{b:.5f}", f"{b:.5f}", f"{b:.5f}", f"{a:.5f}", f"{a:.5f}", f"{a:.5f}", f"{a:.5f}"])
    return out
def pred(i_live, direction="up", h=30, pid="P1", bar_index=5000):
    ts = START + timedelta(hours=10)
    return dict(prediction_id=pid, rule="r", tier="control", instrument="EURUSD", timestamp_utc=ts.isoformat().replace("+00:00", "Z"), direction=direction, horizon_minutes=h, bar_index=bar_index,
                score=dict(kind="open_gap", start=bar_index, h=h, min_abs=1e-9))
def up_after_10h():
    px = np.full(2880, 1.1000); k = 600; px[k:] = 1.1000 + np.minimum(np.arange(2880 - k), 60) * 0.00005; return px

def test_rescore_reindexes_and_scores():
    b = build_bars("EURUSD", rows_from(up_after_10h()), START); p = pred(0)   # stored bar_index is stale on purpose
    r = rescore(p, b, START + timedelta(days=2)); assert r["status"] == "ok" and r["hit"] == 1 and r["fw_pips"] > 0
    assert rescore(dict(p, direction="down"), b, START + timedelta(days=2))["hit"] == 0

def test_audit_agreement_and_disagreement():
    b = {"EURUSD": build_bars("EURUSD", rows_from(up_after_10h()), START)}; p1 = pred(0); p2 = pred(0, direction="down", pid="P2")
    live = {"P1": dict(hit=1, fw_pips=1.0, official=True), "P2": dict(hit=1, fw_pips=-1.0, official=True)}   # live wrongly says P2 hit
    rows = audit_day([p1, p2], b, live, START + timedelta(days=2)); by = {r["prediction_id"]: r for r in rows}
    assert by["P1"]["agree"] is True and by["P2"]["agree"] is False
    s = summarize(rows); assert s["overall"]["both_scored"] == 2 and s["overall"]["agree_rate"] == 0.5 and s["official"]["live_rate"] == 1.0 and s["official"]["duka_rate"] == 0.5
    assert "50.0%" in render(s)

def test_missing_live_score_and_missing_data():
    b = {"EURUSD": build_bars("EURUSD", rows_from(up_after_10h()), START)}; rows = audit_day([pred(0)], b, {}, START + timedelta(days=2))
    assert rows[0]["agree"] is None and rows[0]["live_scored"] is False and rows[0]["duka_hit"] == 1
    assert audit_day([pred(0)], {}, {}, START)[0]["duka_status"] == "no_data"

def test_load_predictions_by_utc_day(tmp_path):
    db = sqlite3.connect(tmp_path / "x.db"); db.execute("CREATE TABLE predictions(content_json TEXT)")
    for pid, d in (("a", "2026-12-23T10:00:00Z"), ("b", "2026-12-24T01:00:00Z")): db.execute("INSERT INTO predictions VALUES(?)", (json.dumps(dict(prediction_id=pid, timestamp_utc=d)),))
    db.commit(); db.close(); assert [p["prediction_id"] for p in load_predictions(str(tmp_path / "x.db"), date(2026, 12, 23))] == ["a"]
