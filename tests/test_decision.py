from datetime import datetime

import pandas as pd
import pytest
from conftest import make_minute_series

from ashare.analysis import (
    CONF_INSUFFICIENT,
    IntradayFeatures,
    StateResult,
    compute_intraday_features,
)
from ashare.decision import (
    DecisionContext,
    PositionSnapshot,
    evaluate_t_decision,
    position_budget,
)
from ashare.shared import DecisionSettings, Instrument

SETTINGS = DecisionSettings(
    decision_times=("09:45", "14:45"),
    max_t_trade_lots=5,
    min_t_trade_lots=1,
    max_t_trade_ratio=0.5,
    market_risk_top_stages=("T3", "T4"),
)

ETF = Instrument(
    symbol="512480.SH",
    name="半导体ETF",
    asset_type="etf",
    settlement_mode="T1",
    lot_size=100,
    minute_enabled=True,
    settlement_confirmed=True,
)


def _state(
    trend="震荡",
    top=None,
    bottom=None,
    rebound=None,
    reversal_direction=None,
    reversal_level=None,
    confidence="MEDIUM",
) -> StateResult:
    return StateResult(
        symbol="512480.SH",
        timeframe="1d",
        as_of=datetime(2024, 1, 2, 9, 45),
        trend=trend,
        top_stage=top,
        bottom_stage=bottom,
        rebound_stage=rebound,
        reversal_direction=reversal_direction,
        reversal_level=reversal_level,
        confidence=confidence,
    )


def _features(
    time="09:45",
    price=10.0,
    vwap=10.1,
    momentum=-0.001,
    complete=True,
) -> IntradayFeatures:
    stamp = pd.Timestamp(f"2024-01-02 {time}")
    return IntradayFeatures(
        data_complete=complete,
        last_bar_time=stamp,
        last_price=price,
        vwap=vwap,
        price_vs_vwap=price / vwap - 1,
        momentum_5=momentum,
        momentum_bars=5,
        day_return=0.0,
        bar_count=3,
        expected_bars=3,
        trade_date=stamp.date(),
        day_high=price,
        day_low=price,
        day_open=price,
        gap=None,
        volume_ratio_same_time=None,
        cumulative_volume=1000.0,
        cumulative_amount=10000.0,
    )


def _position(base=1000, sellable=1000, cash=100000) -> PositionSnapshot:
    return PositionSnapshot(
        base_position=base,
        tactical_position=0,
        sellable=sellable,
        cash=cash,
        last_price=10.0,
    )


def test_no_trade_outside_decision_times():
    decision = evaluate_t_decision(
        _state(trend="上涨"),
        _state(trend="上涨"),
        _features(time="10:00"),
        _position(),
        ETF,
        datetime(2024, 1, 2, 10, 0),
        SETTINGS,
    )
    assert decision.action == "NO_TRADE"
    assert any("09:45" in reason or "决策" in reason for reason in decision.reason)


def test_missing_market_state_blocks_t_trade():
    decision = evaluate_t_decision(
        None,
        _state(trend="上涨"),
        _features(),
        _position(),
        ETF,
        datetime(2024, 1, 2, 9, 45),
        SETTINGS,
    )
    assert decision.action == "NO_TRADE"
    assert any("市场环境" in reason for reason in decision.reason)


def test_unknown_settlement_blocks_t_trade():
    unknown = Instrument("512480.SH", "半导体ETF", "etf", "UNKNOWN", 100, True, False)
    decision = evaluate_t_decision(
        _state(),
        _state(trend="上涨"),
        _features(),
        _position(),
        unknown,
        datetime(2024, 1, 2, 9, 45),
        SETTINGS,
    )
    assert decision.action == "NO_TRADE"
    assert any("结算" in reason for reason in decision.reason)


def test_market_state_with_insufficient_data_blocks_t_trade():
    decision = evaluate_t_decision(
        _state(trend="状态不明", confidence=CONF_INSUFFICIENT),
        _state(trend="上涨"),
        _features(price=10.0, vwap=10.15, momentum=-0.001),
        _position(),
        ETF,
        datetime(2024, 1, 2, 9, 45),
        SETTINGS,
    )
    assert decision.action == "NO_TRADE"
    assert any("数据不足" in reason for reason in decision.reason)


def test_positive_t_buy_dip_in_uptrend():
    decision = evaluate_t_decision(
        _state(trend="震荡"),
        _state(trend="上涨"),
        _features(price=10.0, vwap=10.15, momentum=-0.001),
        _position(),
        ETF,
        datetime(2024, 1, 2, 9, 45),
        SETTINGS,
    )
    assert decision.action == "BUY"
    assert decision.t_mode == "POSITIVE_T"
    assert decision.quantity == 500
    assert decision.data_cutoff <= decision.decision_time


def test_negative_t_sell_strength_after_top():
    decision = evaluate_t_decision(
        _state(trend="震荡"),
        _state(trend="震荡", top="T2"),
        _features(time="14:45", price=10.3, vwap=10.15, momentum=0.001),
        _position(),
        ETF,
        datetime(2024, 1, 2, 14, 45),
        SETTINGS,
    )
    assert decision.action == "SELL"
    assert decision.t_mode == "NEGATIVE_T"
    assert decision.quantity == 500


def test_rebound_exhaustion_supports_negative_t():
    decision = evaluate_t_decision(
        _state(trend="震荡"),
        _state(trend="下跌", rebound="R5"),
        _features(time="14:45", price=10.3, vwap=10.15, momentum=0.001),
        _position(),
        ETF,
        datetime(2024, 1, 2, 14, 45),
        SETTINGS,
    )
    assert decision.action == "SELL"
    assert decision.t_mode == "NEGATIVE_T"


def test_sellable_insufficient_blocks():
    decision = evaluate_t_decision(
        _state(),
        _state(top="T2"),
        _features(price=10.3, vwap=10.15, momentum=0.001),
        _position(base=50, sellable=50),
        ETF,
        datetime(2024, 1, 2, 9, 45),
        SETTINGS,
    )
    assert decision.action == "NO_TRADE"
    assert any("可卖" in reason for reason in decision.reason)


def test_cash_insufficient_blocks_positive_t():
    decision = evaluate_t_decision(
        _state(),
        _state(trend="上涨"),
        _features(),
        _position(cash=10),
        ETF,
        datetime(2024, 1, 2, 9, 45),
        SETTINGS,
    )
    assert decision.action == "NO_TRADE"
    assert any("现金" in reason for reason in decision.reason)


def test_future_bar_is_rejected():
    features = _features(time="09:50")
    decision = evaluate_t_decision(
        _state(),
        _state(trend="上涨"),
        features,
        _position(),
        ETF,
        datetime(2024, 1, 2, 9, 45),
        SETTINGS,
    )
    assert decision.action == "NO_TRADE"
    assert any("未来" in reason or "时点" in reason for reason in decision.reason)


def test_incomplete_intraday_data_is_rejected():
    decision = evaluate_t_decision(
        _state(),
        _state(trend="上涨"),
        _features(complete=False),
        _position(),
        ETF,
        datetime(2024, 1, 2, 9, 45),
        SETTINGS,
    )
    assert decision.action == "NO_TRADE"
    assert any("数据" in reason for reason in decision.reason)


def test_market_top_risk_blocks_positive_t():
    decision = evaluate_t_decision(
        _state(trend="下跌", top="T3"),
        _state(trend="上涨"),
        _features(),
        _position(),
        ETF,
        datetime(2024, 1, 2, 9, 45),
        SETTINGS,
    )
    assert decision.action == "NO_TRADE"
    assert any("市场" in reason for reason in decision.reason)


def test_no_clear_edge_returns_no_trade_with_reason():
    decision = evaluate_t_decision(
        _state(),
        _state(),
        _features(price=10.0, vwap=10.0, momentum=0.0),
        _position(),
        ETF,
        datetime(2024, 1, 2, 9, 45),
        SETTINGS,
    )
    assert decision.action == "NO_TRADE"
    assert decision.reason
    assert decision.risk_checks


def test_position_budget_by_state():
    assert position_budget(_state(trend="下跌")) == pytest.approx(0.2)
    assert position_budget(_state(top="T3")) == pytest.approx(0.2)
    assert position_budget(_state(bottom="B3")) == pytest.approx(0.4)
    assert position_budget(_state(bottom="B4")) == pytest.approx(0.7)
    assert position_budget(_state(trend="上涨")) == pytest.approx(0.9)
    assert position_budget(_state(trend="震荡")) == pytest.approx(0.5)


def test_weekly_conflict_requires_stronger_discount():
    weak = evaluate_t_decision(
        _state(),
        _state(trend="上涨"),
        _features(price=10.0, vwap=10.03, momentum=-0.001),
        _position(),
        ETF,
        datetime(2024, 1, 2, 9, 45),
        SETTINGS,
        context=DecisionContext(weekly_trend="下跌"),
    )
    assert weak.action == "NO_TRADE"
    strong = evaluate_t_decision(
        _state(),
        _state(trend="上涨"),
        _features(price=10.0, vwap=10.06, momentum=-0.001),
        _position(),
        ETF,
        datetime(2024, 1, 2, 9, 45),
        SETTINGS,
        context=DecisionContext(weekly_trend="下跌"),
    )
    assert strong.action == "BUY"


def test_low_same_time_volume_blocks_t():
    decision = evaluate_t_decision(
        _state(),
        _state(trend="上涨"),
        _features(),
        _position(),
        ETF,
        datetime(2024, 1, 2, 9, 45),
        SETTINGS,
        context=DecisionContext(volume_ratio_same_time=0.4),
    )
    assert decision.action == "NO_TRADE"
    assert any("量能" in reason for reason in decision.reason)


def test_weak_relative_strength_blocks_positive_t():
    decision = evaluate_t_decision(
        _state(),
        _state(trend="上涨"),
        _features(),
        _position(),
        ETF,
        datetime(2024, 1, 2, 9, 45),
        SETTINGS,
        context=DecisionContext(relative_strength_20d=-0.08),
    )
    assert decision.action == "NO_TRADE"
    assert any("基准" in reason for reason in decision.reason)


def test_unconfirmed_etf_settlement_blocks_t():
    unconfirmed = Instrument("512480.SH", "半导体ETF", "etf", "T1", 100, True, False)
    decision = evaluate_t_decision(
        _state(),
        _state(trend="上涨"),
        _features(),
        _position(),
        unconfirmed,
        datetime(2024, 1, 2, 9, 45),
        SETTINGS,
    )
    assert decision.action == "NO_TRADE"
    assert any("确认" in reason for reason in decision.reason)


def test_decision_records_state_as_of():
    decision = evaluate_t_decision(
        _state(),
        _state(trend="上涨"),
        _features(),
        _position(),
        ETF,
        datetime(2024, 1, 2, 9, 45),
        SETTINGS,
    )
    assert decision.state_as_of is not None


def test_intraday_features_at_0945_uses_only_completed_bars():
    minute = make_minute_series(start="2024-01-02", days=2, symbol="512480.SH")
    features = compute_intraday_features(minute, as_of="2024-01-02 09:45")
    assert features.data_complete is True
    assert features.bar_count == 3
    assert features.last_bar_time == pd.Timestamp("2024-01-02 09:45")
    assert features.vwap > 0
    assert features.price_vs_vwap == pytest.approx(
        features.last_price / features.vwap - 1
    )


def test_intraday_features_at_1445_counts_45_bars():
    minute = make_minute_series(start="2024-01-02", days=2, symbol="512480.SH")
    features = compute_intraday_features(minute, as_of="2024-01-02 14:45")
    assert features.data_complete is True
    assert features.bar_count == 45
    assert features.last_bar_time == pd.Timestamp("2024-01-02 14:45")


def test_intraday_features_reject_extra_or_missing_labels():
    minute = make_minute_series(start="2024-01-02", days=1, symbol="512480.SH")
    extra = minute.copy()
    extra.loc[0, "bar_time"] = extra.loc[0, "bar_time"].replace(minute=36)
    features = compute_intraday_features(extra, as_of="2024-01-02 09:45")
    assert features.data_complete is False

    missing = minute[minute["bar_time"] != pd.Timestamp("2024-01-02 09:40")]
    features = compute_intraday_features(missing, as_of="2024-01-02 09:45")
    assert features.data_complete is False


def test_short_session_momentum_is_not_fabricated():
    minute = make_minute_series(
        start="2024-01-02", days=1, symbol="512480.SH", daily_drift=0.002
    )
    features = compute_intraday_features(minute, as_of="2024-01-02 09:45")
    assert features.momentum_bars == 2
    assert features.momentum_5 is not None
    assert features.momentum_5 != 0.0


def test_same_time_volume_ignores_incomplete_prior_sessions():
    minute = make_minute_series(start="2024-01-02", days=3, symbol="512480.SH")
    first_day = minute["bar_time"].dt.date == pd.Timestamp("2024-01-02").date()
    incomplete = minute[
        ~(first_day & (minute["bar_time"] == pd.Timestamp("2024-01-02 09:40")))
    ]

    features = compute_intraday_features(incomplete, as_of="2024-01-04 09:45")

    day3 = incomplete[
        incomplete["bar_time"].dt.date == pd.Timestamp("2024-01-04").date()
    ]
    day2 = incomplete[
        incomplete["bar_time"].dt.date == pd.Timestamp("2024-01-03").date()
    ]
    current_volume = float(day3.iloc[:3]["volume"].sum())
    complete_baseline = float(day2.iloc[:3]["volume"].sum())
    assert features.volume_ratio_same_time == pytest.approx(
        current_volume / complete_baseline
    )


def test_intraday_features_detect_missing_bars():
    minute = make_minute_series(start="2024-01-02", days=1, symbol="512480.SH")
    minute = minute[minute["bar_time"] != pd.Timestamp("2024-01-02 09:40")]
    features = compute_intraday_features(minute, as_of="2024-01-02 09:45")
    assert features.data_complete is False
    assert features.bar_count == 2
