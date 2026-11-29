"""Indicator calculation.

``calculate_features`` is the feature contract consumed by the classifiers.
It computes rolling values once and never looks forward.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .constants import ATR_PERIOD, RSI_PERIOD, SMA_LONG, SMA_SHORT


def calculate_features(bars: pd.DataFrame) -> pd.DataFrame:
    if bars is None or bars.empty:
        return bars.copy() if bars is not None else pd.DataFrame()
    frame = bars.copy().reset_index(drop=True)

    factor = pd.to_numeric(
        frame.get("adjustment_factor", pd.Series(1.0, index=frame.index)),
        errors="coerce",
    ).fillna(1.0)
    factor = factor.where(factor > 0, 1.0)
    for column in ("open", "high", "low", "close"):
        adjusted_column = f"{column}_adj"
        if adjusted_column in frame.columns:
            frame[adjusted_column] = pd.to_numeric(
                frame[adjusted_column], errors="coerce"
            )
        else:
            frame[adjusted_column] = (
                pd.to_numeric(frame[column], errors="coerce") * factor
            )

    close = frame["close_adj"]
    high = frame["high_adj"]
    low = frame["low_adj"]
    volume = pd.to_numeric(frame["volume"], errors="coerce")

    for window in (5, 10, SMA_SHORT, SMA_LONG):
        frame[f"sma{window}"] = close.rolling(window, min_periods=window).mean()
    frame["sma20_slope"] = frame["sma20"].pct_change(5, fill_method=None)
    frame["sma60_slope"] = frame["sma60"].pct_change(10, fill_method=None)
    frame["sma5_slope"] = frame["sma5"].pct_change(1, fill_method=None)

    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(
        alpha=1.0 / RSI_PERIOD,
        adjust=False,
        min_periods=RSI_PERIOD,
    ).mean()
    avg_loss = loss.ewm(
        alpha=1.0 / RSI_PERIOD,
        adjust=False,
        min_periods=RSI_PERIOD,
    ).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100.0 - 100.0 / (1.0 + rs)
    rsi = rsi.where(avg_loss != 0, 100.0)
    rsi = rsi.where(~((avg_gain == 0) & (avg_loss == 0)), 50.0)
    frame[f"rsi{RSI_PERIOD}"] = rsi
    frame["rsi_prev"] = rsi.shift(1)

    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    macd = ema12 - ema26
    signal = macd.ewm(span=9, adjust=False).mean()
    frame["macd"] = macd
    frame["macd_signal"] = signal
    frame["macd_hist"] = macd - signal
    frame["macd_hist_prev"] = frame["macd_hist"].shift(1)

    previous_close = close.shift(1)
    true_range = pd.concat(
        [
            high - low,
            (high - previous_close).abs(),
            (low - previous_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    frame["tr"] = true_range
    frame["atr14"] = true_range.ewm(
        alpha=1.0 / ATR_PERIOD,
        adjust=False,
        min_periods=ATR_PERIOD,
    ).mean()
    frame["atr_pct"] = frame["atr14"] / close
    frame["atr_pct_sma20"] = frame["atr_pct"].rolling(20, min_periods=20).mean()

    frame["volume_sma5"] = volume.rolling(5, min_periods=5).mean()
    frame["volume_sma20"] = volume.rolling(20, min_periods=20).mean()
    frame["volume_sma60"] = volume.rolling(60, min_periods=60).mean()
    frame["volume_ratio"] = volume / frame["volume_sma20"]
    frame["volume_expansion"] = frame["volume_sma5"] / frame["volume_sma60"]
    amount = pd.to_numeric(frame["amount"], errors="coerce")
    frame["amount_sma20"] = amount.rolling(20, min_periods=20).mean()
    frame["amount_ratio"] = amount / frame["amount_sma20"]

    frame["high5"] = high.rolling(5, min_periods=5).max()
    frame["high10"] = high.rolling(10, min_periods=10).max()
    frame["high20"] = high.rolling(20, min_periods=20).max()
    frame["low5"] = low.rolling(5, min_periods=5).min()
    frame["low10"] = low.rolling(10, min_periods=10).min()
    frame["low20"] = low.rolling(20, min_periods=20).min()
    frame["high60"] = high.rolling(60, min_periods=60).max()
    frame["low60"] = low.rolling(60, min_periods=60).min()
    frame["high120"] = high.rolling(120, min_periods=120).max()
    frame["low120"] = low.rolling(120, min_periods=120).min()
    frame["high20_prev"] = frame["high20"].shift(20)
    frame["low20_prev"] = frame["low20"].shift(20)
    frame["drawdown60"] = close / frame["high60"] - 1.0
    frame["drawdown120"] = close / frame["high120"] - 1.0
    frame["ret5"] = close.pct_change(5, fill_method=None)
    frame["ret20"] = close.pct_change(20, fill_method=None)
    frame["ret60"] = close.pct_change(60, fill_method=None)
    frame["prev_close"] = previous_close
    frame["ret1"] = close.pct_change(1, fill_method=None)
    frame["up_day"] = (frame["ret1"] > 0).astype(int)
    frame["up_days5"] = frame["up_day"].rolling(5, min_periods=5).sum()
    frame["range20"] = (frame["high20"] - frame["low20"]) / close
    frame["higher_low"] = frame["low20"] > frame["low20_prev"]
    frame["lower_high"] = frame["high20"] < frame["high20_prev"]
    return frame
