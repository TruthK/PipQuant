from datetime import date

import numpy as np
import pandas as pd
from conftest import make_daily_bars

from ashare.analysis import (
    aggregate_bars,
    calculate_features,
    prepare_daily_bars,
)


def _daily_frame(dates, opens, highs, lows, closes, volumes):
    stamps = pd.to_datetime(dates)
    return pd.DataFrame(
        {
            "symbol": "512480.SH",
            "timeframe": "1d",
            "bar_time": stamps + pd.offsets.Hour(15),
            "trade_date": [ts.date() for ts in stamps],
            "open": opens,
            "high": highs,
            "low": lows,
            "close": closes,
            "volume": volumes,
            "amount": np.array(volumes) * np.array(closes),
            "volume_unit": "shares",
            "price_basis": "raw",
            "adjustment_factor": 1.0,
            "source": "test",
            "fetched_at": pd.Timestamp("2024-06-01"),
        }
    )


def test_weekly_aggregation_ohlcv_and_incomplete_last_period():
    daily = _daily_frame(
        ["2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05", "2024-01-08"],
        opens=[10, 11, 12, 13, 14],
        highs=[10.5, 11.5, 12.5, 13.5, 14.5],
        lows=[9.5, 10.5, 11.5, 12.5, 13.5],
        closes=[10.2, 11.2, 12.2, 13.2, 14.2],
        volumes=[100, 200, 300, 400, 500],
    )
    weekly = aggregate_bars(daily, "1w")
    assert len(weekly) == 2
    first = weekly.iloc[0]
    assert first["trade_date"] == date(2024, 1, 5)
    assert first["open"] == 10
    assert first["high"] == 13.5
    assert first["low"] == 9.5
    assert first["close"] == 13.2
    assert first["volume"] == 1000
    assert bool(first["is_complete"]) is True
    assert bool(weekly.iloc[1]["is_complete"]) is False


def test_monthly_aggregation_boundaries():
    daily = _daily_frame(
        ["2024-01-02", "2024-01-31", "2024-02-01", "2024-02-29"],
        opens=[10, 11, 12, 13],
        highs=[10.5, 11.5, 12.5, 13.5],
        lows=[9.5, 10.5, 11.5, 12.5],
        closes=[10.2, 11.2, 12.2, 13.2],
        volumes=[100, 200, 300, 400],
    )
    monthly = aggregate_bars(daily, "1M")
    assert len(monthly) == 2
    assert monthly.iloc[0]["trade_date"] == date(2024, 1, 31)
    assert monthly.iloc[0]["close"] == 11.2
    assert monthly.iloc[0]["volume"] == 300
    assert bool(monthly.iloc[0]["is_complete"]) is True
    assert bool(monthly.iloc[1]["is_complete"]) is True


def test_week_is_complete_on_friday_but_not_midweek():
    friday = _daily_frame(
        ["2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05"],
        opens=[10, 11, 12, 13],
        highs=[10.5, 11.5, 12.5, 13.5],
        lows=[9.5, 10.5, 11.5, 12.5],
        closes=[10.2, 11.2, 12.2, 13.2],
        volumes=[100, 200, 300, 400],
    )
    thursday = friday.iloc[:-1]

    assert bool(aggregate_bars(friday, "1w").iloc[-1]["is_complete"]) is True
    assert bool(aggregate_bars(thursday, "1w").iloc[-1]["is_complete"]) is False


def test_prepare_daily_uses_adjustment_factor():
    daily = make_daily_bars(periods=5)
    daily["adjustment_factor"] = 2.0
    prepared = prepare_daily_bars(daily)
    assert np.allclose(prepared["close_adj"], prepared["close"] * 2.0)
    assert np.allclose(prepared["open_adj"], prepared["open"] * 2.0)


def test_calculate_features_has_expected_columns_and_sane_values():
    daily = prepare_daily_bars(make_daily_bars(periods=120, daily_drift=0.003))
    features = calculate_features(daily)
    last = features.iloc[-1]
    for column in [
        "sma5",
        "sma20",
        "sma60",
        "sma20_slope",
        "sma60_slope",
        "rsi14",
        "macd_hist",
        "atr14",
        "atr_pct",
        "volume_ratio",
        "high20",
        "low20",
        "high20_prev",
        "low20_prev",
        "drawdown60",
        "ret5",
        "ret20",
    ]:
        assert column in features.columns
    assert last["sma20"] > last["sma60"]
    assert 50 < last["rsi14"] <= 100
    assert last["atr_pct"] > 0
    assert last["volume_ratio"] > 0
    assert last["drawdown60"] <= 0


def test_feature_calculation_is_prefix_invariant():
    daily = prepare_daily_bars(
        make_daily_bars(periods=120, daily_drift=0.001, noise=0.004)
    )
    cutoff = 89
    full = calculate_features(daily)
    truncated = calculate_features(daily.iloc[: cutoff + 1].copy())
    columns = [
        "sma5",
        "sma20",
        "sma60",
        "sma20_slope",
        "rsi14",
        "macd_hist",
        "atr14",
        "volume_ratio",
        "high20",
        "drawdown60",
        "ret20",
    ]
    assert np.allclose(
        full.iloc[: cutoff + 1][columns].to_numpy(dtype=float),
        truncated[columns].to_numpy(dtype=float),
        equal_nan=True,
    )


def test_weekly_aggregation_is_prefix_invariant_for_completed_weeks():
    daily = make_daily_bars(periods=30)
    full = aggregate_bars(daily, "1w")
    cutoff = pd.Timestamp(full.iloc[1]["trade_date"])
    truncated = aggregate_bars(
        daily[pd.to_datetime(daily["trade_date"]) <= cutoff], "1w"
    )
    assert full.iloc[0]["close"] == truncated.iloc[0]["close"]
    assert full.iloc[0]["volume"] == truncated.iloc[0]["volume"]
