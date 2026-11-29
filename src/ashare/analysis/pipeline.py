"""Public analysis entry points.

``analyze_symbol`` builds the multi-timeframe result.  ``analyze_daily_state``
and ``analyze_daily_history`` serve the backtest and evaluation paths without
recomputing weekly or monthly states on every bar.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime

import pandas as pd

from ..shared import DEFAULT_MIN_BARS, AnalysisSettings
from .constants import (
    CONF_HIGH,
    CONF_INSUFFICIENT,
    CONF_MEDIUM,
    DEFAULT_SETTINGS,
    TREND_UNKNOWN,
)
from .features import calculate_features
from .relative import compute_relative_strength
from .selection import coerce_as_of, filter_as_of
from .state import (
    AnalysisResult,
    StateResult,
    classify_features,
    diff_states,
    summarize_timeframes,
)
from .timeframes import aggregate_bars, prepare_daily_bars


def latest_metrics(features: pd.DataFrame) -> dict[str, float | None]:
    if features is None or features.empty:
        return {}
    last = features.iloc[-1]
    result: dict[str, float | None] = {}
    for key in (
        "close_adj",
        "volume",
        "amount",
        "volume_ratio",
        "amount_ratio",
        "atr_pct",
        "ret20",
        "drawdown60",
    ):
        value = last.get(key)
        if value is None or pd.isna(value):
            result[key] = None
        else:
            result[key] = float(value)
    return result


def _empty_state(
    symbol: str,
    timeframe: str,
    as_of: datetime,
    message: str,
    period_complete: bool = True,
) -> StateResult:
    return StateResult(
        symbol=symbol,
        timeframe=timeframe,
        as_of=as_of,
        trend=TREND_UNKNOWN,
        top_stage=None,
        bottom_stage=None,
        rebound_stage=None,
        reversal_direction=None,
        reversal_level=None,
        confidence=CONF_INSUFFICIENT,
        evidence=[message],
        risks=["数据不足，不输出方向性判断"],
        data_points=0,
        period_complete=period_complete,
    )


def _append_adjustment_risk(
    states: list[StateResult], asset_type: str | None, prepared: pd.DataFrame
) -> None:
    if asset_type not in {"etf", "stock"}:
        return
    factors = pd.to_numeric(
        prepared.get("adjustment_factor", pd.Series(dtype=float)),
        errors="coerce",
    ).dropna()
    if not (factors.empty or (factors == 1.0).all()):
        return
    if asset_type == "etf":
        message = "ETF 复权因子不可用，技术分析使用原始价格，该段数据不完整"
    else:
        message = "个股未发现复权因子；可能无公司行为，或复权数据缺失，该段数据不完整"
    for state in states:
        state.risks.append(message)


def analyze_symbol(
    daily_bars: pd.DataFrame,
    minute_bars: pd.DataFrame | None = None,
    as_of: datetime | date | str | None = None,
    settings: AnalysisSettings | None = None,
    symbol: str | None = None,
    asset_type: str | None = None,
    previous_states: Mapping[str, StateResult] | None = None,
    benchmarks: Mapping[str, pd.DataFrame] | None = None,
) -> AnalysisResult:
    settings = settings or DEFAULT_SETTINGS
    cutoff = coerce_as_of(as_of)
    daily = filter_as_of(daily_bars, cutoff)
    minute = filter_as_of(minute_bars, cutoff)
    resolved_symbol = symbol or (
        str(daily["symbol"].iloc[0]) if not daily.empty else "UNKNOWN"
    )

    states: dict[str, StateResult] = {}
    if daily.empty:
        states["1d"] = _empty_state(
            resolved_symbol, "1d", cutoff.to_pydatetime(), "没有日线数据"
        )
    else:
        prepared = prepare_daily_bars(daily)
        daily_features = calculate_features(prepared)
        daily_as_of = pd.Timestamp(prepared["bar_time"].iloc[-1]).to_pydatetime()
        states["1d"] = classify_features(
            daily_features, "1d", daily_as_of, settings, resolved_symbol
        )

        weekly = aggregate_bars(prepared, "1w", drop_incomplete=True)
        if weekly.empty:
            states["1w"] = _empty_state(
                resolved_symbol,
                "1w",
                daily_as_of,
                "没有已完成的周线",
                period_complete=False,
            )
        else:
            weekly_features = calculate_features(weekly)
            weekly_as_of = pd.Timestamp(weekly["bar_time"].iloc[-1]).to_pydatetime()
            states["1w"] = classify_features(
                weekly_features,
                "1w",
                weekly_as_of,
                settings,
                resolved_symbol,
            )

        monthly = aggregate_bars(prepared, "1M", drop_incomplete=True)
        if monthly.empty:
            states["1M"] = _empty_state(
                resolved_symbol,
                "1M",
                daily_as_of,
                "没有已完成的月线",
                period_complete=False,
            )
        else:
            monthly_features = calculate_features(monthly)
            monthly_as_of = pd.Timestamp(monthly["bar_time"].iloc[-1]).to_pydatetime()
            states["1M"] = classify_features(
                monthly_features,
                "1M",
                monthly_as_of,
                settings,
                resolved_symbol,
            )

        _append_adjustment_risk(list(states.values()), asset_type, prepared)
        if asset_type == "index":
            for state in states.values():
                if state.confidence == CONF_HIGH:
                    state.confidence = CONF_MEDIUM
                state.risks.append("市场宽度数据不可用，整体市场判断置信等级下调")

    if not minute.empty:
        minute_features = calculate_features(minute)
        minute_as_of = pd.Timestamp(minute["bar_time"].iloc[-1]).to_pydatetime()
        states["5m"] = classify_features(
            minute_features, "5m", minute_as_of, settings, resolved_symbol
        )

    if previous_states:
        for timeframe, state in states.items():
            previous = previous_states.get(timeframe)
            if previous is not None:
                state.state_change = diff_states(previous, state)

    relative = compute_relative_strength(daily, benchmarks or {}, as_of=cutoff)
    notes = summarize_timeframes(states)
    if asset_type == "stock":
        notes.append("事件风险数据源未接入，报告不包含公告和新闻事件")
    metrics = latest_metrics(daily_features) if not daily.empty else {}

    return AnalysisResult(
        symbol=resolved_symbol,
        as_of=cutoff.to_pydatetime(),
        states=states,
        relative_strength=relative,
        metrics=metrics,
        notes=notes,
    )


def analyze_daily_state(
    daily_bars: pd.DataFrame,
    as_of: datetime | date | str | None = None,
    settings: AnalysisSettings | None = None,
    symbol: str | None = None,
    asset_type: str | None = None,
) -> StateResult:
    """Classify only the daily state.

    This is used by the backtest's per-bar decision loop; computing weekly and
    monthly states on every 5-minute bar would be wasted work.  It uses exactly
    the same daily classifier as :func:`analyze_symbol`.
    """

    settings = settings or DEFAULT_SETTINGS
    cutoff = coerce_as_of(as_of)
    daily = filter_as_of(daily_bars, cutoff)
    resolved_symbol = symbol or (
        str(daily["symbol"].iloc[0]) if not daily.empty else "UNKNOWN"
    )
    if daily.empty:
        return _empty_state(
            resolved_symbol, "1d", cutoff.to_pydatetime(), "没有日线数据"
        )
    prepared = prepare_daily_bars(daily)
    features = calculate_features(prepared)
    state_as_of = pd.Timestamp(prepared["bar_time"].iloc[-1]).to_pydatetime()
    state = classify_features(features, "1d", state_as_of, settings, resolved_symbol)
    _append_adjustment_risk([state], asset_type, prepared)
    return state


def analyze_daily_history(
    daily_bars: pd.DataFrame,
    settings: AnalysisSettings,
    step: int = 5,
    symbol: str | None = None,
    asset_type: str | None = None,
) -> list[StateResult]:
    """Classify the daily state at regular historical cutoffs.

    Features are computed once; each cutoff reuses the same rolling values.
    This produces the state history needed for ex-post evaluation without
    re-reading the database or re-computing indicators for every date.
    """

    if daily_bars is None or daily_bars.empty:
        return []
    step = max(1, int(step))
    prepared = prepare_daily_bars(daily_bars)
    features = calculate_features(prepared)
    resolved_symbol = symbol or str(prepared["symbol"].iloc[0])
    min_bars = int(settings.min_bars.get("1d", DEFAULT_MIN_BARS.get("1d", 120)))
    if len(features) < min_bars:
        return []
    indices = list(range(min_bars - 1, len(features), step))
    if indices[-1] != len(features) - 1:
        indices.append(len(features) - 1)
    results: list[StateResult] = []
    previous: StateResult | None = None
    for index in indices:
        as_of = pd.Timestamp(features["bar_time"].iloc[index]).to_pydatetime()
        state = classify_features(
            features.iloc[: index + 1],
            "1d",
            as_of,
            settings,
            resolved_symbol,
        )
        if previous is not None:
            state.state_change = diff_states(previous, state)
        previous = state
        results.append(state)
    _append_adjustment_risk(results, asset_type, prepared)
    return results


def analyze_weekly_state(
    daily_bars: pd.DataFrame,
    as_of: datetime | date | str | None = None,
    settings: AnalysisSettings | None = None,
    symbol: str | None = None,
) -> StateResult:
    """Classify the completed weekly state for backtest decision context."""

    settings = settings or DEFAULT_SETTINGS
    cutoff = coerce_as_of(as_of)
    daily = filter_as_of(daily_bars, cutoff)
    resolved_symbol = symbol or (
        str(daily["symbol"].iloc[0]) if not daily.empty else "UNKNOWN"
    )
    if daily.empty:
        return _empty_state(
            resolved_symbol,
            "1w",
            cutoff.to_pydatetime(),
            "没有周线数据",
            period_complete=False,
        )
    prepared = prepare_daily_bars(daily)
    weekly = aggregate_bars(prepared, "1w", drop_incomplete=True)
    if weekly.empty:
        return _empty_state(
            resolved_symbol,
            "1w",
            cutoff.to_pydatetime(),
            "没有已完成的周线",
            period_complete=False,
        )
    features = calculate_features(weekly)
    return classify_features(
        features,
        "1w",
        pd.Timestamp(weekly["bar_time"].iloc[-1]).to_pydatetime(),
        settings,
        resolved_symbol,
    )


def analyze_universe(
    daily_by_symbol: Mapping[str, pd.DataFrame],
    minute_by_symbol: Mapping[str, pd.DataFrame] | None = None,
    as_of: datetime | date | str | None = None,
    settings: AnalysisSettings | None = None,
    asset_types: Mapping[str, str] | None = None,
    previous_states: Mapping[str, Mapping[str, StateResult]] | None = None,
    benchmarks: Mapping[str, pd.DataFrame] | None = None,
    benchmarks_by_symbol: Mapping[str, Mapping[str, pd.DataFrame]] | None = None,
) -> list[AnalysisResult]:
    minute_by_symbol = minute_by_symbol or {}
    asset_types = asset_types or {}
    previous_states = previous_states or {}
    benchmarks_by_symbol = benchmarks_by_symbol or {}
    results: list[AnalysisResult] = []
    for symbol, daily in daily_by_symbol.items():
        symbol_benchmarks = dict(benchmarks or {})
        symbol_benchmarks.update(benchmarks_by_symbol.get(symbol, {}))
        results.append(
            analyze_symbol(
                daily,
                minute_by_symbol.get(symbol),
                as_of=as_of,
                settings=settings,
                symbol=symbol,
                asset_type=asset_types.get(symbol),
                previous_states=previous_states.get(symbol),
                benchmarks=symbol_benchmarks,
            )
        )
    return results
