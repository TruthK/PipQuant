"""Relative strength against market and industry benchmarks."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime

import pandas as pd

from .selection import coerce_as_of, filter_as_of
from .timeframes import prepare_daily_bars


def compute_relative_strength(
    daily_bars: pd.DataFrame,
    benchmarks: Mapping[str, pd.DataFrame],
    windows: tuple[int, ...] = (20, 60),
    as_of: datetime | date | str | None = None,
) -> dict[str, float | None]:
    if daily_bars is None or daily_bars.empty or not benchmarks:
        return {}
    cutoff = coerce_as_of(as_of) if as_of is not None else None
    own = filter_as_of(daily_bars, cutoff) if cutoff is not None else daily_bars
    if own.empty:
        return {}
    prepared = prepare_daily_bars(own)
    result: dict[str, float | None] = {}
    for name, benchmark in benchmarks.items():
        benchmark = (
            filter_as_of(benchmark, cutoff)
            if cutoff is not None and benchmark is not None
            else benchmark
        )
        if benchmark is None or benchmark.empty:
            for window in windows:
                result[f"vs_{name}_{window}d"] = None
            continue
        other = prepare_daily_bars(benchmark)
        merged = prepared[["trade_date", "close_adj"]].merge(
            other[["trade_date", "close_adj"]],
            on="trade_date",
            suffixes=("", "_bench"),
            how="inner",
        )
        merged = merged.sort_values("trade_date").reset_index(drop=True)
        for window in windows:
            key = f"vs_{name}_{window}d"
            if len(merged) <= window:
                result[key] = None
                continue
            own_return = (
                float(merged["close_adj"].iloc[-1])
                / float(merged["close_adj"].iloc[-window - 1])
                - 1.0
            )
            bench_return = (
                float(merged["close_adj_bench"].iloc[-1])
                / float(merged["close_adj_bench"].iloc[-window - 1])
                - 1.0
            )
            result[key] = own_return - bench_return
    return result
