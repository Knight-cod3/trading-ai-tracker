"""Mechanical outcome classification against the counterfactual frozen in the prediction. No discretion, no LLM."""
from __future__ import annotations
import numpy as np

def classify_outcome(cf: dict, direction: str, bars: dict, horizon_min: int, pip: float):
    """cf = expected_counterfactual rule stored in the prediction.
    bars: dict of equal-length 1-minute arrays 'high','low','close' (mid, price units), minute 0 = first minute AFTER the prediction timestamp.
    Rules:
      type 'target_before_invalidation' (up/down): first touch of target_level => confirmation; of invalidation_level => falsification;
        both in the same minute => falsification (conservative); neither inside the horizon => ambiguous.
      type 'stay_within' (neutral): price never leaves reference +/- band_pips inside the horizon => confirmation; leaving it => falsification.
    Returns dict(result, realized_move_pips, mae_pips, mfe_pips, time_to_event_min, realized_r, coverage)."""
    h = np.asarray(bars["high"], float)[:horizon_min]; l = np.asarray(bars["low"], float)[:horizon_min]; c = np.asarray(bars["close"], float)[:horizon_min]
    ok = ~(np.isnan(h) | np.isnan(l)); coverage = float(ok.mean()) if len(ok) else 0.0
    ref = cf["reference_price"]; t = None
    if cf["type"] == "target_before_invalidation":
        tgt, inv = cf["target_level"], cf["invalidation_level"]; sgn = 1 if direction == "up" else -1
        hit_t = (h >= tgt) if sgn == 1 else (l <= tgt); hit_i = (l <= inv) if sgn == 1 else (h >= inv)
        hit_t &= ok; hit_i &= ok
        ft = int(np.argmax(hit_t)) if hit_t.any() else None; fi = int(np.argmax(hit_i)) if hit_i.any() else None
        if ft is None and fi is None: res = "ambiguous"
        elif fi is not None and (ft is None or fi <= ft): res, t = "falsification", fi
        else: res, t = "confirmation", ft
        risk = abs(ref - inv)
        if res == "confirmation": exit_px = tgt
        elif res == "falsification": exit_px = inv
        else:
            last = c[ok][-1] if ok.any() else ref; exit_px = last
        r = sgn * (exit_px - ref) / risk if risk > 0 else float("nan")
    elif cf["type"] == "stay_within":
        band = cf["band_pips"] * pip; out = ((h > ref + band) | (l < ref - band)) & ok
        if out.any(): res, t = "falsification", int(np.argmax(out))
        else: res = "confirmation" if coverage >= 0.95 else "ambiguous"
        r = float("nan")
    else:
        raise ValueError(f"unknown counterfactual type {cf['type']!r}")
    mid = c[ok][-1] if ok.any() else ref
    hi = np.nanmax(h[ok]) if ok.any() else ref; lo = np.nanmin(l[ok]) if ok.any() else ref
    s = {"up": 1, "down": -1}.get(direction, 0)
    mae = (min(0.0, s * (lo - ref) if s == 1 else s * (hi - ref)) if s else float("nan")) / pip if s else float("nan")
    mfe = (max(0.0, (hi - ref) if s == 1 else (ref - lo)) / pip) if s else float("nan")
    return dict(result=res, realized_move_pips=float((mid - ref) / pip), mae_pips=float(mae), mfe_pips=float(mfe),
                time_to_event_min=t, realized_r=None if np.isnan(r) else float(r), coverage=coverage)
