"""As-of cutoffs.

Every analysis function receives an ``as_of`` time and must never read a bar
after it.  One helper owns that rule so the feature, state and intraday paths
cannot drift apart.
"""

from __future__ import annotations

import pandas as pd

from ..shared import end_of_day, now_local


def coerce_as_of(value) -> pd.Timestamp:
    if value is None:
        return now_local()
    return end_of_day(value)


def filter_as_of(bars: pd.DataFrame | None, as_of: pd.Timestamp) -> pd.DataFrame:
    if bars is None or bars.empty:
        return pd.DataFrame()
    frame = bars.copy()
    frame["bar_time"] = pd.to_datetime(frame["bar_time"])
    if frame["bar_time"].dt.tz is not None:
        frame["bar_time"] = frame["bar_time"].dt.tz_localize(None)
    return (
        frame[frame["bar_time"] <= as_of].sort_values("bar_time").reset_index(drop=True)
    )
