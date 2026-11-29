"""T-trade decision logic.

This module answers only one question: given the market state, the
instrument's state, intraday features and the current position, is there a
positive T, a negative T, or no trade?  It does not access DuckDB, does not
submit orders and does not mutate any account.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

import pandas as pd

from .analysis import (
    BOTTOM_ACTIONABLE_STAGES,
    CONF_INSUFFICIENT,
    REBOUND_ACTIONABLE_STAGES,
    REBOUND_NEGATIVE_TRADE_STAGES,
    REVERSAL_ACTIONABLE,
    REVERSAL_CONFIRMED,
    TOP_ACTIONABLE_STAGES,
    TOP_RISK_STAGES,
    TREND_DOWN,
    TREND_UNKNOWN,
    TREND_UP,
    IntradayFeatures,
    StateResult,
)
from .shared import (
    DEFAULT_DECISION_SETTINGS,
    DecisionSettings,
    Instrument,
    as_naive_timestamp,
)


@dataclass(frozen=True, slots=True)
class PositionSnapshot:
    base_position: float
    tactical_position: float
    sellable: float
    cash: float
    last_price: float


@dataclass(frozen=True, slots=True)
class DecisionContext:
    weekly_trend: str | None = None
    relative_strength_20d: float | None = None
    volume_ratio_same_time: float | None = None


@dataclass
class TradeDecision:
    symbol: str
    decision_time: datetime
    action: str  # BUY / SELL / NO_TRADE
    t_mode: str  # POSITIVE_T / NEGATIVE_T / NONE
    quantity: int
    reason: list[str] = field(default_factory=list)
    risk_checks: list[str] = field(default_factory=list)
    data_cutoff: datetime | None = None
    state_as_of: datetime | None = None


def position_budget(state: StateResult | None, max_position_pct: float = 0.9) -> float:
    """Map a state to a maximum long position ratio for research backtests.

    This is a risk envelope, not an account instruction.  The caller still
    decides how much cash to deploy.
    """

    if state is None:
        return 0.5
    if state.top_stage in TOP_RISK_STAGES or state.trend == TREND_DOWN:
        ratio = 0.2
    elif state.bottom_stage == "B3":
        ratio = 0.4
    elif state.bottom_stage in BOTTOM_ACTIONABLE_STAGES or (
        state.reversal_direction == "UP" and state.reversal_level in REVERSAL_CONFIRMED
    ):
        ratio = 0.7
    elif state.trend == TREND_UP:
        ratio = 0.9
    else:
        ratio = 0.5
    return min(float(max_position_pct), ratio)


def affordable_quantity(cash: float, price: float, lot_size: int) -> int:
    """Return the largest whole-lot quantity that ``cash`` can buy."""

    if price <= 0 or lot_size <= 0:
        return 0
    return int(max(float(cash), 0.0) // (price * lot_size)) * lot_size


def _text(value) -> str:
    return "无" if value is None else str(value)


def _no_trade(
    symbol: str,
    decision_time: datetime,
    reason: str,
    checks: list[str],
    cutoff: datetime | None = None,
    state_as_of: datetime | None = None,
) -> TradeDecision:
    return TradeDecision(
        symbol=symbol,
        decision_time=decision_time,
        action="NO_TRADE",
        t_mode="NONE",
        quantity=0,
        reason=[reason],
        risk_checks=checks,
        data_cutoff=cutoff,
        state_as_of=state_as_of,
    )


def evaluate_t_decision(
    market_state: StateResult | None,
    instrument_state: StateResult | None,
    intraday_features: IntradayFeatures,
    position: PositionSnapshot,
    instrument: Instrument,
    decision_time: datetime,
    settings: DecisionSettings | None = None,
    context: DecisionContext | None = None,
) -> TradeDecision:
    """Return a T-trade intent.

    ``context`` carries optional cross-timeframe and cross-instrument evidence
    (weekly trend, relative strength, same-time volume ratio).  It filters
    trades but never creates a signal on its own.
    """

    settings = settings or DEFAULT_DECISION_SETTINGS
    stamp = as_naive_timestamp(decision_time)
    dt = stamp.to_pydatetime()
    label = stamp.strftime("%H:%M")
    symbol = instrument.symbol
    state_as_of = instrument_state.as_of if instrument_state else None

    checks = [
        f"决策时点 {label}",
        f"结算规则 {instrument.settlement_mode}",
        f"最小交易单位 {instrument.lot_size}",
    ]

    cutoff = (
        pd.Timestamp(intraday_features.last_bar_time).to_pydatetime()
        if intraday_features.last_bar_time is not None
        else None
    )
    if cutoff is not None:
        checks.append(f"数据截止 {cutoff:%Y-%m-%d %H:%M}")
    if cutoff is not None and pd.Timestamp(cutoff) > stamp:
        return _no_trade(
            symbol,
            dt,
            "检测到决策时点之后的数据，拒绝使用未来信息",
            checks,
            cutoff,
            state_as_of,
        )

    if label not in settings.decision_times:
        return _no_trade(
            symbol,
            dt,
            f"当前 {label} 不在允许的决策时点 {', '.join(settings.decision_times)}",
            checks,
            cutoff,
            state_as_of,
        )
    if cutoff is None or pd.Timestamp(cutoff).strftime("%H:%M") != label:
        return _no_trade(
            symbol,
            dt,
            "最后一个 5 分钟 bar 不是当前决策时点，数据时点不一致",
            checks,
            cutoff,
            state_as_of,
        )
    if not intraday_features.data_complete:
        return _no_trade(
            symbol,
            dt,
            "5 分钟数据不完整，无法形成可靠决策",
            checks,
            cutoff,
            state_as_of,
        )
    if instrument.settlement_mode == "UNKNOWN":
        return _no_trade(
            symbol,
            dt,
            "证券结算规则未知，未确认前不做 T",
            checks,
            cutoff,
            state_as_of,
        )
    if instrument.asset_type == "etf" and not instrument.settlement_confirmed:
        return _no_trade(
            symbol,
            dt,
            "ETF 结算规则未经用户确认，未确认前不做 T",
            checks,
            cutoff,
            state_as_of,
        )
    if market_state is None:
        return _no_trade(
            symbol,
            dt,
            "市场环境数据不可用，不默认风险过滤通过",
            checks,
            cutoff,
            state_as_of,
        )
    if market_state.confidence == CONF_INSUFFICIENT:
        return _no_trade(
            symbol,
            dt,
            "市场环境状态数据不足，不默认风险过滤通过",
            checks,
            cutoff,
            state_as_of,
        )

    trend = instrument_state.trend if instrument_state else TREND_UNKNOWN
    top = instrument_state.top_stage if instrument_state else None
    bottom = instrument_state.bottom_stage if instrument_state else None
    rebound = instrument_state.rebound_stage if instrument_state else None
    reversal_direction = (
        instrument_state.reversal_direction if instrument_state else None
    )
    reversal_level = instrument_state.reversal_level if instrument_state else None
    market_trend = market_state.trend
    market_top = market_state.top_stage

    positive_context = (
        (trend == TREND_UP and top not in TOP_RISK_STAGES)
        or bottom in BOTTOM_ACTIONABLE_STAGES
        or rebound in REBOUND_ACTIONABLE_STAGES
        or (reversal_direction == "UP" and reversal_level in REVERSAL_ACTIONABLE)
    )
    negative_context = (
        top in TOP_ACTIONABLE_STAGES
        or rebound in REBOUND_NEGATIVE_TRADE_STAGES
        or (reversal_direction == "DOWN" and reversal_level in REVERSAL_ACTIONABLE)
    )
    market_risk = (
        market_top in settings.market_risk_top_stages or market_trend == TREND_DOWN
    )

    price_vs_vwap = intraday_features.price_vs_vwap
    momentum_5 = intraday_features.momentum_5
    day_return = intraday_features.day_return
    # A five-bar momentum is only meaningful after five bars exist.  At 09:45
    # the decision uses the VWAP gap and the day return instead of inventing a
    # momentum value.
    momentum_complete = intraday_features.momentum_bars >= 5
    positive_intraday = (
        price_vs_vwap is not None
        and price_vs_vwap <= -0.002
        and (not momentum_complete or (momentum_5 is not None and momentum_5 >= -0.004))
        and (day_return is None or day_return >= -0.03)
    )
    negative_intraday = (
        price_vs_vwap is not None
        and price_vs_vwap >= 0.002
        and (not momentum_complete or (momentum_5 is not None and momentum_5 <= 0.004))
        and (day_return is None or day_return <= 0.03)
    )

    checks.append(f"市场 {market_trend}/{_text(market_top)}；标的 {trend}/{_text(top)}")
    checks.append(
        "价格相对 VWAP "
        + (f"{price_vs_vwap:.2%}" if price_vs_vwap is not None else "不可用")
    )

    context = context or DecisionContext()
    weekly_trend = context.weekly_trend
    relative_strength = context.relative_strength_20d
    volume_ratio_same_time = context.volume_ratio_same_time
    if weekly_trend:
        checks.append(f"周线趋势 {weekly_trend}")
    if relative_strength is not None:
        checks.append(f"相对基准 20 日 {relative_strength:+.2%}")
    if volume_ratio_same_time is not None:
        checks.append(f"同时段量比 {volume_ratio_same_time:.2f}")

    if volume_ratio_same_time is not None and volume_ratio_same_time < 0.6:
        return _no_trade(
            symbol,
            dt,
            "同时段量能明显不足，做 T 缺少参与度",
            checks,
            cutoff,
            state_as_of,
        )
    if weekly_trend == TREND_DOWN and positive_context:
        checks.append("周线下跌与正向 T 相反，要求更强的日内折价")
        if price_vs_vwap is None or price_vs_vwap > -0.004:
            return _no_trade(
                symbol,
                dt,
                "周线下跌，但价格折价不足以补偿逆势做多",
                checks,
                cutoff,
                state_as_of,
            )
    if weekly_trend == TREND_UP and negative_context:
        checks.append("周线上涨与反 T 相反，要求更强的日内溢价")
        if price_vs_vwap is None or price_vs_vwap < 0.004:
            return _no_trade(
                symbol,
                dt,
                "周线上涨，但价格溢价不足以补偿逆势卖出",
                checks,
                cutoff,
                state_as_of,
            )
    if (
        relative_strength is not None
        and relative_strength <= -0.05
        and positive_context
    ):
        return _no_trade(
            symbol,
            dt,
            "标的显著弱于基准，正向 T 风险偏高",
            checks,
            cutoff,
            state_as_of,
        )
    if relative_strength is not None and relative_strength >= 0.05 and negative_context:
        return _no_trade(
            symbol,
            dt,
            "标的显著强于基准，反 T 风险偏高",
            checks,
            cutoff,
            state_as_of,
        )

    positive_ok = positive_context and positive_intraday and not market_risk
    negative_ok = negative_context and negative_intraday
    if positive_ok and negative_ok:
        # Morning favours buying a dip; afternoon favours selling strength.
        if label == "09:45":
            negative_ok = False
        else:
            positive_ok = False

    if not positive_ok and not negative_ok:
        if not positive_context and not negative_context:
            reason = "标的状态不支持正 T 或反 T"
        elif market_risk and positive_context and positive_intraday:
            reason = "市场处于下跌或顶部风险阶段，正向 T 受限制"
        elif positive_context and not positive_intraday:
            reason = "价格相对 VWAP 或短期动量没有给出正 T 优势"
        elif negative_context and not negative_intraday:
            reason = "价格相对 VWAP 或短期动量没有给出反 T 优势"
        else:
            reason = "当前没有明确的做 T 优势"
        return _no_trade(symbol, dt, reason, checks, cutoff, state_as_of)

    base_position = position.base_position
    sellable = position.sellable
    cash = position.cash
    price = intraday_features.last_price or position.last_price or 0.0
    lot = instrument.lot_size
    min_quantity = settings.min_t_trade_lots * lot
    max_quantity = settings.max_t_trade_lots * lot
    ratio_quantity = (
        int(max(base_position, 0) * settings.max_t_trade_ratio // lot) * lot
    )
    sellable_quantity = int(max(sellable, 0) // lot) * lot
    quantity = min(max_quantity, max(ratio_quantity, 0), sellable_quantity)
    checks.append(f"底仓 {base_position:.0f}，可卖 {sellable:.0f}，现金 {cash:.2f}")
    checks.append(f"可用价格 {price:.3f}")

    if positive_ok:
        if price <= 0:
            return _no_trade(
                symbol, dt, "缺少有效价格，拒绝交易", checks, cutoff, state_as_of
            )
        cash_quantity = affordable_quantity(cash, price, lot)
        quantity = min(quantity, cash_quantity)
        if cash_quantity < min_quantity:
            return _no_trade(
                symbol,
                dt,
                "现金不足，无法执行正 T 买入",
                checks,
                cutoff,
                state_as_of,
            )
        if quantity < min_quantity:
            if sellable_quantity < min_quantity:
                return _no_trade(
                    symbol,
                    dt,
                    "可卖底仓不足，无法完成正 T 的后续卖出",
                    checks,
                    cutoff,
                    state_as_of,
                )
            return _no_trade(
                symbol,
                dt,
                "底仓规模不足，无法形成合理 T 仓位",
                checks,
                cutoff,
                state_as_of,
            )
        reasons = [
            "标的状态支持正向 T",
            f"价格低于 VWAP {price_vs_vwap:.2%}，短期动量止跌",
            f"计划买入 {quantity} 股，后续用可卖底仓卖出",
        ]
        return TradeDecision(
            symbol=symbol,
            decision_time=dt,
            action="BUY",
            t_mode="POSITIVE_T",
            quantity=quantity,
            reason=reasons,
            risk_checks=checks,
            data_cutoff=cutoff,
            state_as_of=state_as_of,
        )

    if quantity < min_quantity:
        if sellable_quantity < min_quantity:
            return _no_trade(
                symbol,
                dt,
                "可卖数量不足，无法执行反 T",
                checks,
                cutoff,
                state_as_of,
            )
        return _no_trade(
            symbol,
            dt,
            "底仓规模不足，无法形成合理 T 仓位",
            checks,
            cutoff,
            state_as_of,
        )
    reasons = [
        "标的存在顶部或反弹衰竭环境",
        f"价格高于 VWAP {price_vs_vwap:.2%}，短期动量走弱",
        f"计划卖出 {quantity} 股，后续买回",
    ]
    return TradeDecision(
        symbol=symbol,
        decision_time=dt,
        action="SELL",
        t_mode="NEGATIVE_T",
        quantity=quantity,
        reason=reasons,
        risk_checks=checks,
        data_cutoff=cutoff,
        state_as_of=state_as_of,
    )
