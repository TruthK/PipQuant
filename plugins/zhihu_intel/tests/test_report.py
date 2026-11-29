import pytest
from zhihu_intel.report import (
    REQUIRED_SECTIONS,
    ReportError,
    extract_report,
    save_report,
    validate_report,
)


def _report() -> str:
    sections = "\n\n".join(f"## {heading}\n\n内容。" for heading in REQUIRED_SECTIONS)
    return f"# 知乎财经创作者观点简报｜2026-11-23\n\n{sections}\n"


def test_extract_report_drops_narration():
    text = "先说明一下过程。\n\n" + _report()

    assert extract_report(text).startswith("# 知乎财经创作者观点简报")


def test_extract_report_requires_a_title():
    with pytest.raises(ReportError):
        extract_report("## 一、总体统计\n")


def test_validate_report_accepts_exact_four_sections():
    assert validate_report(_report()) == []


def test_validate_report_rejects_missing_extra_or_reordered_sections():
    missing = _report().replace(f"## {REQUIRED_SECTIONS[-1]}", "## 五、多出来的")
    assert validate_report(missing)

    extra = _report() + "\n## 五、风险提示\n"
    assert validate_report(extra)

    reordered = _report().replace(f"## {REQUIRED_SECTIONS[0]}", "## 临时标题", 1)
    assert validate_report(reordered)


def test_save_report_writes_named_file(tmp_path):
    path = save_report(tmp_path, "run-1", _report())

    assert path == tmp_path / "brief_run-1.md"
    assert path.read_text(encoding="utf-8").startswith("# 知乎财经创作者观点简报")
