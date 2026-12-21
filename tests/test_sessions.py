from datetime import datetime, timezone, date, time, timedelta
from zoneinfo import ZoneInfo
import pytest
from forex_phase1.sessions import *
from forex_phase1.sessions import DEFAULT_WINDOWS

UTC = timezone.utc
NYZ = ZoneInfo("America/New_York")
def u(*a): return datetime(*a, tzinfo=UTC)
NYO = next(w for w in DEFAULT_WINDOWS if w.name == "NY_OPEN")
LDN = next(w for w in DEFAULT_WINDOWS if w.name == "LONDON_OPEN")

def test_winter_and_summer_utc_bounds_for_same_ny_clock():
    assert NYO.bounds_utc(date(2026, 1, 12)) == (u(2026, 1, 12, 13), u(2026, 1, 12, 14))   # 08:00-09:00 EST = UTC-5
    assert NYO.bounds_utc(date(2026, 7, 13)) == (u(2026, 7, 13, 12), u(2026, 7, 13, 13))   # 08:00-09:00 EDT = UTC-4

def test_us_spring_forward_week():
    # US DST began 8 Mar 2026. Friday 6 Mar still EST, Monday 9 Mar EDT.
    assert NYO.bounds_utc(date(2026, 3, 6))[0] == u(2026, 3, 6, 13)
    assert NYO.bounds_utc(date(2026, 3, 9))[0] == u(2026, 3, 9, 12)

def test_us_fall_back_week():
    # US DST ended 1 Nov 2026.
    assert NYO.bounds_utc(date(2026, 10, 30))[0] == u(2026, 10, 30, 12)
    assert NYO.bounds_utc(date(2026, 11, 2))[0] == u(2026, 11, 2, 13)

def test_nonexistent_local_time_returns_none():
    w = SessionWindow("GAP_TEST", time(2, 30), time(4, 0))
    assert w.bounds_utc(date(2026, 3, 8)) is None             # 02:30 does not exist on spring-forward day
    assert w.bounds_utc(date(2026, 3, 9)) is not None

def test_ambiguous_local_time_uses_first_occurrence():
    w = SessionWindow("FOLD_TEST", time(1, 30), time(4, 0))
    s, _ = w.bounds_utc(date(2026, 11, 1))
    assert s == u(2026, 11, 1, 5, 30)                          # 01:30 EDT (UTC-4), first occurrence

def test_overnight_window():
    w = SessionWindow("ASIA_TEST", time(19, 0), time(3, 0))
    s, e = w.bounds_utc(date(2026, 1, 12))
    assert (s, e) == (u(2026, 1, 13, 0), u(2026, 1, 13, 8))

def test_uk_us_dst_mismatch_london_local_window_shifts_in_ny_time():
    # 2026: US DST starts 8 Mar, UK on 29 Mar -> for ~3 weeks London is 4h (not 5h) ahead of NY.
    ldn_local = SessionWindow("LDN_LOCAL", time(8, 0), time(11, 0), tz="Europe/London")
    early_march = ldn_local.bounds_utc(date(2026, 3, 16))[0].astimezone(NYZ).time()   # London GMT, NY EDT
    mid_jan = ldn_local.bounds_utc(date(2026, 1, 12))[0].astimezone(NYZ).time()
    assert early_march == time(4, 0) and mid_jan == time(3, 0)

def test_market_open_boundaries_winter_and_summer():
    assert not is_market_open(u(2026, 1, 4, 21, 59)) and is_market_open(u(2026, 1, 4, 22, 0))    # Sun 17:00 EST
    assert not is_market_open(u(2026, 7, 5, 20, 59)) and is_market_open(u(2026, 7, 5, 21, 0))    # Sun 17:00 EDT
    assert is_market_open(u(2026, 1, 9, 21, 59)) and not is_market_open(u(2026, 1, 9, 22, 0))    # Fri close
    assert not is_market_open(u(2026, 1, 10, 12))                                                  # Saturday

def test_fx_trading_date_rolls_at_1700_ny():
    assert fx_trading_date(u(2026, 1, 12, 21, 59)) == date(2026, 1, 12)    # Mon 16:59 NY
    assert fx_trading_date(u(2026, 1, 12, 22, 0)) == date(2026, 1, 13)     # Mon 17:00 NY
    assert fx_trading_date(u(2026, 1, 4, 22, 0)) == date(2026, 1, 5)       # Sunday open belongs to Monday

def test_default_windows_do_not_overlap():
    for i in range(0, 24 * 60, 5):                               # every 5 minutes of a winter Tuesday and a summer Tuesday
        for base in (u(2026, 1, 13, 5, 0), u(2026, 7, 14, 4, 0)):
            assert len(active_windows(base + timedelta(minutes=i))) <= 1

def test_active_windows_labels_and_off_session():
    assert active_windows(u(2026, 1, 12, 8, 30)) == ("LONDON_OPEN",)      # 03:30 NY
    assert active_windows(u(2026, 1, 12, 7, 30)) == ("LONDON_PREOPEN",)   # 02:30 NY
    assert active_windows(u(2026, 1, 12, 12, 30)) == ("NY_PREOPEN",)      # 07:30 NY
    assert primary_label(u(2026, 1, 12, 20, 0)) == UNLABELLED  # 15:00 NY
    assert primary_label(u(2026, 1, 10, 8, 30)) == UNLABELLED  # Saturday even though clock matches

def test_overnight_asian_window_through_midnight_ny():
    # Tue 12 Jan 2026 19:00 NY = Wed 00:00 UTC; Asian window runs until Wed 00:00 NY = 05:00 UTC
    assert active_windows(u(2026, 1, 13, 0, 0)) == ("ASIAN_OPEN",)
    assert active_windows(u(2026, 1, 13, 4, 59)) == ("ASIAN_OPEN",)      # 23:59 NY
    assert active_windows(u(2026, 1, 13, 5, 0)) == ()                    # 00:00 NY
    assert active_windows(u(2026, 7, 14, 0, 0)) == ("ASIAN_OPEN",)       # summer: 00:00 UTC = 20:00 EDT, inside
    assert active_windows(u(2026, 7, 13, 22, 59)) == ()                  # 18:59 EDT, before 19:00
    assert active_windows(u(2026, 7, 13, 23, 0)) == ("ASIAN_OPEN",)      # 19:00 EDT exactly
    assert active_windows(u(2026, 7, 14, 3, 59)) == ("ASIAN_OPEN",)      # 23:59 EDT
    assert active_windows(u(2026, 7, 14, 4, 0)) == ()                    # 00:00 EDT, end exclusive

def test_sunday_evening_asian_window_only_after_market_open():
    assert active_windows(u(2026, 1, 4, 21, 0)) == ()                    # Sun 16:00 NY, closed
    assert active_windows(u(2026, 1, 5, 0, 30)) == ("ASIAN_OPEN",)       # Sun 19:30 NY, open
    assert active_windows(u(2026, 1, 10, 1, 0)) == ()                    # Fri 20:00 NY, closed

def test_window_end_is_exclusive():
    assert "NY_OPEN" in active_windows(u(2026, 1, 12, 13, 59)) and "NY_OPEN" not in active_windows(u(2026, 1, 12, 14, 0))

def test_known_labels_include_off_session():
    assert UNLABELLED in known_labels() and "NY_OPEN" in known_labels()

def test_rollover_nights():
    mon = u(2026, 1, 12, 13); tue = u(2026, 1, 13, 13)
    assert rollover_nights(mon, mon + timedelta(hours=3)) == 0              # intraday session trade pays no swap
    assert rollover_nights(mon, tue) == 1                                   # crosses Mon 17:00
    assert rollover_nights(u(2026, 1, 13, 13), u(2026, 1, 14, 13)) == 1     # Tue 08:00 NY -> Wed 08:00 NY crosses Tue 17:00 only
    assert rollover_nights(u(2026, 1, 14, 13), u(2026, 1, 15, 13)) == 3     # crosses Wed 17:00 = triple
    assert rollover_nights(u(2026, 1, 16, 13), u(2026, 1, 19, 13)) == 1     # Fri -> Mon crosses Fri 17:00 only
    assert rollover_nights(u(2026, 1, 12, 13), u(2026, 1, 19, 13)) == 7     # a full week = 1+1+3+1+1
    assert rollover_nights(u(2026, 1, 14, 13), u(2026, 1, 15, 13), triple_weekday=4) == 1  # broker-configurable

def test_rollover_dst_boundary():
    # 17:00 NY is 21:00 UTC in summer; a trade ending 20:59 UTC in July has NOT crossed rollover, 21:00 has.
    assert rollover_nights(u(2026, 7, 13, 13), u(2026, 7, 13, 20, 59)) == 0
    assert rollover_nights(u(2026, 7, 13, 13), u(2026, 7, 13, 21, 0)) == 1

def test_rollover_rejects_reversed():
    with pytest.raises(ValueError): rollover_nights(u(2026, 1, 13), u(2026, 1, 12))


def test_default_window_boundaries_match_user_definitions():     # pins every start/end (a 02:00->01:00 mutation survived before)
    got = {w.name: (w.start, w.end) for w in DEFAULT_WINDOWS}
    assert got == {"ASIAN_OPEN": (time(19, 0), time(0, 0)), "LONDON_PREOPEN": (time(2, 0), time(3, 0)),
                   "LONDON_OPEN": (time(3, 0), time(5, 0)), "NY_PREOPEN": (time(7, 0), time(8, 0)),
                   "NY_OPEN": (time(8, 0), time(9, 0)), "MID_MORNING": (time(9, 0), time(10, 0)),
                   "LONDON_CLOSE": (time(10, 0), time(12, 0))}
    assert {w.name for w in DEFAULT_WINDOWS if w.provisional} == {"ASIAN_OPEN", "MID_MORNING"}

def test_london_label_is_new_york_clock_not_london_clock():
    # 16 Mar 2026: US already on EDT, UK still GMT -> 03:00 New York is 07:00 London, one hour BEFORE London opens.
    ts = u(2026, 3, 16, 7, 0)
    assert active_windows(ts) == ("LONDON_OPEN",)
    assert ts.astimezone(ZoneInfo("Europe/London")).time() == time(7, 0)
    # a window defined on the London clock does open at 08:00 London on that date
    w = SessionWindow("LDN_LOCAL", time(8, 0), time(9, 0), tz="Europe/London")
    assert w.bounds_utc(date(2026, 3, 16))[0] == u(2026, 3, 16, 8, 0)

def test_uk_us_dst_mismatch_weekday_count_2026():
    n = 0
    d = date(2026, 1, 1)
    while d.year == 2026:
        if d.weekday() < 5:
            ny = datetime.combine(d, time(3, 0)).replace(tzinfo=NYZ).astimezone(ZoneInfo("Europe/London")).time()
            n += ny != time(8, 0)
        d += timedelta(days=1)
    assert n == 20
