"""Audit re-scoring: score the tracker's own logged calls a second time on Dukascopy prices and compare with the live result.
Read-only with respect to the live record: it never touches the prediction database or the live scorebook, and it keeps a SEPARATE audit scorebook.
Purpose: show how much the live result depends on which price feed scored it (Twelve Data minute labels run ~1.5 min behind Dukascopy)."""
import json, sqlite3, contextlib
from datetime import datetime, timedelta, timezone
import numpy as np
from forex_study.bars import Bars
from forex_study.sim import PRICE_KEYS
from forex_phase5.library import score_signal

def _utc(s): return datetime.fromisoformat(s.replace("Z", "+00:00"))

def load_predictions(db_path, day):
    """Predictions whose decision time falls on UTC `day` (a date). Returns list of content dicts."""
    out = []
    with contextlib.closing(sqlite3.connect(db_path)) as db:
        for (c,) in db.execute("SELECT content_json FROM predictions"):
            p = json.loads(c)
            if _utc(p["timestamp_utc"]).date() == day: out.append(p)
    return sorted(out, key=lambda p: p["timestamp_utc"])

def build_bars(pair, rows, start_dt, minutes=2880, cols=("time",) + PRICE_KEYS):
    """Dense minute array from Dukascopy research-format rows (strings). Missing minutes stay NaN. start_dt is a tz-aware UTC datetime at a minute boundary."""
    t0 = int(start_dt.timestamp() // 60); arrays = {k: np.full(minutes, np.nan) for k in PRICE_KEYS}
    for r in rows:
        t = datetime.strptime(r[0], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc); m = int(t.timestamp() // 60) - t0
        if 0 <= m < minutes:
            for k, v in zip(PRICE_KEYS, r[1:]): arrays[k][m] = float(v)
    return Bars(pair, t0, arrays)

def rescore(p, bars, as_of):
    """Re-score one stored prediction on `bars`. Returns dict(hit, fw_pips, gross_pips, net_pips, status). status: ok | not_ready | no_data | error."""
    ts = _utc(p["timestamp_utc"]); i = bars.index_of(ts)
    if i < 0: return dict(status="no_data", hit=None, fw_pips=None, gross_pips=None, net_pips=None)
    shift = i - p["bar_index"]; spec = {k: (v + shift if k in ("start", "end", "index") and isinstance(v, (int, float)) else v) for k, v in p["score"].items()}
    try: sc = score_signal(bars, dict(direction=p["direction"], score=spec, index=i), as_of)
    except Exception as e: return dict(status="error", error=str(e)[:80], hit=None, fw_pips=None, gross_pips=None, net_pips=None)
    if sc is None: return dict(status="not_ready", hit=None, fw_pips=None, gross_pips=None, net_pips=None)
    r = lambda x: None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), 3)
    return dict(status="ok", hit=sc["hit"], fw_pips=r(sc["fw_pips"]), gross_pips=r(sc["gross_pips"]), net_pips=r(sc["net_pips"]))

def audit_day(preds, bars_by_pair, live_by_id, as_of):
    """One audit row per prediction: live vs Dukascopy result. `agree` is True/False when both sides produced a hit/miss, None otherwise."""
    rows = []
    for p in preds:
        b = bars_by_pair.get(p["instrument"]); lv = live_by_id.get(p["prediction_id"])
        d = rescore(p, b, as_of) if b is not None else dict(status="no_data", hit=None, fw_pips=None, gross_pips=None, net_pips=None)
        live_hit = None if lv is None else lv.get("hit"); agree = None
        if d["status"] == "ok" and lv is not None and live_hit is not None and d["hit"] is not None: agree = bool(live_hit == d["hit"])
        rows.append(dict(prediction_id=p["prediction_id"], rule=p["rule"], tier=p.get("tier"), pair=p["instrument"], decision_utc=p["timestamp_utc"], direction=p["direction"],
                         official=None if lv is None else bool(lv.get("official")), live_scored=lv is not None, live_hit=live_hit, live_fw_pips=None if lv is None else lv.get("fw_pips"),
                         duka_status=d["status"], duka_hit=d["hit"], duka_fw_pips=d["fw_pips"], agree=agree))
    return rows

def summarize(rows):
    """Overall and per-rule agreement, plus live vs Dukascopy hit rates on the calls that BOTH sides scored (so the two rates are comparable)."""
    def block(rs):
        both = [r for r in rs if r["agree"] is not None]; n = len(both); ag = sum(1 for r in both if r["agree"])
        return dict(calls=len(rs), both_scored=n, agree=ag, agree_rate=(ag / n if n else None),
                    live_hits=sum(1 for r in both if r["live_hit"]), duka_hits=sum(1 for r in both if r["duka_hit"]),
                    live_rate=(sum(1 for r in both if r["live_hit"]) / n if n else None), duka_rate=(sum(1 for r in both if r["duka_hit"]) / n if n else None),
                    live_only=sum(1 for r in rs if r["live_hit"] is not None and r["duka_hit"] is None), duka_only=sum(1 for r in rs if r["duka_hit"] is not None and r["live_hit"] is None))
    rules = sorted({r["rule"] for r in rows}); days = sorted({r["decision_utc"][:10] for r in rows})
    return dict(days=len(days), first_day=days[0] if days else None, last_day=days[-1] if days else None, overall=block(rows), official=block([r for r in rows if r["official"]]), by_rule={k: block([r for r in rows if r["rule"] == k and r["official"]]) for k in rules})

def render(s):
    pc = lambda x: "-" if x is None else f"{100 * x:.1f}%"; o = s["overall"]; of = s["official"]
    L = [f"# Clock check: live scoring vs Dukascopy re-scoring", "",
         f"Days audited: {s['days']} ({s['first_day']} to {s['last_day']}). Calls where both feeds produced a hit/miss: {o['both_scored']} of {o['calls']}.",
         f"Same result on both feeds: **{pc(o['agree_rate'])}** (official calls only: {pc(of['agree_rate'])}, n={of['both_scored']}).",
         f"Hit rate (official, both scored): live {pc(of['live_rate'])} vs Dukascopy {pc(of['duka_rate'])}.", "",
         "| Rule | Official calls scored on both | Agree | Live hit rate | Dukascopy hit rate |", "|---|---|---|---|---|"]
    for k, v in s["by_rule"].items():
        if v["calls"]: L.append(f"| {k} | {v['both_scored']} | {pc(v['agree_rate'])} | {pc(v['live_rate'])} | {pc(v['duka_rate'])} |")
    L += ["", "The live record is never changed by this audit. A large, one-sided gap between the two hit rates would mean the live feed's clock offset is flattering or hurting the results."]
    return "\n".join(L)
