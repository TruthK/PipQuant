"""Local HTML/CSV/JSON reports.

No frontend framework and no report database.  The analysis report is a set of
tables; the backtest report wraps AKQuant's metrics and trade records.  Reports
only display results; they never recompute a strategy.
"""

from __future__ import annotations

import html
import json
from collections.abc import Iterable, Mapping
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pandas as pd

from .analysis import TIMEFRAME_LABELS, AnalysisResult, StateResult
from .shared import now_local
from .storage import state_to_document

if TYPE_CHECKING:
    from .backtest import BacktestSummary


_STYLE = """
body { font-family: -apple-system, "Segoe UI", "Noto Sans CJK SC", sans-serif;
       margin: 2rem; color: #1f2933; background: #fafafa; }
h1 { border-bottom: 3px solid #2f5d8a; padding-bottom: .4rem; }
h2 { margin-top: 2rem; color: #2f5d8a; }
table { border-collapse: collapse; width: 100%; margin: .8rem 0 1.5rem;
        background: white; font-size: .92rem; }
th, td { border: 1px solid #d9e2ec; padding: .42rem .55rem; vertical-align: top; }
th { background: #eaf0f6; text-align: left; }
tr:nth-child(even) td { background: #f7f9fb; }
.muted { color: #627d98; }
.tag { display: inline-block; padding: .1rem .45rem; border-radius: .35rem;
       background: #e3eef9; margin-right: .25rem; }
.warn { background: #fff4e5; border-left: 4px solid #d97706; padding: .7rem; }
pre { white-space: pre-wrap; }
"""


def generate_analysis_report(
    results: Iterable[AnalysisResult],
    output_dir: str | Path,
    title: str = "A股全周期状态报告",
    generated_at: datetime | None = None,
) -> Path:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    results = list(results)
    generated_at = generated_at or now_local().to_pydatetime()
    stamp = generated_at.strftime("%Y-%m-%d_%H%M%S")

    rows: list[dict[str, Any]] = []
    for result in results:
        for state in result.states.values():
            rows.append(_state_row(result, state))
    frame = pd.DataFrame(rows)

    html_parts = [
        "<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'>",
        f"<title>{html.escape(title)}</title><style>{_STYLE}</style></head><body>",
        f"<h1>{html.escape(title)}</h1>",
        (
            f"<p class='muted'>生成时间 {generated_at:%Y-%m-%d %H:%M:%S}；"
            f"规则版本见各状态明细。</p>"
        ),
        "<h2>市场与标的概览</h2>",
        _summary_table(results),
        "<h2>量能与波动</h2>",
        _metrics_table(results),
        "<h2>多周期状态明细</h2>",
        frame.to_html(index=False, escape=True)
        if not frame.empty
        else "<p>无状态。</p>",
        "<h2>相对强弱</h2>",
        _relative_strength_table(results),
        "<h2>多周期关系与数据限制</h2>",
        _notes_section(results),
        "</body></html>",
    ]
    html_path = output_dir / f"analysis_{stamp}.html"
    html_path.write_text("\n".join(html_parts), encoding="utf-8")

    csv_path = output_dir / f"analysis_{stamp}.csv"
    frame.to_csv(csv_path, index=False)
    json_path = output_dir / f"analysis_{stamp}.json"
    payload = [
        {
            "symbol": result.symbol,
            "as_of": str(result.as_of),
            "market_width": result.market_width,
            "overnight_environment": result.overnight_environment,
            "relative_strength": result.relative_strength,
            "metrics": result.metrics,
            "notes": result.notes,
            "states": [state_to_document(state) for state in result.states.values()],
        }
        for result in results
    ]
    json_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    return html_path


def _state_row(result: AnalysisResult, state: StateResult) -> dict[str, Any]:
    return {
        "标的": result.symbol,
        "周期": TIMEFRAME_LABELS.get(state.timeframe, state.timeframe),
        "主状态": state.primary_state,
        "辅助状态": "、".join(state.auxiliary_states),
        "趋势": state.trend,
        "顶部": state.top_stage or "",
        "底部": state.bottom_stage or "",
        "反弹": state.rebound_stage or "",
        "反转方向": state.reversal_direction or "",
        "反转程度": state.reversal_level or "",
        "置信": state.confidence,
        "核心证据": "；".join(state.evidence),
        "风险因素": "；".join(state.risks),
        "状态变化": json.dumps(state.state_change, ensure_ascii=False, default=str),
        "数据点": state.data_points,
    }


def _summary_table(results: list[AnalysisResult]) -> str:
    rows = []
    for result in results:
        daily = result.states.get("1d")
        weekly = result.states.get("1w")
        monthly = result.states.get("1M")
        rows.append(
            {
                "标的": result.symbol,
                "月线": _state_brief(monthly),
                "周线": _state_brief(weekly),
                "日线": _state_brief(daily),
                "5分钟": _state_brief(result.states.get("5m")),
                "多周期关系": "；".join(result.notes) or "无明显冲突",
                "数据限制": (
                    f"市场宽度 {result.market_width}；隔夜环境 "
                    f"{result.overnight_environment}"
                ),
            }
        )
    return pd.DataFrame(rows).to_html(index=False, escape=True)


def _state_brief(state: StateResult | None) -> str:
    if state is None:
        return "无数据"
    parts = [state.trend]
    for value in (state.top_stage, state.bottom_stage, state.rebound_stage):
        if value:
            parts.append(value)
    if state.reversal_direction:
        parts.append(f"{state.reversal_direction}/{state.reversal_level}")
    return " ".join(parts)


def _metrics_table(results: list[AnalysisResult]) -> str:
    rows = []
    for result in results:
        if not result.metrics:
            continue
        row = {"标的": result.symbol}
        row.update(
            {
                "收盘": result.metrics.get("close_adj"),
                "成交量": result.metrics.get("volume"),
                "成交额": result.metrics.get("amount"),
                "量比": result.metrics.get("volume_ratio"),
                "额比": result.metrics.get("amount_ratio"),
                "ATR%": result.metrics.get("atr_pct"),
                "20日收益": result.metrics.get("ret20"),
            }
        )
        rows.append(row)
    if not rows:
        return "<p class='muted'>没有量能数据。</p>"
    return pd.DataFrame(rows).to_html(index=False, escape=True)


def _relative_strength_table(results: list[AnalysisResult]) -> str:
    rows = []
    for result in results:
        if not result.relative_strength:
            continue
        row = {"标的": result.symbol}
        row.update(
            {
                key: ("" if value is None else f"{value:+.2%}")
                for key, value in result.relative_strength.items()
            }
        )
        rows.append(row)
    if not rows:
        return "<p class='muted'>没有相对强弱数据。</p>"
    return pd.DataFrame(rows).to_html(index=False, escape=True)


def _notes_section(results: list[AnalysisResult]) -> str:
    parts = []
    for result in results:
        if result.notes:
            parts.append(
                f"<p><strong>{html.escape(result.symbol)}</strong>："
                + "；".join(html.escape(note) for note in result.notes)
                + "</p>"
            )
        if result.market_width != "AVAILABLE":
            parts.append(
                f"<p class='warn'>{html.escape(result.symbol)}：市场宽度数据不可用，"
                "整体市场判断置信度应相应降低，不能假装拥有全市场宽度。</p>"
            )
    return "\n".join(parts) or "<p class='muted'>无记录。</p>"


def generate_backtest_report(summary: BacktestSummary, output_dir: str | Path) -> Path:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    metadata = summary.metadata
    metrics = summary.metrics

    parts = [
        "<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'>",
        f"<title>回测报告 {html.escape(summary.symbol)}</title>",
        f"<style>{_STYLE}</style></head><body>",
        (
            f"<h1>回测报告：{html.escape(summary.symbol)} "
            f"({html.escape(summary.timeframe)})</h1>"
        ),
        f"<p class='muted'>区间 {summary.start} ~ {summary.end}</p>",
    ]
    if summary.warnings:
        parts.append(
            "<div class='warn'><strong>风险与限制</strong><ul>"
            + "".join(f"<li>{html.escape(item)}</li>" for item in summary.warnings)
            + "</ul></div>"
        )
    parts.append("<h2>运行配置</h2>")
    parts.append(_dict_table(metadata))
    parts.append("<h2>绩效指标</h2>")
    parts.append(_dict_table(metrics))
    parts.append("<h2>订单</h2>")
    parts.append(_frame_table(summary.orders))
    parts.append("<h2>成交</h2>")
    parts.append(_frame_table(summary.executions))
    parts.append("<h2>已平仓交易</h2>")
    parts.append(_frame_table(summary.trades))
    parts.append("<h2>状态分组表现</h2>")
    parts.append(_frame_table(summary.state_performance))
    parts.append("<h2>累计净值（最后 10 行）</h2>")
    parts.append(_frame_table(summary.equity_curve.tail(10)))
    parts.append("<h2>决策记录</h2>")
    parts.append(_frame_table(summary.decisions))
    parts.append("</body></html>")
    path = output_dir / "report.html"
    path.write_text("\n".join(parts), encoding="utf-8")
    return path


def _dict_table(values: Mapping[str, Any]) -> str:
    if not values:
        return "<p class='muted'>无数据。</p>"
    rows = []
    for key, value in values.items():
        rendered = (
            json.dumps(value, ensure_ascii=False, default=str)
            if isinstance(value, (dict, list))
            else str(value)
        )
        rows.append({"字段": key, "值": rendered})
    return pd.DataFrame(rows).to_html(index=False, escape=True)


def _frame_table(frame: pd.DataFrame | None) -> str:
    if frame is None or frame.empty:
        return "<p class='muted'>无数据。</p>"
    return frame.to_html(index=False, escape=True)
