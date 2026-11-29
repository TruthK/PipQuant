"""A-share trading calendar and the run time window.

Trading days follow the Chinese work calendar (holidays and make-up workdays)
but exclude weekends that are only make-up workdays: the exchange does not
trade on those.  All datetimes are naive Asia/Shanghai wall-clock values, the
same convention the core project uses.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

import chinese_calendar

from .domain import TimeWindow


def is_trading_day(day: date) -> bool:
    """True when the A-share market trades on ``day``."""

    if day.weekday() >= 5:
        return False
    return not chinese_calendar.is_holiday(day)


def previous_trading_day(day: date) -> date:
    """The last trading day strictly before ``day``."""

    cursor = day - timedelta(days=1)
    for _ in range(60):
        if is_trading_day(cursor):
            return cursor
        cursor -= timedelta(days=1)
    raise ValueError(f"无法在 {day} 之前找到 A 股交易日")


def time_window(now: datetime, anchor: str) -> TimeWindow:
    """最近一个 A 股交易日 ``anchor`` 至 ``now`` 的闭区间。

    If today is a trading day and the run starts at or after the anchor, the
    window starts today.  Otherwise it starts at the previous trading day's
    anchor, so an early run still covers the last completed session.
    """

    anchor_time = time.fromisoformat(anchor)
    today = now.date()
    if is_trading_day(today) and now.time() >= anchor_time:
        start = datetime.combine(today, anchor_time)
    else:
        start = datetime.combine(previous_trading_day(today), anchor_time)
    if now < start:
        raise ValueError(f"运行时刻 {now} 早于时间窗起点 {start}")
    return TimeWindow(start=start, end=now)


def calendar_days(window: TimeWindow) -> int:
    """Inclusive calendar-day count covered by the window."""

    return (window.end.date() - window.start.date()).days + 1
