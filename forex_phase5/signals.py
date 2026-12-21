"""Signal rules, frozen exactly as pre-registered (Families 10 and 13). They read only BarsView, so look-ahead raises an error.
Stated probabilities are declared here in advance, shrunk toward 50% for selection and fading (fix 53.7% observed -> 0.53; 15:00 57.3% observed, best-of-24 hour -> 0.54)."""
from __future__ import annotations
import numpy as np
from datetime import datetime, timedelta, date, timezone
from zoneinfo import ZoneInfo
from forex_study import models10 as M10
from forex_study.panel import _is_open_ny
NY = ZoneInfo("America/New_York")

RULES = {
    "fix_reversal": dict(hyp_id="H-002", hyp_version=2, horizon=30, p=0.53, label="London 4 PM fix reversal (>=3 pips, 30m/30m)", evidence_n_needed=960, alt_rate=0.54),
    "reversal_1500": dict(hyp_id="H-014", hyp_version=1, horizon=30, p=0.54, label="15:00 NY reversal after a >=1.5x typical 30-min move", evidence_n_needed=None, alt_rate=0.55),
}

def decision_time_fix(d: date): return M10.london_fix_utc(d)
def decision_time_1500(d: date): return datetime(d.year, d.month, d.day, 15, 0, tzinfo=NY).astimezone(timezone.utc)

def fix_reversal_signal(v, d: date):
    """At the fix: move = mid(fix) - mid(fix-30m); fire if |move| >= 3 pips; call the reversal. Needs only data up to the fix minute."""
    u = decision_time_fix(d)
    if u.weekday() >= 5 or not _is_open_ny(u): return None
    i = v.index_of(u)
    if i < 60: return None
    try: x1, x0 = v.open(i), v.open(i - 30)
    except Exception: return None
    if np.isnan(x1) or np.isnan(x0): return None
    mv = x1 - x0
    if abs(mv) < 3.0: return None
    return dict(rule="fix_reversal", pair=v.pair, decision_utc=u, index=i, ref=float(x1), pre_move_pips=float(mv), direction="down" if mv > 0 else "up")

def reversal_1500_signal(v, d: date):
    """At 15:00 NY: move = mid(15:00)-mid(14:30); scale = mean |move| of the previous 40 weekdays at this time (>=20 needed); fire if |move| >= 1.5*scale."""
    u = decision_time_1500(d)
    if u.weekday() >= 5: return None
    i = v.index_of(u)
    if i < 3000: return None
    try: x1, x0 = v.open(i), v.open(i - 30)
    except Exception: return None
    if np.isnan(x1) or np.isnan(x0): return None
    mv = x1 - x0; hist = []; dd = d
    while len(hist) < 40 and (d - dd).days < 120:
        dd -= timedelta(days=1)
        if dd.weekday() >= 5: continue
        uu = decision_time_1500(dd); j = v.index_of(uu)
        if j >= 30 and not np.isnan(v._o[j]) and not np.isnan(v._o[j - 30]): hist.append(abs(v._o[j] - v._o[j - 30]))
    if len(hist) < 20: return None
    if abs(mv) < 1.5 * float(np.mean(hist)): return None
    return dict(rule="reversal_1500", pair=v.pair, decision_utc=u, index=i, ref=float(x1), pre_move_pips=float(mv), direction="down" if mv > 0 else "up")

SIGNALS = {"fix_reversal": (fix_reversal_signal, decision_time_fix), "reversal_1500": (reversal_1500_signal, decision_time_1500)}
