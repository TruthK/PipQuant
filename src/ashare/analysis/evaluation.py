"""Ex-post evaluation of state signals.

This module answers a different question from ``analysis.py``: after a state
was recorded at time T, what happened in the next N bars?  It uses data after T
only to measure the outcome.  It never feeds that outcome back into a state.

Signal expectations:

* top stage -> price should fall
* bottom stage -> price should rise
* rebound R1-R4 -> price should rise; R5-R6 -> price should fall
* reversal UP -> price should rise; DOWN -> price should fall
"""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np
import pandas as pd

from .constants import REBOUND_DIRECTIONS
from .timeframes import prepare_daily_bars

SIGNAL_DIRECTIONS = {
    "TOP": -1,
    "BOTTOM": 1,
    "REBOUND": 1,
    "REVERSAL_UP": 1,
    "REVERSAL_DOWN": -1,
    "REVERSAL_UP_FAILED": -1,
    "REVERSAL_DOWN_FAILED": 1,
}


def evaluate_state_signals(
    states: pd.DataFrame,
    daily_bars: pd.DataFrame,
    horizons: Iterable[int] = (5, 20),
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return per-signal detail and a grouped summary.

    ``states`` is the ``analysis_states`` frame of one symbol for the ``1d``
    timeframe.  Outcomes use the next bar's adjusted open as entry, so the
    signal bar's own close is never treated as an entry price.
    """

    if states is None or states.empty or daily_bars is None or daily_bars.empty:
        return pd.DataFrame(), pd.DataFrame()
    horizons = tuple(sorted({int(h) for h in horizons if int(h) > 0}))
    if not horizons:
        return pd.DataFrame(), pd.DataFrame()

    prepared = (
        prepare_daily_bars(daily_bars).sort_values("bar_time").reset_index(drop=True)
    )
    prepared["_date"] = pd.to_datetime(prepared["trade_date"]).dt.date
    rows: list[dict] = []

    for _, state in states.iterrows():
        signals = _signals_of(state)
        if not signals:
            continue
        as_of = pd.Timestamp(state["as_of"])
        future = prepared[prepared["_date"] > as_of.date()]
        if future.empty:
            continue
        entry = float(future.iloc[0]["open_adj"])
        if not np.isfinite(entry) or entry <= 0:
            continue
        for signal_type, signal in signals:
            direction = _expected_direction(signal_type, signal)
            for horizon in horizons:
                if len(future) < horizon:
                    continue
                window = future.iloc[:horizon]
                exit_price = float(window.iloc[-1]["close_adj"])
                forward_return = exit_price / entry - 1.0
                highs = pd.to_numeric(window["high_adj"], errors="coerce")
                lows = pd.to_numeric(window["low_adj"], errors="coerce")
                favorable = (
                    (highs.max() / entry - 1.0)
                    if direction > 0
                    else (1.0 - lows.min() / entry)
                )
                adverse = (
                    (1.0 - lows.min() / entry)
                    if direction > 0
                    else (highs.max() / entry - 1.0)
                )
                extreme = highs.idxmax() if direction > 0 else lows.idxmin()
                bars_to_extreme = int(window.index.get_loc(extreme)) + 1
                rows.append(
                    {
                        "symbol": state["symbol"],
                        "signal_type": signal_type,
                        "signal": signal,
                        "as_of": as_of,
                        "horizon": horizon,
                        "entry_price": entry,
                        "exit_price": exit_price,
                        "forward_return": forward_return,
                        "expected_direction": direction,
                        "hit": bool(forward_return * direction > 0),
                        "max_favorable": float(favorable),
                        "max_adverse": float(adverse),
                        "bars_to_extreme": bars_to_extreme,
                    }
                )
    detail = pd.DataFrame(rows)
    if detail.empty:
        return detail, pd.DataFrame()
    return detail, summarize_state_signals(detail)


def summarize_state_signals(
    detail: pd.DataFrame, by_symbol: bool = False
) -> pd.DataFrame:
    """Aggregate signal detail, either overall or per symbol."""

    if detail is None or detail.empty:
        return pd.DataFrame()
    keys = ["signal_type", "signal", "horizon"]
    if by_symbol:
        keys = ["symbol", *keys]
    summary = (
        detail.groupby(keys, dropna=False)
        .agg(
            signal_count=("hit", "size"),
            hit_rate=("hit", "mean"),
            avg_forward_return=("forward_return", "mean"),
            median_forward_return=("forward_return", "median"),
            avg_max_favorable=("max_favorable", "mean"),
            avg_max_adverse=("max_adverse", "mean"),
            avg_bars_to_extreme=("bars_to_extreme", "mean"),
        )
        .reset_index()
    )
    summary["hit_rate"] = summary["hit_rate"] * 100.0
    return summary


def _expected_direction(signal_type: str, signal: str) -> int:
    if signal_type == "REBOUND":
        return REBOUND_DIRECTIONS[signal]
    return SIGNAL_DIRECTIONS[signal_type]


def _signals_of(state: pd.Series) -> list[tuple[str, str]]:
    """Return every dimension present in one snapshot, not just the first.

    The five dimensions are independent.  A state can carry a top stage and a
    rebound stage at the same time, and each must be evaluated on its own.
    """

    signals: list[tuple[str, str]] = []
    top = state.get("top_stage")
    if top is not None and not (isinstance(top, float) and pd.isna(top)):
        signals.append(("TOP", str(top)))
    bottom = state.get("bottom_stage")
    if bottom is not None and not (isinstance(bottom, float) and pd.isna(bottom)):
        signals.append(("BOTTOM", str(bottom)))
    rebound = state.get("rebound_stage")
    if rebound is not None and not (isinstance(rebound, float) and pd.isna(rebound)):
        signals.append(("REBOUND", str(rebound)))
    direction = state.get("reversal_direction")
    level = state.get("reversal_level")
    if direction == "UP":
        if level == "FAILED":
            signals.append(("REVERSAL_UP_FAILED", "UP/FAILED"))
        else:
            signals.append(("REVERSAL_UP", "UP"))
    elif direction == "DOWN":
        if level == "FAILED":
            signals.append(("REVERSAL_DOWN_FAILED", "DOWN/FAILED"))
        else:
            signals.append(("REVERSAL_DOWN", "DOWN"))
    return signals
