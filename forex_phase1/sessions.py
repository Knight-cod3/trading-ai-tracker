"""DST-aware FX calendar and session windows.

The FX week runs from Sunday 17:00 to Friday 17:00 America/New_York, and the FX "trading day"
rolls at 17:00 New York. Session windows are defined in a named IANA timezone and converted to
UTC per calendar date, so daylight-saving changes (US and UK change on different dates) are handled
by the tz database instead of by hand.

IMPORTANT: DEFAULT_WINDOWS are defined on the NEW YORK clock. A label such as LONDON_OPEN therefore means
"03:00-05:00 New York time", which is the London open only while the UK and US clock changes agree. In 2026 the
two differ on 9-27 March and 26-30 October (20 weekdays, ~8%), when London opens at 04:00 New York. Likewise
ASIAN_OPEN 19:00 NY equals 09:00 Tokyo only in winter. Use a SessionWindow with tz="Europe/London"/"Asia/Tokyo"
for exchange-local timing. UNLABELLED means "outside every defined study window" (it can still be inside the
London or New York session).

Edge-case policy (documented, tested):
  * a local time that does not exist (spring-forward gap) -> bounds_utc returns None (skip that day)
  * a local time that occurs twice (fall-back) -> the first occurrence (fold=0) is used
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from .core import require_utc

NY = ZoneInfo("America/New_York")
UTC = timezone.utc
UNLABELLED = "UNLABELLED"
_NAME_RE = re.compile(r"^[A-Z][A-Z0-9_]{1,31}$")


@dataclass(frozen=True)
class SessionWindow:
    name: str
    start: time
    end: time            # end <= start means the window crosses local midnight
    tz: str = "America/New_York"
    provisional: bool = True   # True until the user confirms the window definition

    def __post_init__(self):
        if not _NAME_RE.match(self.name) or self.name == UNLABELLED:
            raise ValueError("invalid session name")
        if self.start == self.end:
            raise ValueError("window start and end must differ")
        ZoneInfo(self.tz)  # raises if unknown

    def _local_to_utc(self, d: date, t: time) -> datetime | None:
        tz = ZoneInfo(self.tz)
        naive = datetime.combine(d, t)
        aware = naive.replace(tzinfo=tz, fold=0)
        back = aware.astimezone(UTC).astimezone(tz).replace(tzinfo=None)
        if back != naive:        # nonexistent local time (spring-forward gap)
            return None
        return aware.astimezone(UTC)

    def bounds_utc(self, local_date: date):
        s = self._local_to_utc(local_date, self.start)
        e_date = local_date if self.end > self.start else local_date + timedelta(days=1)
        e = self._local_to_utc(e_date, self.end)
        return None if s is None or e is None else (s, e)


# Session windows in New York clock time, per the user's definitions (14 Dec 2026).
# Non-overlapping so every minute has at most one label. "PREOPEN" = the hour the user observes before
# the actual open. The study's *entry start times* are defined separately in the pre-registration.
#   Asian open  : actual 19:00-00:00 (user also quoted a 20:00-00:00 study window -> ambiguous, provisional)
#   London      : session 03:00-12:00; pre-open 02:00-03:00; actual open 03:00-05:00
#   New York    : session 08:00-17:00; pre-open 07:00-08:00; actual open 08:00-09:00
#   London close: 10:00-12:00 ; MID_MORNING 09:00-10:00 comes from the user's earlier notes (provisional)
DEFAULT_WINDOWS: tuple[SessionWindow, ...] = (
    SessionWindow("ASIAN_OPEN", time(19, 0), time(0, 0), provisional=True),
    SessionWindow("LONDON_PREOPEN", time(2, 0), time(3, 0), provisional=False),
    SessionWindow("LONDON_OPEN", time(3, 0), time(5, 0), provisional=False),
    SessionWindow("NY_PREOPEN", time(7, 0), time(8, 0), provisional=False),
    SessionWindow("NY_OPEN", time(8, 0), time(9, 0), provisional=False),
    SessionWindow("MID_MORNING", time(9, 0), time(10, 0), provisional=True),
    SessionWindow("LONDON_CLOSE", time(10, 0), time(12, 0), provisional=False),
)


def known_labels(windows=DEFAULT_WINDOWS) -> frozenset[str]:
    return frozenset(w.name for w in windows) | {UNLABELLED}


# ------------------------------------------------------------ market calendar
def is_market_open(ts_utc: datetime) -> bool:
    """Sunday 17:00 NY <= t < Friday 17:00 NY (holidays are not modelled)."""
    require_utc(ts_utc, "ts_utc")
    ny = ts_utc.astimezone(NY)
    wd, t = ny.weekday(), ny.time()
    if wd <= 3:
        return True
    if wd == 4:
        return t < time(17, 0)
    if wd == 6:
        return t >= time(17, 0)
    return False


def fx_trading_date(ts_utc: datetime) -> date:
    """FX trading day: rolls at 17:00 New York (Sunday 17:00 belongs to Monday)."""
    require_utc(ts_utc, "ts_utc")
    return (ts_utc.astimezone(NY) + timedelta(hours=7)).date()


def active_windows(ts_utc: datetime, windows=DEFAULT_WINDOWS) -> tuple[str, ...]:
    """Names of every window containing ts_utc (empty if the market is closed or none match)."""
    require_utc(ts_utc, "ts_utc")
    if not is_market_open(ts_utc):
        return ()
    out = []
    for w in windows:
        local = ts_utc.astimezone(ZoneInfo(w.tz))
        for d in (local.date(), local.date() - timedelta(days=1)):
            b = w.bounds_utc(d)
            if b and b[0] <= ts_utc < b[1]:
                out.append(w.name)
                break
    return tuple(out)


def primary_label(ts_utc: datetime, windows=DEFAULT_WINDOWS) -> str:
    a = active_windows(ts_utc, windows)
    return a[0] if a else UNLABELLED


def rollover_nights(entry_utc: datetime, exit_utc: datetime, triple_weekday: int = 2) -> int:
    """Swap-weighted nights between entry and exit: each weekday 17:00 NY rollover crossed counts 1,
    except `triple_weekday` (default Wednesday=2) which counts 3. Broker conventions differ; verify."""
    require_utc(entry_utc, "entry_utc"); require_utc(exit_utc, "exit_utc")
    if exit_utc < entry_utc:
        raise ValueError("exit before entry")
    n, d = 0, entry_utc.astimezone(NY).date() - timedelta(days=1)
    last = exit_utc.astimezone(NY).date()
    while d <= last:
        if d.weekday() < 5:
            r = datetime.combine(d, time(17, 0)).replace(tzinfo=NY).astimezone(UTC)
            if entry_utc < r <= exit_utc:
                n += 3 if d.weekday() == triple_weekday else 1
        d += timedelta(days=1)
    return n
