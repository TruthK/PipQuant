"""Local A-share wall-clock time helpers.

The database stores naive timestamps in Asia/Shanghai.  One helper owns the
"date-only means end of day" rule so analysis, CLI and backtest do not each
re-implement it differently.
"""

from __future__ import annotations

from datetime import date, datetime

import pandas as pd

LOCAL_TIMEZONE = "Asia/Shanghai"


def now_local() -> pd.Timestamp:
    """Current Asia/Shanghai wall-clock time as a naive Timestamp."""

    return pd.Timestamp.now(tz=LOCAL_TIMEZONE).tz_localize(None)


def as_naive_timestamp(value: date | datetime | str | pd.Timestamp) -> pd.Timestamp:
    stamp = pd.Timestamp(value)
    if stamp.tzinfo is not None:
        stamp = stamp.tz_localize(None)
    return stamp


def end_of_day(value: date | datetime | str | pd.Timestamp) -> pd.Timestamp:
    """A date-only value means 23:59:59; a value with a time is returned as-is."""

    stamp = as_naive_timestamp(value)
    if stamp == stamp.normalize():
        stamp = stamp + pd.offsets.Second(86399)
    return stamp
