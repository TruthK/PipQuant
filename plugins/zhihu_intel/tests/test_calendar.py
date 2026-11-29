from datetime import date, datetime

import pytest
from zhihu_intel.calendar_utils import (
    calendar_days,
    is_trading_day,
    previous_trading_day,
    time_window,
)


def test_weekends_and_holidays_are_not_trading_days():
    assert is_trading_day(date(2026, 11, 13)) is True
    assert is_trading_day(date(2026, 11, 14)) is False
    assert is_trading_day(date(2026, 10, 1)) is False


def test_previous_trading_day_skips_weekend():
    assert previous_trading_day(date(2026, 11, 16)) == date(2026, 11, 13)


def test_time_window_starts_at_previous_trading_day_anchor():
    window = time_window(datetime(2026, 11, 16, 9, 0), "14:30")

    assert window.start == datetime(2026, 11, 13, 14, 30)
    assert window.end == datetime(2026, 11, 16, 9, 0)
    assert window.contains(datetime(2026, 11, 14, 9, 0)) is True
    assert window.contains(datetime(2026, 11, 13, 14, 0)) is False


def test_calendar_days_is_inclusive_for_early_run():
    window = time_window(datetime(2026, 11, 16, 9, 0), "14:30")
    assert calendar_days(window) == 4


def test_time_window_uses_today_after_anchor():
    window = time_window(datetime(2026, 11, 16, 15, 0), "14:30")

    assert window.start == datetime(2026, 11, 16, 14, 30)
    assert calendar_days(window) == 1


def test_run_before_anchor_uses_previous_trading_day():
    window = time_window(datetime(2026, 11, 17, 10, 0), "14:30")
    assert window.start == datetime(2026, 11, 16, 14, 30)


def test_invalid_anchor_is_rejected():
    with pytest.raises(ValueError):
        time_window(datetime(2026, 11, 16, 9, 0), "25:00")
