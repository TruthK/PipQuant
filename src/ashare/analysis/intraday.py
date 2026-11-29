"""Intraday features for 09:45 and 14:45 decisions.

Only completed 5-minute bars up to ``as_of`` are read.  Missing or extra bar
labels make ``data_complete`` false instead of being filled.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

import numpy as np
import pandas as pd

from ..shared import session_labels_until
from .selection import coerce_as_of, filter_as_of


@dataclass(frozen=True, slots=True)
class IntradayFeatures:
    data_complete: bool
    last_bar_time: pd.Timestamp | None
    last_price: float | None
    vwap: float | None
    price_vs_vwap: float | None
    momentum_5: float | None
    momentum_bars: int
    day_return: float | None
    bar_count: int
    expected_bars: int
    trade_date: date | None
    day_high: float | None
    day_low: float | None
    day_open: float | None
    gap: float | None
    volume_ratio_same_time: float | None
    cumulative_volume: float | None
    cumulative_amount: float | None


_EMPTY = IntradayFeatures(
    data_complete=False,
    last_bar_time=None,
    last_price=None,
    vwap=None,
    price_vs_vwap=None,
    momentum_5=None,
    momentum_bars=0,
    day_return=None,
    bar_count=0,
    expected_bars=0,
    trade_date=None,
    day_high=None,
    day_low=None,
    day_open=None,
    gap=None,
    volume_ratio_same_time=None,
    cumulative_volume=None,
    cumulative_amount=None,
)


def compute_intraday_features(
    minute_bars: pd.DataFrame,
    as_of: datetime | date | str | None = None,
    previous_close: float | None = None,
) -> IntradayFeatures:
    """Describe the current 5-minute session without reading future bars.

    ``momentum_5`` uses up to five completed bars.  Early in the session it is
    a shorter-window return and ``momentum_bars`` records the actual window;
    no zero is fabricated when fewer than six closes exist.
    """

    cutoff = coerce_as_of(as_of)
    bars = filter_as_of(minute_bars, cutoff)
    if bars.empty:
        return _EMPTY

    bars["trade_date"] = pd.to_datetime(bars["trade_date"]).dt.date
    today = bars["trade_date"].iloc[-1]
    day = bars[bars["trade_date"] == today].copy()
    if day.empty:
        return _EMPTY

    last = day.iloc[-1]
    last_bar_time = pd.Timestamp(last["bar_time"])
    label = last_bar_time.strftime("%H:%M")
    expected_labels = set(session_labels_until(label))
    actual_labels = set(pd.to_datetime(day["bar_time"]).dt.strftime("%H:%M"))
    data_complete = actual_labels == expected_labels and len(day) == len(actual_labels)

    volume = pd.to_numeric(day["volume"], errors="coerce").fillna(0)
    amount = pd.to_numeric(day["amount"], errors="coerce").fillna(0)
    close = pd.to_numeric(day["close"], errors="coerce")
    total_volume = float(volume.sum())
    total_amount = float(amount.sum())
    if total_volume > 0 and total_amount > 0:
        vwap = total_amount / total_volume
    elif total_volume > 0:
        vwap = float((close * volume).sum() / total_volume)
    else:
        vwap = None

    last_price = float(close.iloc[-1])
    day_open = float(pd.to_numeric(day["open"], errors="coerce").iloc[0])
    day_high = float(pd.to_numeric(day["high"], errors="coerce").max())
    day_low = float(pd.to_numeric(day["low"], errors="coerce").min())
    momentum_bars = min(5, len(close) - 1)
    momentum_5 = (
        last_price / float(close.iloc[-momentum_bars - 1]) - 1.0
        if momentum_bars >= 1
        else None
    )
    price_vs_vwap = last_price / vwap - 1.0 if vwap else None
    day_return = last_price / day_open - 1.0 if day_open else None
    gap = (
        day_open / previous_close - 1.0
        if previous_close is not None and previous_close > 0
        else None
    )

    prior = bars[bars["trade_date"] < today].copy()
    volume_ratio_same_time = None
    if not prior.empty:
        prior["_label"] = pd.to_datetime(prior["bar_time"]).dt.strftime("%H:%M")
        prior = prior[prior["_label"] <= label]
        recent_dates = sorted(prior["trade_date"].unique())[-5:]
        samples = []
        for trade_date in recent_dates:
            sample = prior[prior["trade_date"] == trade_date]
            sample_labels = set(sample["_label"])
            if sample_labels != expected_labels or len(sample) != len(sample_labels):
                continue
            samples.append(
                float(pd.to_numeric(sample["volume"], errors="coerce").sum())
            )
        baseline = float(np.mean(samples)) if samples else 0.0
        if baseline > 0:
            volume_ratio_same_time = total_volume / baseline

    return IntradayFeatures(
        data_complete=bool(data_complete),
        last_bar_time=last_bar_time,
        last_price=last_price,
        vwap=vwap,
        price_vs_vwap=price_vs_vwap,
        momentum_5=momentum_5,
        momentum_bars=momentum_bars,
        day_return=day_return,
        bar_count=len(day),
        expected_bars=len(expected_labels),
        trade_date=today,
        day_high=day_high,
        day_low=day_low,
        day_open=day_open,
        gap=gap,
        volume_ratio_same_time=volume_ratio_same_time,
        cumulative_volume=total_volume,
        cumulative_amount=total_amount,
    )
