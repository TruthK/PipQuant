import pandas as pd
from conftest import bars_from_close

from ashare.analysis import evaluate_state_signals, summarize_state_signals


def _states(rows) -> pd.DataFrame:
    frame = pd.DataFrame(rows)
    frame["as_of"] = pd.to_datetime(frame["as_of"])
    return frame


def test_bottom_signal_hits_in_rising_market():
    daily = bars_from_close(
        [10, 10, 10, 10, 10, 11, 12, 13, 14, 15],
        start="2024-01-02",
    )
    as_of = pd.Timestamp(daily["trade_date"].iloc[3]) + pd.offsets.Hour(15)
    states = _states(
        [
            {
                "symbol": "512480.SH",
                "timeframe": "1d",
                "as_of": as_of,
                "top_stage": None,
                "bottom_stage": "B3",
                "rebound_stage": None,
                "reversal_direction": None,
            }
        ]
    )
    detail, summary = evaluate_state_signals(states, daily, horizons=(3,))
    assert detail.iloc[0]["signal_type"] == "BOTTOM"
    assert bool(detail.iloc[0]["hit"]) is True
    assert summary.iloc[0]["hit_rate"] == 100.0


def test_top_signal_misses_in_rising_market():
    daily = bars_from_close(
        [10, 10, 10, 10, 10, 11, 12, 13, 14, 15],
        start="2024-01-02",
    )
    as_of = pd.Timestamp(daily["trade_date"].iloc[3]) + pd.offsets.Hour(15)
    states = _states(
        [
            {
                "symbol": "512480.SH",
                "timeframe": "1d",
                "as_of": as_of,
                "top_stage": "T2",
                "bottom_stage": None,
                "rebound_stage": None,
                "reversal_direction": None,
            }
        ]
    )
    detail, summary = evaluate_state_signals(states, daily, horizons=(3,))
    assert bool(detail.iloc[0]["hit"]) is False
    assert summary.iloc[0]["hit_rate"] == 0.0


def test_reversal_direction_is_used():
    daily = bars_from_close(
        [15, 14, 13, 12, 11, 10, 9, 8],
        start="2024-01-02",
    )
    as_of = pd.Timestamp(daily["trade_date"].iloc[3]) + pd.offsets.Hour(15)
    states = _states(
        [
            {
                "symbol": "512480.SH",
                "timeframe": "1d",
                "as_of": as_of,
                "top_stage": None,
                "bottom_stage": None,
                "rebound_stage": None,
                "reversal_direction": "DOWN",
            }
        ]
    )
    detail, _ = evaluate_state_signals(states, daily, horizons=(2,))
    assert detail.iloc[0]["signal_type"] == "REVERSAL_DOWN"
    assert bool(detail.iloc[0]["hit"]) is True


def test_coexisting_stages_are_evaluated_independently():
    daily = bars_from_close(
        [10, 10, 10, 10, 10, 9.5, 9, 8.5, 8, 7.5],
        start="2024-01-02",
    )
    as_of = pd.Timestamp(daily["trade_date"].iloc[3]) + pd.offsets.Hour(15)
    states = _states(
        [
            {
                "symbol": "512480.SH",
                "timeframe": "1d",
                "as_of": as_of,
                "top_stage": "T2",
                "bottom_stage": "B3",
                "rebound_stage": "R2",
                "reversal_direction": None,
                "reversal_level": None,
            }
        ]
    )
    detail, _ = evaluate_state_signals(states, daily, horizons=(2,))
    assert set(detail["signal_type"]) == {"TOP", "BOTTOM", "REBOUND"}


def test_failed_up_reversal_expects_original_downtrend():
    daily = bars_from_close(
        [15, 14, 13, 12, 11, 10, 9, 8],
        start="2024-01-02",
    )
    as_of = pd.Timestamp(daily["trade_date"].iloc[3]) + pd.offsets.Hour(15)
    states = _states(
        [
            {
                "symbol": "512480.SH",
                "timeframe": "1d",
                "as_of": as_of,
                "top_stage": None,
                "bottom_stage": None,
                "rebound_stage": None,
                "reversal_direction": "UP",
                "reversal_level": "FAILED",
            }
        ]
    )
    detail, _ = evaluate_state_signals(states, daily, horizons=(2,))
    assert detail.iloc[0]["signal_type"] == "REVERSAL_UP_FAILED"
    assert detail.iloc[0]["expected_direction"] == -1
    assert bool(detail.iloc[0]["hit"]) is True


def test_failed_rebound_expects_further_decline():
    daily = bars_from_close(
        [15, 14, 13, 12, 11, 10, 9, 8],
        start="2024-01-02",
    )
    as_of = pd.Timestamp(daily["trade_date"].iloc[3]) + pd.offsets.Hour(15)
    states = _states(
        [
            {
                "symbol": "512480.SH",
                "timeframe": "1d",
                "as_of": as_of,
                "top_stage": None,
                "bottom_stage": None,
                "rebound_stage": "R6",
                "reversal_direction": None,
            }
        ]
    )
    detail, _ = evaluate_state_signals(states, daily, horizons=(2,))
    assert detail.iloc[0]["signal_type"] == "REBOUND"
    assert detail.iloc[0]["expected_direction"] == -1
    assert bool(detail.iloc[0]["hit"]) is True


def test_summary_aggregates_symbols_and_keeps_per_symbol_rows():
    detail = pd.DataFrame(
        [
            {
                "symbol": "512480.SH",
                "signal_type": "TOP",
                "signal": "T3",
                "horizon": 5,
                "hit": True,
                "forward_return": 0.02,
                "max_favorable": 0.03,
                "max_adverse": 0.01,
                "bars_to_extreme": 2,
            },
            {
                "symbol": "515880.SH",
                "signal_type": "TOP",
                "signal": "T3",
                "horizon": 5,
                "hit": False,
                "forward_return": -0.02,
                "max_favorable": 0.01,
                "max_adverse": 0.03,
                "bars_to_extreme": 4,
            },
        ]
    )

    overall = summarize_state_signals(detail)
    by_symbol = summarize_state_signals(detail, by_symbol=True)

    assert len(overall) == 1
    assert overall.iloc[0]["signal_count"] == 2
    assert overall.iloc[0]["hit_rate"] == 50.0
    assert set(by_symbol["symbol"]) == {"512480.SH", "515880.SH"}


def test_no_future_bars_is_skipped():
    daily = bars_from_close([10, 10, 10], start="2024-01-02")
    as_of = pd.Timestamp(daily["trade_date"].iloc[-1]) + pd.offsets.Hour(15)
    states = _states(
        [
            {
                "symbol": "512480.SH",
                "timeframe": "1d",
                "as_of": as_of,
                "top_stage": "T1",
                "bottom_stage": None,
                "rebound_stage": None,
                "reversal_direction": None,
            }
        ]
    )
    detail, summary = evaluate_state_signals(states, daily, horizons=(5,))
    assert detail.empty
    assert summary.empty
