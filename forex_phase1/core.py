"""Core Phase 1 objects: instruments, cost models, expectancy, snapshots.

Design rules enforced here (from the project specification):
  * every number must be finite;  * every timestamp must be timezone-aware UTC;
  * costs are expressed in R as well as money, because cost relative to the stop
    distance is what decides whether a small-target idea can survive;
  * derived features must carry a formula (no unexplained numbers).
"""
from __future__ import annotations

import json
import math
import numbers
import re
from collections import deque
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any, Iterable, Mapping

SNAPSHOT_TIMEFRAMES = ("tick", "1m", "5m", "15m", "30m", "1h", "4h", "1d")
_LABEL_RE = re.compile(r"^[A-Z][A-Z0-9_]{1,31}$")


# ----------------------------------------------------------------- helpers
def require_utc(dt: datetime, name: str) -> None:
    if not isinstance(dt, datetime):
        raise ValueError(f"{name} must be a datetime")
    if dt.tzinfo is None or dt.utcoffset() is None or dt.utcoffset().total_seconds() != 0:
        raise ValueError(f"{name} must be timezone-aware UTC")


def finite(x: Any, name: str) -> float:
    """Accepts int/float and numpy scalars (numbers.Real); rejects bool, NaN, inf."""
    if isinstance(x, bool) or not isinstance(x, numbers.Real) or not math.isfinite(x):
        raise ValueError(f"{name} must be a finite number, got {x!r}")
    return x


def _json_safe(obj: Any, name: str) -> None:
    """Reject NaN/inf and non-serialisable content (strict JSON only)."""
    try:
        json.dumps(obj, allow_nan=False)
    except (TypeError, ValueError) as e:
        raise ValueError(f"{name} is not strict-JSON serialisable (NaN/inf/objects not allowed): {e}")


# -------------------------------------------------------------- instrument
@dataclass(frozen=True)
class Instrument:
    symbol: str
    base_currency: str
    quote_currency: str
    pip_size: float
    price_precision: int
    contract_size: int = 100000
    min_lot: float = 0.01
    lot_step: float = 0.01
    enabled: bool = True
    version: int = 1
    nonstandard_pip: bool = False  # set True only for exotic/CFD-style symbols

    def __post_init__(self):
        b, q, s = self.base_currency.upper(), self.quote_currency.upper(), self.symbol.upper()
        if len(b) != 3 or len(q) != 3 or b == q or s != b + q:
            raise ValueError("symbol must be BASEQUOTE with distinct three-letter currencies")
        for n in ("pip_size", "min_lot", "lot_step"):
            if finite(getattr(self, n), n) <= 0:
                raise ValueError(f"{n} must be positive")
        if self.price_precision < 0 or self.contract_size <= 0 or self.version < 1:
            raise ValueError("Invalid precision, contract or version setting")
        if not self.nonstandard_pip:
            expected = 0.01 if q == "JPY" else 0.0001
            if not math.isclose(self.pip_size, expected, rel_tol=1e-9):
                raise ValueError(f"{s}: standard pip is {expected}, got {self.pip_size} "
                                 "(set nonstandard_pip=True to override deliberately)")
            digits = round(-math.log10(self.pip_size))
            if self.price_precision not in (digits, digits + 1):
                raise ValueError(f"{s}: price_precision must be {digits} or {digits + 1}")
        object.__setattr__(self, "symbol", s)
        object.__setattr__(self, "base_currency", b)
        object.__setattr__(self, "quote_currency", q)


# --------------------------------------------------------------- cost model
@dataclass(frozen=True)
class CostModel:
    """Versioned broker cost assumptions.

    spread_pips is the *modelled all-in quoted spread*. When you simulate fills on real
    bid/ask data, pass spread_pips_override=<broker markup only> to calculate costs so the
    spread is not counted twice.
    provenance records where the numbers came from; defaults to an explicit warning.
    SWAP SIGN: swap_*_pips_per_lot_per_night uses the broker/MT5 convention, positive = you RECEIVE, negative = you PAY.
    In trade-cost output "swap_pips"/"swap_cost" are COSTS (positive = you pay), i.e. minus the broker value.
    """
    model_id: str
    instrument: str
    spread_pips: float
    commission_round_turn_per_lot: float = 0.0
    slippage_pips_per_side: float = 0.0
    swap_long_pips_per_lot_per_night: float = 0.0
    swap_short_pips_per_lot_per_night: float = 0.0
    account_currency: str = "USD"
    broker: str = "UNSPECIFIED"
    effective_from: datetime | None = None
    version: int = 1
    provenance: str = "UNVERIFIED_ASSUMPTION"

    def __post_init__(self):
        if self.effective_from is None:
            raise ValueError("effective_from is required (explicit UTC datetime) so cost models are reproducible")
        require_utc(self.effective_from, "effective_from")
        if not self.model_id or not self.instrument or self.version < 1:
            raise ValueError("model_id, instrument and positive version are required")
        for n in ("spread_pips", "commission_round_turn_per_lot", "slippage_pips_per_side"):
            if finite(getattr(self, n), n) < 0:
                raise ValueError(f"{n} must be non-negative")
        # swap may legitimately be negative (a credit) but must be finite
        finite(self.swap_long_pips_per_lot_per_night, "swap_long")
        finite(self.swap_short_pips_per_lot_per_night, "swap_short")
        object.__setattr__(self, "instrument", self.instrument.upper())
        object.__setattr__(self, "account_currency", self.account_currency.upper())


# --------------------------------------------------------------- snapshots
@dataclass(frozen=True)
class MarketSnapshot:
    """A point-in-time observation. features must be {name: {"value":..., "kind": "raw"|"derived",
    "formula": "..."}}; derived features without a formula are rejected."""
    snapshot_id: str
    observed_at: datetime
    received_at: datetime
    instrument: str
    session: str
    bid: float
    ask: float
    source: str
    timeframe: str = "1m"
    atr_pips: float | None = None
    volatility_percentile: float | None = None
    session_high: float | None = None
    session_low: float | None = None
    previous_session_high: float | None = None
    previous_session_low: float | None = None
    features: dict[str, Any] = field(default_factory=dict)
    raw_payload: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 2

    def __post_init__(self):
        require_utc(self.observed_at, "observed_at")
        require_utc(self.received_at, "received_at")
        if self.received_at < self.observed_at:
            raise ValueError("received_at cannot precede observed_at")
        if not self.snapshot_id or not self.source:
            raise ValueError("snapshot_id and source are required")
        finite(self.bid, "bid"); finite(self.ask, "ask")
        if self.bid <= 0 or self.ask < self.bid:
            raise ValueError("Require 0 < bid <= ask")
        if not _LABEL_RE.match(self.session):
            raise ValueError("session must be an UPPER_SNAKE label, e.g. LONDON_OPEN or UNLABELLED")
        if self.timeframe not in SNAPSHOT_TIMEFRAMES:
            raise ValueError(f"timeframe must be one of {SNAPSHOT_TIMEFRAMES}")
        for n in ("atr_pips", "session_high", "session_low", "previous_session_high", "previous_session_low"):
            v = getattr(self, n)
            if v is not None and finite(v, n) < 0:
                raise ValueError(f"{n} cannot be negative")
        if self.volatility_percentile is not None and not 0 <= finite(self.volatility_percentile, "volatility_percentile") <= 1:
            raise ValueError("volatility_percentile must be in [0,1]")
        if self.session_high is not None and self.session_low is not None and self.session_high < self.session_low:
            raise ValueError("session_high < session_low")
        for name, f in self.features.items():
            if not isinstance(f, Mapping) or "value" not in f or f.get("kind") not in ("raw", "derived"):
                raise ValueError(f"feature {name!r} must be {{'value':..,'kind':'raw'|'derived',..}}")
            if f["kind"] == "derived" and not f.get("formula"):
                raise ValueError(f"derived feature {name!r} must carry a formula")
        _json_safe(self.features, "features")
        _json_safe(self.raw_payload, "raw_payload")
        object.__setattr__(self, "instrument", self.instrument.upper())
        for n in ("bid", "ask", "atr_pips", "volatility_percentile", "session_high", "session_low",
                  "previous_session_high", "previous_session_low"):
            v = getattr(self, n)
            if v is not None:
                object.__setattr__(self, n, float(v))   # 1 and 1.0 must produce identical stored content

    @property
    def mid(self) -> float:
        return (self.bid + self.ask) / 2

    @property
    def spread_price(self) -> float:
        return self.ask - self.bid

    def to_dict(self) -> dict:
        d = asdict(self)
        d["observed_at"] = self.observed_at.isoformat()
        d["received_at"] = self.received_at.isoformat()
        d["mid"] = self.mid
        d["spread_price"] = self.spread_price
        return d


# --------------------------------------------------------------- expectancy
def calculate_expectancy(win_probability, loss_probability, average_win_r, average_loss_r, cost_r=0.0):
    """E(R) = P(W)*W - P(L)*L - C, with ambiguous outcomes kept (neither win nor loss).

    average_win_r / average_loss_r must be GROSS of costs, because C is subtracted separately; passing net
    values AND a cost double-counts. cost_r may be negative (a net credit, e.g. positive swap).
    """
    vals = (win_probability, loss_probability, average_win_r, average_loss_r, cost_r)
    for v, n in zip(vals, ("win_probability", "loss_probability", "average_win_r", "average_loss_r", "cost_r")):
        finite(v, n)
    if win_probability < 0 or loss_probability < 0 or win_probability + loss_probability > 1 + 1e-12:
        raise ValueError("Win/loss probabilities must be non-negative and sum to at most 1")
    if average_win_r < 0 or average_loss_r < 0:
        raise ValueError("Win and loss magnitudes must be non-negative")
    decisive = win_probability + loss_probability
    be = None
    if decisive and average_win_r + average_loss_r:
        be = (average_loss_r + cost_r / decisive) / (average_win_r + average_loss_r)
    return {
        "expectancy_r": win_probability * average_win_r - loss_probability * average_loss_r - cost_r,
        "win_probability": win_probability,
        "loss_probability": loss_probability,
        "ambiguous_probability": max(0.0, 1 - decisive),
        "average_win_r": average_win_r,
        "average_loss_r": average_loss_r,
        "cost_r": cost_r,
        "break_even_win_rate_among_decisive": be,
        "break_even_reachable": (be is not None and be <= 1.0),
    }


def summarize_r_results(realized_r: Iterable[float]):
    """Summarise *net* realized R (costs already deducted).

    expectancy_ci95_naive is an iid normal-approximation interval for DESCRIPTION ONLY: it is not valid for
    skewed, overlapping or autocorrelated results. Inference in the study uses the block bootstrap instead.
    """
    xs = list(realized_r)
    if not xs:
        raise ValueError("Provide at least one finite net R result")
    for x in xs:
        finite(x, "realized_r")
    n = len(xs)
    wins, losses = [x for x in xs if x > 0], [x for x in xs if x < 0]
    gross_loss = abs(sum(losses))
    mean = sum(xs) / n
    sd = se = lo = hi = None
    if n >= 2:
        sd = math.sqrt(sum((x - mean) ** 2 for x in xs) / (n - 1))
        se = sd / math.sqrt(n)
        lo, hi = mean - 1.96 * se, mean + 1.96 * se
    return {
        "n": n, "win_rate": len(wins) / n, "loss_rate": len(losses) / n,
        "flat_rate": (n - len(wins) - len(losses)) / n,
        "average_win_r": sum(wins) / len(wins) if wins else 0.0,
        "average_loss_r": gross_loss / len(losses) if losses else 0.0,
        "expectancy_r": mean, "stdev_r": sd, "stderr_r": se,
        "expectancy_ci95_naive": (lo, hi), "n_at_least_30": n >= 30,
        "profit_factor": (sum(wins) / gross_loss) if gross_loss else None,   # None = undefined (no losses)
    }


# ------------------------------------------------------------ FX conversion
def _fx_convert(source, target, rates: Mapping[str, float]):
    if source == target:
        return 1.0
    graph: dict[str, list] = {}
    for pair, rate in rates.items():
        pair = pair.upper()
        if len(pair) != 6 or finite(rate, pair) <= 0:
            raise ValueError(f"Invalid FX conversion rate: {pair}")
        b, q = pair[:3], pair[3:]
        graph.setdefault(b, []).append((q, rate))
        graph.setdefault(q, []).append((b, 1 / rate))
    queue, seen = deque([(source, 1.0)]), {source}
    while queue:
        ccy, factor = queue.popleft()
        for nxt, rate in graph.get(ccy, []):
            if nxt == target:
                return factor * rate
            if nxt not in seen:
                seen.add(nxt)
                queue.append((nxt, factor * rate))
    raise ValueError(f"No conversion path from {source} to {target}; supply conversion_rates")


def pip_value_per_lot(instrument: Instrument, account_currency: str, conversion_rates=None) -> float:
    quote_amount = instrument.pip_size * instrument.contract_size
    return quote_amount * _fx_convert(instrument.quote_currency, account_currency.upper(), conversion_rates or {})


# -------------------------------------------------------------------- costs
def calculate_trade_cost(instrument, cost_model, lots=1.0, account_currency=None, conversion_rates=None,
                         nights_held=0, direction="long", spread_pips_override=None):
    """Money cost of one round trip, plus the same cost in pips.

    nights_held may be fractional/weighted (see sessions.rollover_nights, Wednesday = 3).
    """
    if instrument.symbol != cost_model.instrument:
        raise ValueError("Cost model instrument does not match")
    finite(lots, "lots"); finite(nights_held, "nights_held")
    if lots <= 0 or nights_held < 0 or direction not in ("long", "short"):
        raise ValueError("Invalid lots, nights_held or direction")
    spread_pips = cost_model.spread_pips if spread_pips_override is None else finite(spread_pips_override, "spread_pips_override")
    if spread_pips < 0:
        raise ValueError("spread_pips_override must be non-negative")
    ccy = (account_currency or cost_model.account_currency).upper()
    pip = pip_value_per_lot(instrument, ccy, conversion_rates)
    swap_per_night = (cost_model.swap_long_pips_per_lot_per_night if direction == "long"
                      else cost_model.swap_short_pips_per_lot_per_night)
    swap_pips = -swap_per_night * nights_held   # broker convention: positive swap = credit, so COST = -swap
    # commission is quoted in the MODEL's account currency; convert if the caller overrides the currency
    comm_per_lot = cost_model.commission_round_turn_per_lot * _fx_convert(cost_model.account_currency, ccy, conversion_rates or {})
    commission_pips = comm_per_lot / pip  # commission per lot -> pips
    spread = spread_pips * pip * lots
    slippage = 2 * cost_model.slippage_pips_per_side * pip * lots
    commission = comm_per_lot * lots
    swap = swap_pips * pip * lots
    return {
        "account_currency": ccy, "pip_value_per_lot": pip,
        "spread_cost": spread, "slippage_cost": slippage,
        "commission_cost": commission, "swap_cost": swap,
        "total_cost": spread + slippage + commission + swap,
        "spread_pips": spread_pips, "commission_pips": commission_pips, "swap_pips": swap_pips,
        "estimated_cost_pips": spread_pips + 2 * cost_model.slippage_pips_per_side + commission_pips + swap_pips,
    }


def cost_in_r(instrument, cost_model, stop_pips, **kw):
    """Round-trip cost as a fraction of the risk (1R = stop distance). Accepts calculate_trade_cost kwargs.
    cost_r is negative when a swap credit outweighs the other costs."""
    if finite(stop_pips, "stop_pips") <= 0:
        raise ValueError("stop_pips must be positive")
    kw.setdefault("lots", 1.0)
    c = calculate_trade_cost(instrument, cost_model, **kw)
    c["stop_pips"] = stop_pips
    c["cost_r"] = c["estimated_cost_pips"] / stop_pips
    return c
