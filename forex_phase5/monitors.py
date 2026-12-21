"""Monitors on the stream of shadow-book direction hits (1 = the called direction happened). Descriptive/early-warning only; formal judgement waits for the pre-registered sample size."""
from __future__ import annotations
import math, numpy as np

def wilson(k, n, z=1.96):
    if n == 0: return (float("nan"), float("nan"))
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)

def page_hinkley(hits, p0, delta=0.02, lam=25.0):
    """Alarm when the hit rate has DROPPED below the rate p0 we claimed. S_t = sum(p0 - x - delta); stat = S_t - min(S); alarm when stat > lam.
    Returns dict(alarm, first_alarm_index, stat). Calibrated by simulation (tests/test_phase5.py): delta=0.02, lam=25 gives about a 4% false-alarm chance over 1,000 events when nothing changed, and catches a real drop from 53% to 45% about 99% of the time."""
    s = 0.0; mn = 0.0; first = None; stat = 0.0
    for t, x in enumerate(hits):
        s += p0 - x - delta; mn = min(mn, s); stat = s - mn
        if first is None and stat > lam: first = t
    return dict(alarm=first is not None, first_alarm_index=first, stat=float(stat), n=len(hits))

def sprt(hits, p_alt, p_null=0.5, alpha=0.025, beta=0.20):
    """Wald sequential test of 'no edge' (p=0.5) vs 'edge' (p=p_alt). State: 'evidence_for_edge' / 'evidence_for_no_edge' / 'keep_collecting'.
    This is a monitoring signal. Peeking at it is allowed because the test is built for it; it is still not a replacement for the pre-registered minimum sample."""
    llr = 0.0; up = math.log((1 - beta) / alpha); lo = math.log(beta / (1 - alpha)); state = "keep_collecting"
    for x in hits:
        llr += math.log(p_alt / p_null) if x else math.log((1 - p_alt) / (1 - p_null))
        if llr >= up: state = "evidence_for_edge"; break
        if llr <= lo: state = "evidence_for_no_edge"; break
    return dict(state=state, llr=float(llr), upper=up, lower=lo, n=len(hits))

def required_n(p_alt, alpha=0.05, power=0.80, p_null=0.5):
    """Events needed (one-sided z-test) to detect a true hit rate p_alt against 50%."""
    za, zb = {0.05: 1.645, 0.025: 1.96, 0.01: 2.326}[alpha], {0.8: 0.8416, 0.9: 1.2816}[power]
    return int(math.ceil(((za * math.sqrt(p_null * (1 - p_null)) + zb * math.sqrt(p_alt * (1 - p_alt))) / (p_alt - p_null)) ** 2))
