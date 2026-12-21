"""Trade simulator for the family-1 event study (pre-registration v1.1).

All price comparisons are done in PIPS RELATIVE TO THE ENTRY PRICE, rounded to 1e-6 pip, so a
target of exactly 5.0 pips is not missed because of binary floating point (1.10005+0.0005 != 1.10055).

Direction trick: a short trade on (ask) prices is the mirror image of a long trade on (bid) prices
after negating the prices, so both directions share one code path:
    long : entry=ask_open[0]; favourable=bid_high; adverse=bid_low; open=bid_open; close=bid_close
    short: entry=bid_open[0]; favourable=-ask_low; adverse=-ask_high; open=-ask_open; close=-ask_close (all negated)
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np

NY = ZoneInfo("America/New_York")
UTC = timezone.utc
PIP = {"EURUSD": 1e-4, "GBPUSD": 1e-4, "USDJPY": 1e-2}
SLIPPAGE_PIPS = 0.2
MAX_ENTRY_WAIT_MINUTES = 5

TARGET, STOP, TIMEOUT, AMBIGUOUS, DISCARD = 1, -1, 0, 2, 9
PRICE_KEYS = ("bid_o", "bid_h", "bid_l", "bid_c", "ask_o", "ask_h", "ask_l", "ask_c")


@dataclass
class CellResult:
    outcome: np.ndarray          # int8 codes above
    net_r: dict                  # {"primary","ambig_win","ambig_split"} float arrays, NaN where discarded
    gross_pips_primary: np.ndarray
    discard_reason: np.ndarray   # '' | 'range' | 'no_entry_bar' | 'data_gap'


def _longest_nan_run(miss: np.ndarray) -> np.ndarray:
    run = np.zeros(miss.shape[0], dtype=np.int32)
    best = np.zeros(miss.shape[0], dtype=np.int32)
    for j in range(miss.shape[1]):
        run = (run + 1) * miss[:, j]
        best = np.maximum(best, run)
    return best


def _first_true(mask: np.ndarray, H: int) -> np.ndarray:
    anyhit = mask.any(axis=1)
    return np.where(anyhit, mask.argmax(axis=1), H)   # H means "never"


def simulate_cell(a: dict, idx: np.ndarray, direction: str, T: float, S: float, H: int, pip: float,
                  markup_pips: float, slippage_pips: float = SLIPPAGE_PIPS, target_extra_pips: float = 0.0) -> CellResult:
    """Simulate one entry per element of `idx` (row index of the entry bar in the dense minute arrays; -1 = no entry bar).

    Bars evaluated: entry bar and the next H-1 bars (minutes entry..entry+H-1). Timeout exit is the close of the
    last AVAILABLE bar in that range. Minutes without a bar (no quotes) are skipped, never discarded: missing
    minutes are mostly no-tick minutes, and dropping such trades would condition on the future.
    markup_pips widens the broker quote symmetrically (ask + m/2, bid - m/2) BEFORE simulation, so triggers and
    fills see the broker's prices; only slippage is deducted afterwards.
    target_extra_pips (>=0, default 0) requires price to trade THROUGH the target by that much before it fills
    (conservative-fill sensitivity); the fill price is still the target.
    """
    if direction not in ("long", "short"):
        raise ValueError("direction")
    if T <= 0 or S <= 0 or H < 1:
        raise ValueError("T, S, H must be positive")
    idx = np.asarray(idx, dtype=np.int64)
    n_rows = len(a["bid_o"])
    N = len(idx)
    has_idx = idx >= 0
    cols = np.where(has_idx, idx, 0)[:, None] + np.arange(H)[None, :]
    in_range = has_idx & (cols[:, -1] < n_rows) if N else np.zeros(0, bool)
    cols = np.clip(cols, 0, n_rows - 1)
    g = {k: a[k][cols] for k in PRICE_KEYS}
    half = markup_pips * pip / 2.0
    for k in ("ask_o", "ask_h", "ask_l", "ask_c"):
        g[k] = g[k] + half
    for k in ("bid_o", "bid_h", "bid_l", "bid_c"):
        g[k] = g[k] - half
    if direction == "long":
        hi, lo, op, cl = g["bid_h"], g["bid_l"], g["bid_o"], g["bid_c"]
        entry = g["ask_o"][:, 0]
    else:
        hi, lo, op, cl = -g["ask_l"], -g["ask_h"], -g["ask_o"], -g["ask_c"]
        entry = -g["bid_o"][:, 0]
    entry_ok = ~np.isnan(entry) & has_idx
    reason = np.full(N, "", dtype=object)
    reason[~entry_ok] = "no_entry_bar"
    reason[has_idx & ~in_range] = "range"
    ok = reason == ""

    with np.errstate(invalid="ignore"):
        hi_p = np.round((hi - entry[:, None]) / pip, 6)
        lo_p = np.round((lo - entry[:, None]) / pip, 6)
        op_p = np.round((op - entry[:, None]) / pip, 6)
        cl_p = np.round((cl - entry[:, None]) / pip, 6)
    th, sh = hi_p >= T + target_extra_pips, lo_p <= -S
    tf, sf = _first_true(th, H), _first_true(sh, H)
    rows = np.arange(N)
    stop_fill = np.fmin(-S, op_p[rows, np.clip(sf, 0, H - 1)])      # worse of stop level and bar open
    last_valid = np.where(~np.isnan(cl_p), np.arange(H)[None, :], -1).max(axis=1)
    timeout_fill = cl_p[rows, np.clip(last_valid, 0, H - 1)]

    is_t = tf < sf
    is_s = sf < tf
    is_a = (tf == sf) & (tf < H)
    is_to = (tf == H) & (sf == H)
    outcome = np.full(N, DISCARD, dtype=np.int8)
    outcome[ok & is_t] = TARGET
    outcome[ok & is_s] = STOP
    outcome[ok & is_a] = AMBIGUOUS
    outcome[ok & is_to] = TIMEOUT

    def net(gross, slip_exit):
        return (gross - slippage_pips - slip_exit * slippage_pips) / S

    nan = np.full(N, np.nan)
    gross_t = np.full(N, float(T))
    results = {}
    # primary: ambiguous counted as a stop-out
    gp = np.where(is_t, gross_t, np.where(is_s | is_a, stop_fill, timeout_fill))
    slip_exit = np.where(is_t, 0.0, 1.0)
    results["primary"] = np.where(ok, net(gp, slip_exit), nan)
    # sensitivity: ambiguous counted as a win
    gp_w = np.where(is_t | is_a, gross_t, np.where(is_s, stop_fill, timeout_fill))
    results["ambig_win"] = np.where(ok, net(gp_w, np.where(is_t | is_a, 0.0, 1.0)), nan)
    # sensitivity: ambiguous split half win / half stop
    r_win = net(gross_t, 0.0)
    r_stop = net(stop_fill, 1.0)
    split = np.where(is_a, 0.5 * (r_win + r_stop), results["primary"])
    results["ambig_split"] = np.where(ok, split, nan)
    return CellResult(outcome, results, np.where(ok, gp, nan), reason)


def resolve_entry_idx(a: dict, nominal_idx: np.ndarray, max_wait: int = MAX_ENTRY_WAIT_MINUTES) -> np.ndarray:
    """First existing bar at or after the nominal start minute, waiting at most max_wait minutes; else -1."""
    ok = ~np.isnan(a["ask_o"]) & ~np.isnan(a["bid_o"])
    n = len(ok)
    out = np.full(len(nominal_idx), -1, dtype=np.int64)
    for w in range(max_wait + 1):
        j = nominal_idx + w
        hit = (out < 0) & (nominal_idx >= 0) & (j < n)
        hit[hit] = ok[j[hit]]
        out[hit] = j[hit]
    return out


# ----------------------------------------------------------------- entry times
def local_to_utc_minute(d: date, hhmm: str):
    """New York local date+clock -> UTC datetime, or None if that local time does not exist (DST gap)."""
    h, m = map(int, hhmm.split(":"))
    naive = datetime.combine(d, time(h, m))
    aware = naive.replace(tzinfo=NY, fold=0)
    if aware.astimezone(UTC).astimezone(NY).replace(tzinfo=None) != naive:
        return None
    return aware.astimezone(UTC)
