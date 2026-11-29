"""Five independent state classifiers.

Each function interprets the latest feature row and returns a stage plus the
evidence and risks behind it.  They are pure functions, not classes: the five
dimensions are one fixed domain algorithm, not five pluggable services.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..shared import AnalysisSettings
from .constants import (
    TREND_DOWN,
    TREND_RANGE,
    TREND_UNKNOWN,
    TREND_UP,
)


def classify_trend(features: pd.DataFrame) -> tuple[str, list[str], list[str]]:
    """Trend direction from price structure, MA direction, momentum and volume."""

    if features is None or features.empty:
        return TREND_UNKNOWN, ["没有可用数据"], ["数据不足，无法判断趋势"]
    last = features.iloc[-1]
    if pd.isna(last.get("sma20")):
        return TREND_UNKNOWN, ["均线数据不足"], ["数据不足，无法判断趋势"]

    close = float(last["close_adj"])
    sma20 = float(last["sma20"])
    sma60 = float(last["sma60"]) if pd.notna(last.get("sma60")) else np.nan
    has_long_average = pd.notna(sma60)
    score = 0
    positive_votes = 0
    negative_votes = 0
    evidence: list[str] = []
    risks: list[str] = []
    if not has_long_average:
        risks.append("MA60 尚未形成，趋势判断只使用 MA20 及以下周期")

    if close > sma20:
        score += 1
        positive_votes += 1
        evidence.append(f"收盘价 {close:.3f} 高于 MA20 {sma20:.3f}")
    else:
        score -= 1
        negative_votes += 1
        evidence.append(f"收盘价 {close:.3f} 低于 MA20 {sma20:.3f}")

    if has_long_average:
        if sma20 > sma60:
            score += 1
            positive_votes += 1
            evidence.append("MA20 高于 MA60")
        else:
            score -= 1
            negative_votes += 1
            evidence.append("MA20 低于 MA60")

    slope20 = float(last.get("sma20_slope", np.nan))
    slope60 = float(last.get("sma60_slope", np.nan)) if has_long_average else np.nan
    if pd.notna(slope20):
        if slope20 > 0.003:
            score += 1
            positive_votes += 1
            evidence.append(f"MA20 斜率向上 ({slope20:.2%}/5bar)")
        elif slope20 < -0.003:
            score -= 1
            negative_votes += 1
            evidence.append(f"MA20 斜率向下 ({slope20:.2%}/5bar)")
    if pd.notna(slope60):
        if slope60 > 0.003:
            score += 1
            positive_votes += 1
            evidence.append(f"MA60 斜率向上 ({slope60:.2%}/10bar)")
        elif slope60 < -0.003:
            score -= 1
            negative_votes += 1
            evidence.append(f"MA60 斜率向下 ({slope60:.2%}/10bar)")

    hist = float(last.get("macd_hist", np.nan))
    if pd.notna(hist):
        if hist > 0:
            score += 1
            positive_votes += 1
            evidence.append("MACD 柱为正")
        else:
            score -= 1
            negative_votes += 1
            evidence.append("MACD 柱为负")

    higher_high = bool(last.get("high20", np.nan) > last.get("high20_prev", np.nan))
    higher_low = bool(last.get("low20", np.nan) > last.get("low20_prev", np.nan))
    lower_high = bool(last.get("lower_high", False))
    lower_low = bool(last.get("low20", np.nan) < last.get("low20_prev", np.nan))
    if higher_high and higher_low:
        score += 1
        positive_votes += 1
        evidence.append("20 日高低点结构抬高")
    elif lower_high and lower_low:
        score -= 1
        negative_votes += 1
        evidence.append("20 日高低点结构降低")
    else:
        evidence.append("20 日高低点结构不明确")

    if positive_votes >= 3 and negative_votes >= 3 and abs(score) <= 1:
        trend = TREND_UNKNOWN
        evidence.append("多空证据数量接近且方向冲突")
        risks.append("趋势证据明显冲突，输出状态不明")
    elif score >= 2:
        trend = TREND_UP
    elif score <= -2:
        trend = TREND_DOWN
    else:
        trend = TREND_RANGE

    rsi = float(last.get("rsi14", np.nan))
    if trend == TREND_UP and pd.notna(hist) and hist < 0:
        risks.append("趋势向上但 MACD 动量为负，趋势强度存疑")
    if trend == TREND_DOWN and pd.notna(rsi) and rsi < 25:
        risks.append("下跌趋势中 RSI 已进入超卖区，可能出现技术性反弹")
    return trend, evidence, risks


def _bars_since_extreme(series: pd.Series, window: int, mode: str) -> int | None:
    values = pd.to_numeric(series.iloc[-window:], errors="coerce").to_numpy()
    if len(values) == 0 or np.all(np.isnan(values)):
        return None
    index = int(np.nanargmax(values) if mode == "max" else np.nanargmin(values))
    return len(values) - 1 - index


def prior_context(
    features: pd.DataFrame, trend: str, settings: AnalysisSettings
) -> tuple[bool, bool, bool, int | None, int | None]:
    """Return (prior_up, prior_down, bottom_context, bars_since_high, bars_since_low).

    The long (up to 120-bar) lookback prevents a long, uninterrupted decline
    from being permanently labelled as a fresh top, and prevents a long
    uptrend from being labelled as a fresh bottom.  The 60-day drawdown is
    still used for severity; the 120-day drawdown identifies whether a real
    prior move exists.
    """

    last = features.iloc[-1]
    close = float(last["close_adj"])
    sma20 = float(last["sma20"]) if pd.notna(last.get("sma20")) else np.nan
    sma60 = float(last["sma60"]) if pd.notna(last.get("sma60")) else np.nan
    dd120 = float(last.get("drawdown120", np.nan))
    lookback = min(len(features), 120)
    bars_since_high = _bars_since_extreme(features["close_adj"], lookback, "max")
    bars_since_low = _bars_since_extreme(features["close_adj"], lookback, "min")

    prior_up = trend == TREND_UP or (
        bars_since_high is not None
        and bars_since_high <= 90
        and pd.notna(dd120)
        and dd120 >= -0.35
    )
    bottom_context = trend == TREND_DOWN or (
        bars_since_low is not None
        and bars_since_low <= 90
        and pd.notna(dd120)
        and dd120 <= -settings.bottom_gate_drawdown
    )
    near_long_average = (
        pd.notna(sma20) and pd.notna(sma60) and (sma20 < sma60 * 1.02 or close < sma60)
    )
    prior_down = bottom_context and (trend == TREND_DOWN or near_long_average)
    return prior_up, prior_down, bottom_context, bars_since_high, bars_since_low


def classify_top(
    features: pd.DataFrame,
    trend: str,
    prior_up: bool,
    settings: AnalysisSettings,
    bars_since_high: int | None = None,
) -> tuple[str | None, list[str], list[str]]:
    """Classify T1-T4. Requires ``prior_up``; returns a stage, evidence, risks."""

    if not prior_up or features.empty:
        return None, [], []
    last = features.iloc[-1]
    close = float(last["close_adj"])
    dd = float(last.get("drawdown60", np.nan))
    if pd.isna(dd):
        return None, [], []
    rsi = float(last.get("rsi14", np.nan))
    rsi_prev = float(last.get("rsi_prev", np.nan))
    volume_ratio = float(last.get("volume_ratio", np.nan))
    ret5 = float(last.get("ret5", np.nan))
    sma20 = float(last.get("sma20", np.nan))
    sma60 = float(last.get("sma60", np.nan))
    slope20 = float(last.get("sma20_slope", np.nan))

    rsi_falling = pd.notna(rsi) and pd.notna(rsi_prev) and rsi < rsi_prev - 3
    volume_divergence = (
        pd.notna(volume_ratio) and volume_ratio > 1.2 and pd.notna(ret5) and ret5 < 0.01
    )
    ma20_flat = pd.notna(slope20) and abs(slope20) < 0.01
    lower_high = bool(last.get("lower_high", False))
    risks = ["顶部是逐步形成的过程，预警不等于最终高点"]
    evidence: list[str] = []

    if (
        trend == TREND_DOWN
        and bars_since_high is not None
        and bars_since_high <= 60
        and dd <= -settings.top_done_drawdown
        and pd.notna(sma60)
        and close < sma60
        and lower_high
    ):
        evidence.append(f"自 60 日高点回撤 {dd:.1%}，已跌破 MA60，高点降低")
        return "T4", evidence, risks + ["T4 表示顶部阶段基本完成，不代表未来不会反弹"]
    if (
        bars_since_high is not None
        and bars_since_high <= 90
        and dd <= -settings.top_confirm_drawdown
        and pd.notna(sma20)
        and close < sma20
        and pd.notna(slope20)
        and slope20 < 0
        and lower_high
    ):
        evidence.append(f"回撤 {dd:.1%}，跌破 MA20 且 MA20 向下，反弹未能突破前高")
        return "T3", evidence, risks
    if (
        -settings.top_confirm_drawdown < dd <= -settings.top_watch_drawdown
        and ma20_flat
        and (
            lower_high
            or bool(last.get("high20", np.nan) < last.get("high20_prev", np.nan))
        )
        and (
            (pd.notna(volume_ratio) and volume_ratio > 1.0)
            or (
                pd.notna(last.get("volume_expansion", np.nan))
                and last["volume_expansion"] > 1.1
            )
            or volume_divergence
        )
    ):
        evidence.append(f"高位回撤 {dd:.1%}，MA20 走平，冲高失败且量能异常")
        return "T2", evidence, risks + ["若放量突破前高，顶部形成判断失效"]
    if dd > -settings.top_watch_drawdown and (rsi_falling or volume_divergence):
        detail = "RSI 回落" if rsi_falling else "高位放量滞涨"
        evidence.append(f"价格仍接近高位，但{detail}，上涨动能减弱")
        return "T1", evidence, risks
    return None, [], []


def classify_bottom(
    features: pd.DataFrame,
    trend: str,
    prior_down: bool,
    bottom_context: bool,
    settings: AnalysisSettings,
    bars_since_low: int | None = None,
) -> tuple[str | None, list[str], list[str]]:
    """Classify B1-B5. B5 can complete when a recent low is followed by an uptrend."""

    b5_context = (
        trend == TREND_UP and bars_since_low is not None and bars_since_low <= 60
    )
    if features.empty or (not prior_down and not b5_context):
        return None, [], []
    last = features.iloc[-1]
    close = float(last["close_adj"])
    rsi = float(last.get("rsi14", np.nan))
    rsi_prev = float(last.get("rsi_prev", np.nan))
    sma20 = float(last.get("sma20", np.nan))
    sma60 = float(last.get("sma60", np.nan))
    low20 = float(last.get("low20", np.nan))
    low20_prev = float(last.get("low20_prev", np.nan))
    volume_ratio = float(last.get("volume_ratio", np.nan))
    atr_pct = float(last.get("atr_pct", np.nan))
    atr_pct_sma20 = float(last.get("atr_pct_sma20", np.nan))
    ret1 = float(last.get("ret1", np.nan))
    range20 = float(last.get("range20", np.nan))
    lower_low = pd.notna(low20) and pd.notna(low20_prev) and low20 < low20_prev * 0.98
    higher_low = pd.notna(low20) and pd.notna(low20_prev) and low20 > low20_prev

    evidence: list[str] = []
    risks = ["底部构筑必须区分真实底部与下跌中继", "单日反弹不等于底部确认"]
    panic = (
        (pd.notna(ret1) and ret1 < -0.03)
        or (pd.notna(volume_ratio) and volume_ratio > settings.volume_spike)
    ) and (
        (pd.notna(rsi) and rsi < 25)
        or (
            pd.notna(atr_pct)
            and pd.notna(atr_pct_sma20)
            and atr_pct > atr_pct_sma20 * 1.5
        )
    )
    low_stable = (
        pd.notna(low20)
        and pd.notna(low20_prev)
        and low20 >= low20_prev * 0.98
        and pd.notna(range20)
        and range20 < 0.12
    )

    if (
        (b5_context or bottom_context)
        and trend == TREND_UP
        and higher_low
        and pd.notna(sma60)
        and close > sma60
        and pd.notna(sma20)
        and sma20 > sma60
    ):
        evidence.append("低点抬高，价格与均线结构已修复，离开底部区域")
        return "B5", evidence, risks + ["B5 不等于向上反转已完全确认"]
    if not prior_down:
        return None, [], []
    if (
        pd.notna(sma20)
        and close > sma20
        and higher_low
        and (
            (pd.notna(volume_ratio) and volume_ratio > 1.0)
            or (
                pd.notna(last.get("volume_expansion", np.nan))
                and last["volume_expansion"] > 1.1
            )
        )
        and pd.notna(rsi)
        and rsi > 50
    ):
        evidence.append("低点抬高，站上 MA20，反弹获得量能配合")
        return "B4", evidence, risks
    if (
        low_stable
        and pd.notna(rsi)
        and rsi > 30
        and pd.notna(rsi_prev)
        and rsi >= rsi_prev
        and pd.notna(volume_ratio)
        and volume_ratio < 1.1
        and close > low20 * 1.01
    ):
        evidence.append("低点不再持续下移，波动区间收窄，缩量企稳")
        return "B3", evidence, risks
    if panic:
        evidence.append("放量急跌/波动率异常，RSI 进入极端区域，存在恐慌释放特征")
        return "B2", evidence, risks + ["恐慌释放不能直接认定为最终底部"]
    if (
        pd.notna(rsi)
        and rsi < settings.rsi_oversold
        and pd.notna(sma60)
        and close < sma60 * (1 - 0.08)
    ):
        evidence.append(f"RSI {rsi:.1f} 进入超卖区，价格明显偏离 MA60")
        return "B1", evidence, risks
    if lower_low:
        risks.append("低点仍在下移，尚未出现止跌结构")
    return None, [], risks


def _recent_rally_failed(features: pd.DataFrame) -> bool:
    if len(features) < 12:
        return False
    window = features.iloc[-25:]
    lows = pd.to_numeric(window["low_adj"], errors="coerce").to_numpy()
    highs = pd.to_numeric(window["high_adj"], errors="coerce").to_numpy()
    closes = pd.to_numeric(window["close_adj"], errors="coerce").to_numpy()
    if len(lows) < 12 or np.all(np.isnan(lows)):
        return False
    prior_lows = lows[:-5]
    index = int(np.nanargmin(prior_lows))
    prior_low = prior_lows[index]
    post_high = np.nanmax(highs[index + 1 :]) if index + 1 < len(highs) else prior_low
    rallied = post_high / prior_low - 1 >= 0.03
    return bool(rallied and closes[-1] <= prior_low * 1.005)


def _recent_decline_failed(features: pd.DataFrame) -> bool:
    if len(features) < 12:
        return False
    window = features.iloc[-25:]
    highs = pd.to_numeric(window["high_adj"], errors="coerce").to_numpy()
    lows = pd.to_numeric(window["low_adj"], errors="coerce").to_numpy()
    closes = pd.to_numeric(window["close_adj"], errors="coerce").to_numpy()
    if len(highs) < 12 or np.all(np.isnan(highs)):
        return False
    prior_highs = highs[:-5]
    index = int(np.nanargmax(prior_highs))
    prior_high = prior_highs[index]
    post_low = np.nanmin(lows[index + 1 :]) if index + 1 < len(lows) else prior_high
    declined = 1 - post_low / prior_high >= 0.03
    return bool(declined and closes[-1] >= prior_high * 0.995)


def classify_rebound(
    features: pd.DataFrame,
    trend: str,
    prior_down: bool,
    prior_up: bool,
    settings: AnalysisSettings,
) -> tuple[str | None, list[str], list[str]]:
    """Classify R1-R6. Only counter-trend rebounds; an uptrend pullback is not R."""

    if features.empty:
        return None, [], []
    last = features.iloc[-1]
    ret5 = float(last.get("ret5", np.nan))
    if trend == TREND_UP or not prior_down:
        risks = []
        if prior_up and pd.notna(ret5) and ret5 < 0:
            risks.append("上涨趋势中的回调应视为趋势回撤与修复，不按反弹处理")
        return None, [], risks
    close = float(last["close_adj"])
    low20 = float(last.get("low20", np.nan))
    high20 = float(last.get("high20", np.nan))
    sma20 = float(last.get("sma20", np.nan))
    sma60 = float(last.get("sma60", np.nan))
    rsi = float(last.get("rsi14", np.nan))
    rsi_prev = float(last.get("rsi_prev", np.nan))
    volume_ratio = float(last.get("volume_ratio", np.nan))
    hist = float(last.get("macd_hist", np.nan))
    hist_prev = float(last.get("macd_hist_prev", np.nan))
    prev_close = float(last.get("prev_close", np.nan))
    sma5_slope = float(last.get("sma5_slope", np.nan))
    low5 = float(last.get("low5", np.nan))
    low10 = float(last.get("low10", np.nan))
    rally = close / low20 - 1 if pd.notna(low20) and low20 > 0 else np.nan
    risks = ["反弹不是趋势反转", "若跌破反弹起点，反弹失败"]

    evidence: list[str] = []
    if _recent_rally_failed(features) and pd.notna(sma20) and close < sma20:
        evidence.append("前期反弹后又跌破前低，反弹结构破坏")
        return "R6", evidence, risks + ["下跌趋势可能恢复"]
    near_resistance = (pd.notna(sma60) and close >= sma60 * 0.98) or (
        pd.notna(high20) and close >= high20 * 0.98
    )
    momentum_weakening = (
        pd.notna(hist) and pd.notna(hist_prev) and hist < hist_prev
    ) or (pd.notna(rsi) and pd.notna(rsi_prev) and rsi < rsi_prev)
    if (
        pd.notna(rally)
        and rally >= 0.03
        and near_resistance
        and momentum_weakening
        and pd.notna(volume_ratio)
        and volume_ratio > 1.0
    ):
        evidence.append("反弹接近压力区，量能放大但动量减弱")
        return "R5", evidence, risks
    if (
        pd.notna(rally)
        and rally >= 0.05
        and pd.notna(sma20)
        and close > sma20
        and pd.notna(low5)
        and pd.notna(low10)
        and low5 > low10
        and pd.notna(ret5)
        and ret5 > 0
    ):
        evidence.append("反弹持续，回调低点抬高，结构改善")
        return "R4", evidence, risks
    if (
        pd.notna(rally)
        and rally >= 0.03
        and pd.notna(sma20)
        and close > sma20
        and pd.notna(volume_ratio)
        and volume_ratio > 1.0
        and pd.notna(ret5)
        and ret5 > 0
    ):
        evidence.append("反弹突破短期压力，成交量配合")
        return "R3", evidence, risks
    if (
        pd.notna(rally)
        and rally >= settings.rebound_min_rally
        and pd.notna(prev_close)
        and close > prev_close
        and pd.notna(sma5_slope)
        and sma5_slope > 0
        and (
            (pd.notna(volume_ratio) and volume_ratio > 1.0)
            or (
                pd.notna(last.get("volume_expansion", np.nan))
                and last["volume_expansion"] > 1.1
            )
        )
    ):
        evidence.append("价格自低点回升，MA5 转向上，量能改善")
        return "R2", evidence, risks
    if (
        pd.notna(rsi)
        and rsi < 35
        and pd.notna(low20)
        and close >= low20 * 1.005
        and (
            (pd.notna(rsi_prev) and rsi > rsi_prev)
            or (pd.notna(volume_ratio) and volume_ratio < 0.8)
        )
    ):
        evidence.append("超跌后卖压衰竭，出现反弹候选")
        return "R1", evidence, risks
    return None, [], risks


def _reversal_level(count: int) -> str | None:
    if count >= 7:
        return "CONFIRMED"
    if count >= 5:
        return "EARLY_CONFIRMED"
    if count >= 3:
        return "CANDIDATE"
    if count >= 2:
        return "WATCH"
    return None


def classify_reversal(
    features: pd.DataFrame,
    trend: str,
    prior_up: bool,
    prior_down: bool,
    bars_since_high: int | None = None,
    bars_since_low: int | None = None,
) -> tuple[str | None, str | None, list[str], list[str]]:
    """Classify reversal direction and level; requires a prior opposite move."""

    if features.empty:
        return None, None, [], []
    last = features.iloc[-1]
    close = float(last["close_adj"])
    sma20 = float(last.get("sma20", np.nan))
    sma60 = float(last.get("sma60", np.nan))
    slope20 = float(last.get("sma20_slope", np.nan))
    hist = float(last.get("macd_hist", np.nan))
    volume_ratio = float(last.get("volume_ratio", np.nan))
    ret5 = float(last.get("ret5", np.nan))
    high20_prev = float(last.get("high20_prev", np.nan))
    low20_prev = float(last.get("low20_prev", np.nan))
    low20 = float(last.get("low20", np.nan))
    high20 = float(last.get("high20", np.nan))

    def up_checks() -> list[tuple[str, bool]]:
        return [
            (
                "低点抬高",
                pd.notna(low20) and pd.notna(low20_prev) and low20 > low20_prev,
            ),
            ("收盘价站上 MA20", pd.notna(sma20) and close > sma20),
            ("MA20 向上", pd.notna(slope20) and slope20 > 0.003),
            ("收盘价站上 MA60", pd.notna(sma60) and close > sma60),
            ("MACD 柱为正", pd.notna(hist) and hist > 0),
            (
                "上涨获量能配合",
                pd.notna(volume_ratio)
                and volume_ratio > 1.0
                and pd.notna(ret5)
                and ret5 > 0,
            ),
            ("突破前期区间高点", pd.notna(high20_prev) and close > high20_prev),
        ]

    def down_checks() -> list[tuple[str, bool]]:
        return [
            (
                "高点降低",
                pd.notna(high20) and pd.notna(high20_prev) and high20 < high20_prev,
            ),
            ("收盘价跌破 MA20", pd.notna(sma20) and close < sma20),
            ("MA20 向下", pd.notna(slope20) and slope20 < -0.003),
            ("收盘价跌破 MA60", pd.notna(sma60) and close < sma60),
            ("MACD 柱为负", pd.notna(hist) and hist < 0),
            (
                "下跌伴随量能",
                pd.notna(volume_ratio)
                and volume_ratio > 1.0
                and pd.notna(ret5)
                and ret5 < 0,
            ),
            ("跌破前期区间低点", pd.notna(low20_prev) and close < low20_prev),
        ]

    up_true = [name for name, ok in up_checks() if ok]
    down_true = [name for name, ok in down_checks() if ok]
    direction: str | None = None
    level: str | None = None
    evidence: list[str] = []

    # A reversal must have a real prior move in the opposite direction.  The
    # 120-bar lookback prevents a pure uptrend/downtrend from being labelled
    # as its own reversal.
    up_context = (
        bars_since_low is not None
        and bars_since_low <= 90
        and (prior_down or bars_since_low <= 60)
    )
    down_context = (
        bars_since_high is not None
        and bars_since_high <= 90
        and (prior_up or bars_since_high <= 60)
    )
    if up_context:
        if _recent_rally_failed(features) and trend != TREND_UP:
            direction, level = "UP", "FAILED"
            evidence.append("向上反转尝试后重新跌破前低，反转失败")
        elif len(up_true) >= 2:
            direction, level = "UP", _reversal_level(len(up_true))
            evidence = up_true
    if direction is None and down_context:
        if _recent_decline_failed(features) and trend != TREND_DOWN:
            direction, level = "DOWN", "FAILED"
            evidence.append("向下反转尝试后重新突破前高，反转失败")
        elif len(down_true) >= 2:
            direction, level = "DOWN", _reversal_level(len(down_true))
            evidence = down_true

    if level is None:
        return None, None, [], []
    risks = ["单一指标金叉或死叉不足以确认反转", "反转确认需要价格结构和多周期共同支持"]
    return direction, level, [f"反转证据: {name}" for name in evidence], risks
