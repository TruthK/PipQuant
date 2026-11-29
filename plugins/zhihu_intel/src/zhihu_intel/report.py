"""The four-section report contract and its file output."""

from __future__ import annotations

import re
from pathlib import Path

REQUIRED_SECTIONS = (
    "一、总体统计",
    "二、创作者逐人汇总",
    "三、主题分类与观点统计",
    "四、必要事实补充与信息缺口",
)

_HEADING = re.compile(r"^##\s+(.+?)\s*$", re.MULTILINE)


class ReportError(ValueError):
    """Raised when Pi did not return a valid four-section report."""


def extract_report(text: str) -> str:
    """Drop any narration before the report title."""

    stripped = text.strip()
    lines = stripped.splitlines()
    for index, line in enumerate(lines):
        if line.startswith("# "):
            return "\n".join(lines[index:]).strip() + "\n"
    raise ReportError("Pi 输出中没有找到 Markdown 标题")


def validate_report(report: str) -> list[str]:
    headings = [match.group(1).strip() for match in _HEADING.finditer(report)]
    if tuple(headings) == REQUIRED_SECTIONS:
        return []
    return [
        "简报标题必须严格为且仅为："
        + "、".join(REQUIRED_SECTIONS)
        + f"；实际为：{'、'.join(headings) or '无'}"
    ]


def save_report(report_dir: Path, run_id: str, report: str) -> Path:
    report_dir.mkdir(parents=True, exist_ok=True)
    path = report_dir / f"brief_{run_id}.md"
    path.write_text(report, encoding="utf-8")
    return path
