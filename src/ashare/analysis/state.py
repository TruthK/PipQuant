"""State results, orchestration of the five dimensions, and multi-timeframe notes."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime

import pandas as pd

from ..shared import DEFAULT_MIN_BARS, AnalysisSettings
from .classifiers import (
    classify_bottom,
    classify_rebound,
    classify_reversal,
    classify_top,
    classify_trend,
    prior_context,
)
from .constants import (
    BOTTOM_EARLY_STAGES,
    BOTTOM_REVERSAL_CONFLICT_STAGES,
    BOTTOM_STAGES,
    CONF_HIGH,
    CONF_INSUFFICIENT,
    CONF_LOW,
    CONF_MEDIUM,
    REBOUND_ACTIONABLE_STAGES,
    REVERSAL_ACTIONABLE,
    REVERSAL_CONFIRMED,
    TIMEFRAME_LABELS,
    TOP_WARNING_STAGES,
    TREND_DOWN,
    TREND_UNKNOWN,
    TREND_UP,
)


@dataclass
class StateResult:
    symbol: str
    timeframe: str
    as_of: datetime
    trend: str
    top_stage: str | None
    bottom_stage: str | None
    rebound_stage: str | None
    reversal_direction: str | None
    reversal_level: str | None
    confidence: str
    evidence: list[str] = field(default_factory=list)
    risks: list[str] = field(default_factory=list)
    data_points: int = 0
    period_complete: bool = True
    state_change: dict[str, object] = field(default_factory=dict)

    @property
    def timeframe_label(self) -> str:
        return TIMEFRAME_LABELS.get(self.timeframe, self.timeframe)

    @property
    def primary_state(self) -> str:
        """The trend is the primary state; stages and reversals are auxiliary."""

        return self.trend

    @property
    def auxiliary_states(self) -> list[str]:
        items: list[str] = []
        if self.top_stage:
            items.append(f"顶部{self.top_stage}")
        if self.bottom_stage:
            items.append(f"底部{self.bottom_stage}")
        if self.rebound_stage:
            items.append(f"反弹{self.rebound_stage}")
        if self.reversal_direction:
            level = f"/{self.reversal_level}" if self.reversal_level else ""
            items.append(f"反转{self.reversal_direction}{level}")
        return items


@dataclass
class AnalysisResult:
    symbol: str
    as_of: datetime
    states: dict[str, StateResult]
    relative_strength: dict[str, float | None] = field(default_factory=dict)
    metrics: dict[str, float | None] = field(default_factory=dict)
    market_width: str = "UNAVAILABLE"
    overnight_environment: str = "UNAVAILABLE"
    notes: list[str] = field(default_factory=list)


def classify_features(
    features: pd.DataFrame,
    timeframe: str,
    as_of: datetime,
    settings: AnalysisSettings,
    symbol: str,
    period_complete: bool = True,
) -> StateResult:
    min_bars = int(
        settings.min_bars.get(timeframe, DEFAULT_MIN_BARS.get(timeframe, 60))
    )
    data_points = len(features) if features is not None else 0
    if features is None or len(features) < min_bars or features["sma20"].isna().all():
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
            evidence=[f"数据点 {data_points} 少于 {timeframe} 所需 {min_bars}"],
            risks=["数据不足，不输出方向性判断"],
            data_points=data_points,
            period_complete=period_complete,
        )

    trend, trend_evidence, trend_risks = classify_trend(features)
    (
        prior_up,
        prior_down,
        bottom_context,
        bars_since_high,
        bars_since_low,
    ) = prior_context(features, trend, settings)
    top, top_evidence, top_risks = classify_top(
        features, trend, prior_up, settings, bars_since_high
    )
    bottom, bottom_evidence, bottom_risks = classify_bottom(
        features, trend, prior_down, bottom_context, settings, bars_since_low
    )
    rebound, rebound_evidence, rebound_risks = classify_rebound(
        features, trend, prior_down, prior_up, settings
    )
    reversal_direction, reversal_level, reversal_evidence, reversal_risks = (
        classify_reversal(
            features,
            trend,
            prior_up,
            prior_down,
            bars_since_high,
            bars_since_low,
        )
    )

    evidence = (
        trend_evidence
        + top_evidence
        + bottom_evidence
        + rebound_evidence
        + reversal_evidence
    )
    risks = trend_risks + top_risks + bottom_risks + rebound_risks + reversal_risks

    conflict = False
    if top in TOP_WARNING_STAGES and bottom in BOTTOM_STAGES:
        conflict = True
    if top == "T3" and bottom in BOTTOM_REVERSAL_CONFLICT_STAGES:
        conflict = True
    if trend == TREND_UP and bottom in BOTTOM_EARLY_STAGES:
        conflict = True
    if trend == TREND_DOWN and top in TOP_WARNING_STAGES:
        conflict = True
    if conflict:
        risks.append("多个维度信号明显冲突，置信等级下调")
        confidence = CONF_LOW
    elif len(evidence) >= 4:
        confidence = CONF_HIGH
    elif len(evidence) >= 2:
        confidence = CONF_MEDIUM
    else:
        confidence = CONF_LOW
    if pd.isna(features.iloc[-1].get("sma60")) and confidence == CONF_HIGH:
        confidence = CONF_MEDIUM
        risks.append("MA60 数据不足，置信等级上限为 MEDIUM")

    state = StateResult(
        symbol=symbol,
        timeframe=timeframe,
        as_of=as_of,
        trend=trend,
        top_stage=top,
        bottom_stage=bottom,
        rebound_stage=rebound,
        reversal_direction=reversal_direction,
        reversal_level=reversal_level,
        confidence=confidence,
        evidence=evidence,
        risks=risks,
        data_points=data_points,
        period_complete=period_complete,
    )
    return state


def summarize_timeframes(states: Mapping[str, StateResult]) -> list[str]:
    notes: list[str] = []
    monthly = states.get("1M")
    weekly = states.get("1w")
    daily = states.get("1d")
    minute = states.get("5m")

    if (
        monthly
        and weekly
        and monthly.trend != TREND_UNKNOWN
        and weekly.trend != TREND_UNKNOWN
    ):
        if monthly.trend != weekly.trend:
            notes.append(f"月线{monthly.trend}与周线{weekly.trend}冲突")
        elif daily and daily.trend == weekly.trend:
            notes.append(f"月线/周线/日线趋势一致：{weekly.trend}")
    if monthly and weekly and monthly.trend == TREND_UP and weekly.top_stage:
        notes.append(f"月线上涨，周线出现顶部阶段 {weekly.top_stage}")
    if weekly and daily:
        if (
            weekly.trend == TREND_DOWN
            and daily.rebound_stage in REBOUND_ACTIONABLE_STAGES
        ):
            notes.append(f"日线反弹（{daily.rebound_stage}）处于周线下跌趋势中")
        if weekly.trend == TREND_UP and daily.top_stage:
            notes.append(f"周线上涨，日线出现顶部阶段 {daily.top_stage}")
        if daily.reversal_level and weekly.trend != TREND_UNKNOWN:
            expected = TREND_UP if daily.reversal_direction == "UP" else TREND_DOWN
            if weekly.trend != expected:
                notes.append("日线反转信号尚未得到周线趋势确认")
        if (
            weekly.reversal_level in REVERSAL_ACTIONABLE
            and daily.reversal_level in REVERSAL_CONFIRMED
            and daily.reversal_direction == weekly.reversal_direction
        ):
            notes.append(
                f"周线反转{weekly.reversal_level}，日线反转{daily.reversal_level}"
            )
    if daily and minute:
        if daily.bottom_stage in BOTTOM_STAGES and minute.trend == TREND_DOWN:
            notes.append(f"日线处于 {daily.bottom_stage}，5分钟仍下跌")
        if daily.top_stage and minute.trend == TREND_UP:
            notes.append(f"日线出现 {daily.top_stage}，5分钟仍上涨")
        if daily.trend == TREND_UP and minute.trend == TREND_DOWN:
            notes.append("日线上涨与5分钟下跌并存，短线回调压力")
    return notes


def diff_states(previous: StateResult, current: StateResult) -> dict[str, object]:
    fields = [
        "trend",
        "top_stage",
        "bottom_stage",
        "rebound_stage",
        "reversal_direction",
        "reversal_level",
        "confidence",
    ]
    change: dict[str, object] = {}
    for field_name in fields:
        old = getattr(previous, field_name)
        new = getattr(current, field_name)
        if old != new:
            change[field_name] = {"from": old, "to": new}
    return change
