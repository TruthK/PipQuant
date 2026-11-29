"""Executable contracts for the analysis features and the trade-policy plugin seam."""

from __future__ import annotations

from datetime import date

import pandas as pd
from conftest import make_daily_bars

from ashare.analysis import calculate_features, prepare_daily_bars
from ashare.backtest import BacktestDeps, BarEvent, TradePolicy
from ashare.backtest.results import adapt_result
from ashare.shared import AnalysisSettings, DecisionSettings, Instrument

FEATURE_COLUMNS = {
    "sma5",
    "sma20",
    "sma60",
    "sma20_slope",
    "sma60_slope",
    "rsi14",
    "rsi_prev",
    "macd_hist",
    "macd_hist_prev",
    "atr14",
    "atr_pct",
    "volume_ratio",
    "volume_expansion",
    "amount_ratio",
    "high20",
    "low20",
    "high20_prev",
    "low20_prev",
    "high120",
    "low120",
    "drawdown60",
    "drawdown120",
    "low5",
    "low10",
    "higher_low",
    "lower_high",
}


def test_feature_contract_columns_are_present_and_numeric():
    features = calculate_features(prepare_daily_bars(make_daily_bars(periods=180)))
    missing = FEATURE_COLUMNS - set(features.columns)
    assert not missing, f"missing feature columns: {sorted(missing)}"
    last = features.iloc[-1]
    for column in ("sma20", "sma60", "rsi14", "atr14", "volume_ratio", "drawdown60"):
        assert pd.notna(last[column]), column


class _FakeBroker:
    def __init__(self) -> None:
        self.now = pd.Timestamp("2024-01-02 09:45")
        self.trading_day = date(2024, 1, 2)
        self.cash = 100000.0
        self.orders: list[tuple[str, int, str]] = []

    def position_of(self, symbol: str) -> float:
        return 0.0

    def available_of(self, symbol: str) -> float:
        return 0.0

    def place_order(self, side, quantity: int, tag: str) -> str:
        self.orders.append((side, quantity, tag))
        return "order-1"


class _RecordingPolicy(TradePolicy):
    def on_bar(self, bar, broker) -> None:
        order_id = broker.place_order("BUY", 100, "PLUGIN")
        self.decisions.append(
            {"time": str(broker.now), "action": "BUY", "order_id": order_id}
        )


def _deps() -> BacktestDeps:
    return BacktestDeps(
        symbol="512480.SH",
        instrument=Instrument("512480.SH", "半导体ETF", "etf", "T1", 100, True, True),
        daily_bars=pd.DataFrame(),
        minute_bars=pd.DataFrame(),
        market_daily_bars=pd.DataFrame(),
        market_symbol="",
        industry_daily_bars=pd.DataFrame(),
        industry_symbol="",
        analysis_settings=AnalysisSettings(rule_version="test", min_bars={"1d": 1}),
        decision_settings=DecisionSettings(
            decision_times=("09:45", "14:45"),
            max_t_trade_lots=1,
            min_t_trade_lots=1,
            max_t_trade_ratio=0.3,
            market_risk_top_stages=("T3", "T4"),
        ),
        initial_base_lots=1,
        max_position_pct=0.9,
    )


def test_custom_trade_policy_uses_broker_port():
    policy = _RecordingPolicy(_deps())
    broker = _FakeBroker()
    policy.on_bar(
        BarEvent(
            symbol="512480.SH",
            timestamp=pd.Timestamp("2024-01-02 09:45"),
            open=10.0,
            high=10.1,
            low=9.9,
            close=10.0,
            volume=1000.0,
        ),
        broker,
    )
    assert broker.orders == [("BUY", 100, "PLUGIN")]
    assert policy.decisions[0]["order_id"] == "order-1"


def test_backtest_result_adapter_owns_engine_result_shape():
    class EngineResult:
        orders_df = pd.DataFrame({"engine_order_id": ["o1"]})
        trades_df = pd.DataFrame({"engine_trade_id": ["t1"]})
        executions_df = pd.DataFrame({"engine_execution_id": ["e1"]})
        equity_curve = pd.Series(
            [100000.0, 100100.0],
            index=pd.date_range("2024-01-02 09:35", periods=2, freq="5min"),
        )
        metrics_df = pd.DataFrame({"value": [1.5]}, index=["total_return_pct"])

    output = adapt_result(EngineResult())

    assert list(output.orders.columns) == ["engine_order_id"]
    assert list(output.trades.columns) == ["engine_trade_id"]
    assert list(output.executions.columns) == ["engine_execution_id"]
    assert list(output.equity_curve.columns) == ["timestamp", "equity"]
    assert output.metrics == {"total_return_pct": 1.5}
