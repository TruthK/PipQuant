from datetime import datetime

import numpy as np
import pandas as pd
from conftest import bars_from_close, make_minute_series

from ashare.analysis import (
    CONF_INSUFFICIENT,
    TREND_DOWN,
    TREND_UNKNOWN,
    TREND_UP,
    AnalysisSettings,
    StateResult,
    analyze_symbol,
    analyze_universe,
    compute_relative_strength,
    summarize_timeframes,
)
from ashare.analysis.classifiers import classify_trend

SETTINGS = AnalysisSettings(
    rule_version="test-rules",
    min_bars={"1M": 24, "1w": 24, "1d": 60, "5m": 30},
)


def _analyze(closes, **kwargs) -> object:
    volume = kwargs.pop("volume", None)
    daily = bars_from_close(closes, volume=volume, **kwargs)
    return analyze_symbol(
        daily,
        as_of=pd.Timestamp(daily["bar_time"].iloc[-1]),
        settings=SETTINGS,
        symbol="512480.SH",
    )


def test_pure_uptrend_is_uptrend_without_top_or_reversal():
    result = _analyze(np.linspace(10, 20, 180))
    state = result.states["1d"]
    assert state.trend == TREND_UP
    assert state.top_stage is None
    assert state.bottom_stage is None
    assert state.rebound_stage is None
    assert state.reversal_direction is None
    assert state.confidence in {"HIGH", "MEDIUM"}
    assert state.evidence


def test_pure_downtrend_is_downtrend_and_does_not_claim_a_fresh_top():
    result = _analyze(np.linspace(20, 10, 180))
    state = result.states["1d"]
    assert state.trend == TREND_DOWN
    assert state.top_stage is None
    assert state.reversal_direction is None
    assert state.bottom_stage == "B1"


def test_top_plateau_and_top_decline():
    rise = np.linspace(10, 20, 120)
    plateau = np.linspace(20, 19.2, 30)
    volume = np.r_[np.full(120, 1e6), np.full(30, 1.6e6)]
    plateau_state = _analyze(np.r_[rise, plateau], volume=volume).states["1d"]
    assert plateau_state.top_stage in {"T1", "T2"}

    decline = np.linspace(20, 17.5, 30)
    decline_state = _analyze(np.r_[rise, decline]).states["1d"]
    assert decline_state.top_stage == "T3"

    deep_decline = np.linspace(20, 14, 30)
    complete_state = _analyze(np.r_[rise, deep_decline]).states["1d"]
    assert complete_state.top_stage == "T4"


def test_bottom_panic_B3_and_B4():
    decline = np.linspace(20, 12, 120)
    panic = _analyze(
        np.r_[decline, [11, 10, 9]],
        volume=np.r_[np.full(120, 1e6), [3e6, 4e6, 5e6]],
    ).states["1d"]
    assert panic.bottom_stage == "B2"

    decline = np.linspace(20, 10, 120)
    stable = 10 + 0.3 * np.sin(np.arange(40) / 3)
    b3 = _analyze(
        np.r_[decline, stable],
        volume=np.r_[np.full(120, 1e6), np.full(40, 5e5)],
    ).states["1d"]
    assert b3.bottom_stage == "B3"

    recovery = np.linspace(10, 11.8, 25)
    b4 = _analyze(
        np.r_[decline, recovery],
        volume=np.r_[np.full(120, 1e6), np.full(25, 2e6)],
    ).states["1d"]
    assert b4.bottom_stage == "B4"
    assert b4.confidence in {"HIGH", "MEDIUM"}


def test_rebound_stages_and_failure():
    decline = np.linspace(20, 10, 120)
    rally = np.linspace(10, 11.5, 12)
    rebound = _analyze(
        np.r_[decline, rally],
        volume=np.r_[np.full(120, 1e6), np.full(12, 2e6)],
    ).states["1d"]
    assert rebound.rebound_stage in {"R2", "R3", "R4"}

    decline = np.linspace(20, 12, 100)
    rally = np.linspace(12, 13.5, 15)
    drop = np.linspace(13.5, 11.5, 10)
    failed = _analyze(
        np.r_[decline, rally, drop],
        volume=np.r_[np.full(100, 1e6), np.full(15, 2e6), np.full(10, 1.5e6)],
    ).states["1d"]
    assert failed.rebound_stage == "R6"
    assert failed.reversal_direction == "UP"
    assert failed.reversal_level == "FAILED"


def test_uptrend_pullback_is_not_labelled_rebound():
    uptrend = np.linspace(10, 20, 150)
    pullback = np.linspace(20, 18, 15)
    state = _analyze(np.r_[uptrend, pullback]).states["1d"]
    assert state.rebound_stage is None
    assert any("回调" in risk for risk in state.risks)


def test_up_and_down_reversal_confirmation():
    decline = np.linspace(20, 10, 120)
    recovery = np.linspace(10, 15, 50)
    up = _analyze(
        np.r_[decline, recovery],
        volume=np.r_[np.full(120, 1e6), np.full(50, 2e6)],
    ).states["1d"]
    assert up.reversal_direction == "UP"
    assert up.reversal_level in {"EARLY_CONFIRMED", "CONFIRMED"}
    assert up.bottom_stage in {"B4", "B5"}

    rise = np.linspace(10, 20, 120)
    fall = np.linspace(20, 15, 50)
    down = _analyze(
        np.r_[rise, fall],
        volume=np.r_[np.full(120, 1e6), np.full(50, 2e6)],
    ).states["1d"]
    assert down.reversal_direction == "DOWN"
    assert down.reversal_level in {"EARLY_CONFIRMED", "CONFIRMED"}
    assert down.top_stage in {"T3", "T4"}


def test_data_insufficient_is_explicit():
    result = _analyze(np.linspace(10, 11, 20))
    state = result.states["1d"]
    assert state.trend == TREND_UNKNOWN
    assert state.confidence == CONF_INSUFFICIENT
    assert any("数据" in item for item in state.evidence)


def test_prefix_invariance_of_states():
    closes = np.r_[
        np.linspace(10, 20, 150),
        np.linspace(20, 18, 30),
        np.linspace(18, 19.5, 30),
    ]
    daily = bars_from_close(closes)
    cutoff_index = 199
    cutoff = pd.Timestamp(daily["bar_time"].iloc[cutoff_index])
    full = analyze_symbol(
        daily,
        as_of=cutoff,
        settings=SETTINGS,
        symbol="512480.SH",
    )
    truncated = analyze_symbol(
        daily.iloc[: cutoff_index + 1].copy(),
        as_of=cutoff,
        settings=SETTINGS,
        symbol="512480.SH",
    )
    for timeframe in ("1d", "1w", "1M"):
        left, right = full.states[timeframe], truncated.states[timeframe]
        assert left.trend == right.trend
        assert left.top_stage == right.top_stage
        assert left.bottom_stage == right.bottom_stage
        assert left.rebound_stage == right.rebound_stage
        assert left.reversal_direction == right.reversal_direction
        assert left.reversal_level == right.reversal_level
        assert left.confidence == right.confidence


def test_multi_timeframe_states_and_summary():
    closes = np.r_[np.linspace(10, 20, 1400), np.linspace(20, 17, 100)]
    minute = make_minute_series(
        start="2024-01-02", days=5, symbol="512480.SH", start_price=17.0
    )
    daily = bars_from_close(closes)
    result = analyze_symbol(
        daily,
        minute,
        as_of=pd.Timestamp(daily["bar_time"].iloc[-1]),
        settings=SETTINGS,
        symbol="512480.SH",
    )
    assert {"1M", "1w", "1d", "5m"} <= set(result.states)
    assert result.notes

    states = {
        "1M": StateResult(
            "x", "1M", datetime.now(), TREND_UP, None, None, None, None, None, "HIGH"
        ),
        "1w": StateResult(
            "x", "1w", datetime.now(), TREND_DOWN, None, None, None, None, None, "HIGH"
        ),
        "1d": StateResult(
            "x", "1d", datetime.now(), TREND_DOWN, None, "B3", "R2", None, None, "HIGH"
        ),
        "5m": StateResult(
            "x", "5m", datetime.now(), TREND_DOWN, None, "B3", None, None, None, "HIGH"
        ),
    }
    notes = summarize_timeframes(states)
    assert any("月线" in note and "周线" in note for note in notes)
    assert any("反弹" in note and "周线" in note for note in notes)
    assert any("5分钟" in note for note in notes)


def test_conflicting_trend_evidence_returns_unknown():
    features = pd.DataFrame(
        [
            {
                "close_adj": 11.0,
                "sma20": 10.0,
                "sma60": 12.0,
                "sma20_slope": 0.01,
                "sma60_slope": -0.01,
                "macd_hist": 0.1,
                "high20": 11.0,
                "high20_prev": 12.0,
                "low20": 9.0,
                "low20_prev": 10.0,
                "lower_high": True,
                "rsi14": 50.0,
            }
        ]
    )
    trend, evidence, risks = classify_trend(features)
    assert trend == TREND_UNKNOWN
    assert any("冲突" in item for item in evidence + risks)


def test_summary_reports_monthly_up_weekly_top_and_nested_reversal():
    states = {
        "1M": StateResult(
            "x", "1M", datetime.now(), TREND_UP, None, None, None, None, None, "HIGH"
        ),
        "1w": StateResult(
            "x",
            "1w",
            datetime.now(),
            TREND_UP,
            "T2",
            None,
            None,
            "UP",
            "CANDIDATE",
            "HIGH",
        ),
        "1d": StateResult(
            "x",
            "1d",
            datetime.now(),
            TREND_UP,
            None,
            None,
            None,
            "UP",
            "CONFIRMED",
            "HIGH",
        ),
    }
    notes = summarize_timeframes(states)
    assert any("月线上涨" in note and "周线" in note for note in notes)
    assert any("周线反转" in note and "日线反转" in note for note in notes)


def test_state_change_is_recorded():
    closes = np.linspace(10, 20, 180)
    daily = bars_from_close(closes)
    previous = StateResult(
        symbol="512480.SH",
        timeframe="1d",
        as_of=datetime.now(),
        trend=TREND_DOWN,
        top_stage=None,
        bottom_stage="B3",
        rebound_stage=None,
        reversal_direction=None,
        reversal_level=None,
        confidence="MEDIUM",
    )
    result = analyze_symbol(
        daily,
        as_of=pd.Timestamp(daily["bar_time"].iloc[-1]),
        settings=SETTINGS,
        symbol="512480.SH",
        previous_states={"1d": previous},
    )
    change = result.states["1d"].state_change
    assert change["trend"]["from"] == TREND_DOWN
    assert change["trend"]["to"] == TREND_UP
    assert "bottom_stage" in change


def test_relative_strength_vs_benchmark():
    symbol = bars_from_close(np.linspace(10, 18, 120), symbol="512480.SH")
    benchmark = bars_from_close(np.linspace(10, 12, 120), symbol="000001.SH")
    result = compute_relative_strength(
        symbol, {"000001.SH": benchmark}, windows=(20, 60)
    )
    assert result["vs_000001.SH_20d"] > 0
    assert result["vs_000001.SH_60d"] > 0


def test_analyze_symbol_truncates_benchmarks_at_as_of():
    symbol = bars_from_close(np.full(120, 10.0), symbol="512480.SH")
    benchmark_close = np.r_[np.full(100, 10.0), np.linspace(10.0, 20.0, 20)]
    benchmark = bars_from_close(benchmark_close, symbol="000001.SH")
    cutoff = pd.Timestamp(symbol["bar_time"].iloc[99])

    result = analyze_symbol(
        symbol,
        as_of=cutoff,
        settings=SETTINGS,
        symbol="512480.SH",
        benchmarks={"000001.SH": benchmark},
    )

    assert abs(result.relative_strength["vs_000001.SH_20d"]) < 0.01


def test_analysis_metrics_include_volume_and_amount():
    result = _analyze(np.linspace(10, 20, 180))
    assert result.metrics["volume"] > 0
    assert result.metrics["amount"] > 0
    assert result.metrics["volume_ratio"] > 0
    assert result.metrics["amount_ratio"] > 0


def test_analyze_universe_uses_industry_benchmark():
    stock = bars_from_close(np.linspace(10, 15, 120), symbol="600519.SH")
    industry = bars_from_close(np.linspace(10, 12, 120), symbol="512480.SH")
    results = analyze_universe(
        {"600519.SH": stock},
        as_of=pd.Timestamp(stock["bar_time"].iloc[-1]),
        settings=SETTINGS,
        asset_types={"600519.SH": "stock"},
        benchmarks_by_symbol={"600519.SH": {"512480.SH": industry}},
    )
    assert results[0].relative_strength["vs_512480.SH_20d"] > 0


def test_etf_adjustment_limitation_is_recorded():
    daily = bars_from_close(np.linspace(10, 20, 180), symbol="512480.SH")
    result = analyze_symbol(
        daily,
        as_of=pd.Timestamp(daily["bar_time"].iloc[-1]),
        settings=SETTINGS,
        symbol="512480.SH",
        asset_type="etf",
    )
    assert any("复权因子" in risk for risk in result.states["1d"].risks)
