"""Concrete trade policies.

``TTradePolicy`` runs the 09:45/14:45 T workflow.  ``StateBaselinePolicy``
turns the daily state into a long/flat baseline.  Both share the same contract
and the same explicit dependencies.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date, datetime

import pandas as pd

from ..analysis import (
    BOTTOM_LATE_STAGES,
    REVERSAL_CONFIRMED,
    TOP_RISK_STAGES,
    TREND_DOWN,
    TREND_UP,
    analyze_daily_state,
    analyze_weekly_state,
    compute_intraday_features,
    compute_relative_strength,
)
from ..decision import (
    DecisionContext,
    PositionSnapshot,
    affordable_quantity,
    evaluate_t_decision,
    position_budget,
)
from .broker import BarEvent, BrokerPort, OrderEvent, OrderStatus, TradeEvent
from .policy import TradePolicy
from .types import BacktestDeps

PolicyFactory = Callable[[BacktestDeps], TradePolicy]


@dataclass(slots=True)
class _PendingT:
    mode: str
    order_id: str
    state_as_of: datetime | None
    filled_qty: float = 0.0


class TTradePolicy(TradePolicy):
    """09:45 open, 14:45 close, 14:45 intent recorded but not executed."""

    def __init__(self, deps: BacktestDeps):
        super().__init__(deps)
        self._pending: _PendingT | None = None
        self._last_day: date | None = None
        self._day_start_position = 0.0
        self._seed_order_id: str | None = None
        self._seed_day: date | None = None
        self._seed_target = 0.0
        self._seed_filled = 0.0
        self._seeded = False

    def on_bar(self, bar: BarEvent, broker: BrokerPort) -> None:
        day = broker.trading_day
        if self._last_day is None or day != self._last_day:
            if self._pending is not None:
                self.warnings.append(f"{self._last_day} 有未平 T 仓，按净持仓过夜处理")
                self._pending = None
            self._last_day = day
            self._day_start_position = broker.position_of(self.deps.symbol)
            if (
                not self._seeded
                and self._seed_order_id is None
                and self.deps.initial_base_lots > 0
            ):
                self._seed_base(bar, broker)
            if self._seed_day is None:
                self._seed_day = day

        times = self.deps.decision_settings.decision_times
        label = broker.now.strftime("%H:%M")
        if label not in times:
            return
        if self._seed_day is not None and day == self._seed_day:
            return
        if self._pending is not None:
            self._close_pending(self._pending, broker)
            if label == times[-1]:
                self._evaluate_and_open(bar, broker, execute=False)
            return
        self._evaluate_and_open(bar, broker, execute=label == times[0])

    def on_trade(self, trade: TradeEvent, broker: BrokerPort) -> None:
        order_id = trade.order_id
        qty = trade.quantity
        if self._pending is not None and self._pending.order_id == order_id:
            self._pending.filled_qty += qty
        if order_id and order_id == self._seed_order_id:
            self._seed_filled += qty
            if self._seed_filled >= self._seed_target - 1e-9:
                self._seeded = True

    def on_order(self, order: OrderEvent, broker: BrokerPort) -> None:
        order_id = order.order_id
        status = order.status
        if status in {OrderStatus.REJECTED, OrderStatus.CANCELLED}:
            if self._pending is not None and self._pending.order_id == order_id:
                self._pending = None
            if order_id and order_id == self._seed_order_id:
                self.warnings.append("底仓买入委托被拒绝，本次回测不做 T")
        if status is OrderStatus.FILLED and order_id == self._seed_order_id:
            self._seeded = True

    def _seed_base(self, bar: BarEvent, broker: BrokerPort) -> None:
        lot = self.deps.instrument.lot_size
        price = float(bar.close)
        target = self.deps.initial_base_lots * lot
        affordable = affordable_quantity(
            broker.cash * self.deps.max_position_pct, price, lot
        )
        quantity = min(target, affordable)
        if quantity < lot:
            self.warnings.append("现金不足，无法建立底仓；本次回测不做 T")
            return
        self._seed_order_id = broker.place_order("BUY", quantity, "BASE_SEED")
        self._seed_target = float(quantity)
        self._seed_filled = 0.0
        self._seed_day = broker.trading_day

    def _close_pending(self, pending: _PendingT, broker: BrokerPort) -> None:
        lot = self.deps.instrument.lot_size
        quantity = int(pending.filled_qty)
        if quantity < lot:
            self.warnings.append("T 开仓未成交，未执行平仓")
            self._pending = None
            return
        order_id = ""
        if pending.mode == "POSITIVE_T":
            available = int(broker.available_of(self.deps.symbol))
            quantity = min(quantity, available)
            if quantity >= lot:
                order_id = broker.place_order("SELL", quantity, "POSITIVE_T_CLOSE")
            else:
                self.warnings.append("可卖底仓不足，正 T 未平仓，按净持仓处理")
        else:
            order_id = broker.place_order("BUY", quantity, "NEGATIVE_T_CLOSE")
        self.decisions.append(
            {
                "time": str(broker.now),
                "action": "CLOSE",
                "t_mode": pending.mode,
                "quantity": quantity,
                "reason": "14:45 平掉当日 T 仓",
                "risk_checks": "14:45 平仓",
                "state_as_of": str(pending.state_as_of or broker.now),
                "executed": bool(order_id),
                "order_id": order_id,
                "data_cutoff": str(broker.now),
            }
        )
        self._pending = None

    def _evaluate_and_open(
        self, bar: BarEvent, broker: BrokerPort, execute: bool = True
    ) -> None:
        symbol = self.deps.symbol
        as_of = broker.now
        instrument_state = analyze_daily_state(
            self.deps.daily_bars,
            as_of=as_of,
            settings=self.deps.analysis_settings,
            symbol=symbol,
            asset_type=self.deps.instrument.asset_type,
        )
        market_state = None
        if not self.deps.market_daily_bars.empty:
            market_state = analyze_daily_state(
                self.deps.market_daily_bars,
                as_of=as_of,
                settings=self.deps.analysis_settings,
                symbol=self.deps.market_symbol,
            )
        previous_close = _previous_daily_close(self.deps.daily_bars, broker.trading_day)
        features = compute_intraday_features(
            self.deps.minute_bars,
            as_of=as_of,
            previous_close=previous_close,
        )
        position = PositionSnapshot(
            base_position=self._day_start_position,
            tactical_position=broker.position_of(symbol) - self._day_start_position,
            sellable=broker.available_of(symbol),
            cash=broker.cash,
            last_price=float(bar.close),
        )
        context = replace(
            self._decision_context(as_of),
            volume_ratio_same_time=features.volume_ratio_same_time,
        )
        decision = evaluate_t_decision(
            market_state,
            instrument_state,
            features,
            position,
            self.deps.instrument,
            as_of.to_pydatetime(),
            self.deps.decision_settings,
            context=context,
        )
        reasons = list(decision.reason)
        if not execute:
            reasons.append("14:45 无当日平仓窗口，仅记录交易意图，不执行")
        row = {
            "time": str(broker.now),
            "action": decision.action,
            "t_mode": decision.t_mode,
            "quantity": decision.quantity,
            "reason": " | ".join(reasons),
            "market_trend": market_state.trend if market_state else None,
            "instrument_trend": instrument_state.trend,
            "instrument_top": instrument_state.top_stage,
            "instrument_bottom": instrument_state.bottom_stage,
            "instrument_rebound": instrument_state.rebound_stage,
            "weekly_trend": context.weekly_trend,
            "relative_strength_20d": context.relative_strength_20d,
            "volume_ratio_same_time": context.volume_ratio_same_time,
            "price_vs_vwap": features.price_vs_vwap,
            "data_complete": features.data_complete,
            "risk_checks": " | ".join(decision.risk_checks),
            "data_cutoff": str(decision.data_cutoff) if decision.data_cutoff else None,
            "state_as_of": str(decision.state_as_of or instrument_state.as_of),
            "executed": False,
            "order_id": "",
        }
        if execute and decision.action in {"BUY", "SELL"} and decision.quantity > 0:
            order_id = broker.place_order(
                decision.action,
                int(decision.quantity),
                f"{decision.t_mode}_OPEN",
            )
            self._pending = _PendingT(
                mode=decision.t_mode,
                order_id=order_id,
                state_as_of=decision.state_as_of,
            )
            row["executed"] = True
            row["order_id"] = order_id
        self.decisions.append(row)

    def _decision_context(self, as_of: pd.Timestamp) -> DecisionContext:
        context = DecisionContext()
        weekly = analyze_weekly_state(
            self.deps.daily_bars,
            as_of=as_of,
            settings=self.deps.analysis_settings,
            symbol=self.deps.symbol,
        )
        context = replace(context, weekly_trend=weekly.trend)
        benchmarks: dict[str, pd.DataFrame] = {}
        if not self.deps.market_daily_bars.empty:
            benchmarks[self.deps.market_symbol or "market"] = (
                self.deps.market_daily_bars
            )
        if not self.deps.industry_daily_bars.empty and self.deps.industry_symbol:
            benchmarks[self.deps.industry_symbol] = self.deps.industry_daily_bars
        if benchmarks:
            strength = compute_relative_strength(
                self.deps.daily_bars, benchmarks, windows=(20,), as_of=as_of
            )
            preferred = self.deps.industry_symbol or self.deps.market_symbol
            key = f"vs_{preferred}_20d"
            context = replace(context, relative_strength_20d=strength.get(key))
        return context


class StateBaselinePolicy(TradePolicy):
    """Daily long/flat baseline used to exercise the state-to-order path."""

    def on_bar(self, bar: BarEvent, broker: BrokerPort) -> None:
        state = analyze_daily_state(
            self.deps.daily_bars,
            as_of=broker.now,
            settings=self.deps.analysis_settings,
            symbol=self.deps.symbol,
            asset_type=self.deps.instrument.asset_type,
        )
        position = broker.position_of(self.deps.symbol)
        available = broker.available_of(self.deps.symbol)
        lot = self.deps.instrument.lot_size
        bullish = (
            state.trend == TREND_UP
            or state.bottom_stage in BOTTOM_LATE_STAGES
            or (
                state.reversal_direction == "UP"
                and state.reversal_level in REVERSAL_CONFIRMED
            )
        )
        bearish = (
            state.trend == TREND_DOWN
            or state.top_stage in TOP_RISK_STAGES
            or (
                state.reversal_direction == "DOWN"
                and state.reversal_level in REVERSAL_CONFIRMED
            )
        )
        action = "NO_TRADE"
        quantity = 0
        if position <= 0 and bullish and state.top_stage not in TOP_RISK_STAGES:
            price = float(bar.close)
            if price > 0:
                ratio = position_budget(state, self.deps.max_position_pct)
                quantity = affordable_quantity(broker.cash * ratio, price, lot)
                if quantity >= lot:
                    action = "BUY"
        elif position > 0 and bearish:
            quantity = int(min(position, available) // lot) * lot
            if quantity >= lot:
                action = "SELL"
        if action in {"BUY", "SELL"}:
            broker.place_order(
                action,
                quantity,
                "STATE_ENTRY" if action == "BUY" else "STATE_EXIT",
            )
        self.decisions.append(
            {
                "time": str(broker.now),
                "action": action,
                "t_mode": "NONE",
                "quantity": quantity,
                "reason": (
                    f"日线状态 {state.trend} "
                    f"{state.top_stage or ''}{state.bottom_stage or ''}"
                ),
                "instrument_trend": state.trend,
                "instrument_top": state.top_stage,
                "instrument_bottom": state.bottom_stage,
                "state_as_of": str(state.as_of),
                "data_cutoff": str(broker.now),
                "executed": action in {"BUY", "SELL"},
            }
        )


def _previous_daily_close(daily: pd.DataFrame, day: date) -> float | None:
    frame = daily[pd.to_datetime(daily["trade_date"]).dt.date < day]
    if frame.empty:
        return None
    return float(frame["close"].iloc[-1])


POLICY_FACTORIES: dict[str, Callable[[BacktestDeps], TradePolicy]] = {
    "5m": TTradePolicy,
    "1d": StateBaselinePolicy,
}
