"""Build the day x cell panel of net R for one pair from bars (pre-registration v1.2 cells)."""
from __future__ import annotations
from datetime import date, timedelta
import itertools
import numpy as np
from .sim import PIP, NY, UTC, SLIPPAGE_PIPS, simulate_cell, resolve_entry_idx, local_to_utc_minute

def _is_open_ny(utc_dt) -> bool:
    ny = utc_dt.astimezone(NY); wd, m = ny.weekday(), ny.hour * 60 + ny.minute
    return wd <= 3 or (wd == 4 and m < 17 * 60) or (wd == 6 and m >= 17 * 60)

def nominal_entries(bars, hhmm: str, d0: date, d1: date, delay_min: int = 0):
    """(NY dates, nominal row indices) for every calendar day d0..d1 whose start time exists and is market-open."""
    dates, idxs = [], []
    d = d0
    while d <= d1:
        u = local_to_utc_minute(d, hhmm)
        if u is not None and _is_open_ny(u):
            i = bars.index_of(u + timedelta(minutes=delay_min))
            dates.append(d); idxs.append(i)
        d += timedelta(days=1)
    return dates, np.array(idxs, dtype=np.int64)

def build_panel(bars, pair, starts: dict, directions, targets, stops, horizons, markup_pips, d0: date, d1: date,
                entry_delay_min=0, target_extra_pips=0.0, mode="primary", slippage_pips=SLIPPAGE_PIPS):
    """Returns (day_ordinals, cell_keys, X[D,K], outcomes dict key->(codes by day))."""
    pip = PIP[pair]
    ords = np.arange(d0.toordinal(), d1.toordinal() + 1); row = {o: i for i, o in enumerate(ords)}
    keys, cols, codes = [], [], {}
    for sid, hhmm in starts.items():
        dates, nominal = nominal_entries(bars, hhmm, d0, d1, entry_delay_min)
        idx = resolve_entry_idx(bars.a, nominal)
        rows = np.array([row[x.toordinal()] for x in dates], dtype=np.int64)
        for direction, T, S, H in itertools.product(directions, targets, stops, horizons):
            r = simulate_cell(bars.a, idx, direction, T, S, H, pip, markup_pips, slippage_pips=slippage_pips, target_extra_pips=target_extra_pips)
            col = np.full(len(ords), np.nan); col[rows] = r.net_r[mode]
            oc = np.full(len(ords), 9, dtype=np.int8); oc[rows] = r.outcome
            keys.append((pair, sid, direction, T, S, H)); cols.append(col); codes[keys[-1]] = oc
    return ords, keys, np.column_stack(cols), codes
