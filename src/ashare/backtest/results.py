"""Adapter from AKQuant's result object to project-owned frames.

AKQuant's ``run_backtest`` result exposes ``orders_df``, ``trades_df``,
``executions_df``, ``equity_curve`` and ``metrics_df``.  This module is the
only place that knows those names and shapes.  Everything downstream works
with the frames and metrics dictionary returned here.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class BacktestOutput:
    orders: pd.DataFrame
    trades: pd.DataFrame
    executions: pd.DataFrame
    equity_curve: pd.DataFrame
    metrics: dict[str, Any]


def adapt_result(result) -> BacktestOutput:
    return BacktestOutput(
        orders=frame_or_empty(result.orders_df),
        trades=frame_or_empty(result.trades_df),
        executions=frame_or_empty(result.executions_df),
        equity_curve=equity_frame(result.equity_curve),
        metrics=metrics_from_result(result),
    )


def frame_or_empty(frame: pd.DataFrame | None) -> pd.DataFrame:
    return frame if isinstance(frame, pd.DataFrame) else pd.DataFrame()


def metrics_from_result(result) -> dict[str, Any]:
    metrics: dict[str, Any] = {}
    frame = result.metrics_df
    if isinstance(frame, pd.DataFrame) and "value" in frame.columns:
        for key, value in frame["value"].items():
            metrics[str(key)] = jsonable(value)
    return metrics


def jsonable(value: Any) -> Any:
    if isinstance(value, (pd.Timestamp, datetime, date)):
        return str(value)
    if isinstance(value, pd.Timedelta):
        return str(value)
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        value = float(value)
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return None
        return value
    if value is None or isinstance(value, (str, int, bool)):
        return value
    return str(value)


def equity_frame(series) -> pd.DataFrame:
    if series is None:
        return pd.DataFrame()
    if isinstance(series, pd.Series):
        frame = series.rename("equity").reset_index()
        frame.columns = ["timestamp", "equity"]
        return frame
    if isinstance(series, pd.DataFrame):
        return series.reset_index()
    return pd.DataFrame()
