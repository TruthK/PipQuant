"""Backtest result shaping: payoff ratio and state-grouped performance."""

from __future__ import annotations

import pandas as pd


def payoff_ratio(trades: pd.DataFrame) -> float | None:
    if trades.empty or "net_pnl" not in trades.columns:
        return None
    pnl = pd.to_numeric(trades["net_pnl"], errors="coerce").dropna()
    wins = pnl[pnl > 0]
    losses = pnl[pnl < 0]
    if wins.empty or losses.empty:
        return None
    return float(wins.mean() / abs(losses.mean()))


def group_trades_by_state(
    trades: pd.DataFrame, decisions: pd.DataFrame
) -> pd.DataFrame:
    """Group closed trades by the market and instrument state at entry.

    The join is a backward as-of join, so a trade only sees the latest decision
    available at its entry time.  No future decision can leak into a group.
    """

    if trades.empty or decisions.empty:
        return pd.DataFrame()
    if "entry_time" not in trades.columns or "time" not in decisions.columns:
        return pd.DataFrame()

    def naive(series: pd.Series) -> pd.Series:
        values = pd.to_datetime(series)
        if values.dt.tz is not None:
            values = values.dt.tz_localize(None)
        return values

    left = trades.copy()
    left["_entry"] = naive(left["entry_time"])
    left = left.dropna(subset=["_entry"]).sort_values("_entry")
    right = decisions.copy()
    right["_time"] = naive(right["time"])
    right = right.sort_values("_time")
    if left.empty or right.empty:
        return pd.DataFrame()

    merged = pd.merge_asof(
        left,
        right,
        left_on="_entry",
        right_on="_time",
        direction="backward",
    )
    frame = pd.DataFrame(
        {
            "market_trend": merged.get("market_trend"),
            "instrument_trend": merged.get("instrument_trend"),
            "top_stage": merged.get("instrument_top"),
            "bottom_stage": merged.get("instrument_bottom"),
            "rebound_stage": merged.get("instrument_rebound"),
            "net_pnl": pd.to_numeric(merged.get("net_pnl"), errors="coerce"),
        }
    ).dropna(subset=["net_pnl"])
    if frame.empty:
        return pd.DataFrame()
    frame["win"] = (frame["net_pnl"] > 0).astype(int)
    grouped = (
        frame.groupby(
            [
                "market_trend",
                "instrument_trend",
                "top_stage",
                "bottom_stage",
                "rebound_stage",
            ],
            dropna=False,
        )
        .agg(
            trade_count=("net_pnl", "size"),
            win_rate=("win", "mean"),
            net_pnl=("net_pnl", "sum"),
            avg_pnl=("net_pnl", "mean"),
        )
        .reset_index()
    )
    grouped["win_rate"] = grouped["win_rate"] * 100.0
    return grouped
