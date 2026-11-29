from argparse import Namespace
from datetime import datetime

import pytest
from helpers import load_test_settings, make_raw, write_plugin_config
from zhihu_intel import cli
from zhihu_intel.content import build_manifest, write_handoff
from zhihu_intel.crawler import CrawlOutcome
from zhihu_intel.domain import TimeWindow

SECTIONS = (
    "一、总体统计",
    "二、创作者逐人汇总",
    "三、主题分类与观点统计",
    "四、必要事实补充与信息缺口",
)
REPORT = "# 知乎财经创作者观点简报｜2026-11-23\n\n" + "\n\n".join(
    f"## {heading}\n\n内容。" for heading in SECTIONS
)


def _args(tmp_path, **overrides) -> Namespace:
    values = {
        "config": str(write_plugin_config(tmp_path)),
        "repo_root": str(tmp_path),
        "mode": "full",
        "input": None,
        "no_email": True,
        "no_cleanup": True,
        "print_brief": False,
    }
    values.update(overrides)
    return Namespace(**values)


def test_inspect_reads_handoff_directory(tmp_path, capsys):
    settings = load_test_settings(tmp_path, mode="inspect")
    records = [make_raw()]
    window = TimeWindow(
        start=datetime(2026, 11, 13, 14, 30),
        end=datetime(2026, 11, 16, 10, 0),
    )
    manifest = build_manifest(
        run_id="run-1",
        repo_root=tmp_path,
        config_path=tmp_path / "config.yaml",
        window=window,
        records=records,
        creators=settings.creators,
        raw_rows=1,
        skipped=0,
        contents_path=tmp_path / "contents.jsonl",
    )
    write_handoff(tmp_path / "handoff", records, manifest)

    code = cli._run_inspect(settings, _args(tmp_path, input=str(tmp_path / "handoff")))

    assert code == 0
    out = capsys.readouterr().out
    assert "交接目录" in out
    assert "作者甲: 1" in out


def test_no_crawl_requires_input(tmp_path):
    settings = load_test_settings(tmp_path, mode="no-crawl")

    with pytest.raises(cli.RunError, match="--input"):
        cli._run_no_crawl(settings, _args(tmp_path, mode="no-crawl"))


def test_full_run_writes_report_and_keeps_temp_when_requested(tmp_path, monkeypatch):
    settings = load_test_settings(tmp_path, mode="full")
    now = datetime(2026, 11, 23, 9, 0)
    record = make_raw(published=datetime(2026, 11, 23, 8, 0))

    class FakeCrawler:
        def __init__(self, *args, **kwargs):
            pass

        def crawl(self, creators, quota, run_id):
            return CrawlOutcome(records=(record,), raw_rows=1, skipped=0)

    def fake_pi(settings, *, repo_root, manifest_path, contents_path):
        assert manifest_path.is_file()
        assert contents_path.is_file()
        return REPORT

    monkeypatch.setattr(cli, "load_settings", lambda *args, **kwargs: settings)
    monkeypatch.setattr(cli, "default_now", lambda: now)
    monkeypatch.setattr(cli, "MediaCrawlerAdapter", FakeCrawler)
    monkeypatch.setattr(cli, "run_pi", fake_pi)

    assert cli.run(_args(tmp_path)) == 0
    reports = list((tmp_path / "reports").glob("brief_*.md"))
    assert len(reports) == 1
    assert reports[0].read_text(encoding="utf-8") == REPORT
    assert list((tmp_path / "work").iterdir())


def test_full_run_fails_when_crawl_fails(tmp_path, monkeypatch, capsys):
    settings = load_test_settings(tmp_path, mode="full")

    class FakeCrawler:
        def __init__(self, *args, **kwargs):
            pass

        def crawl(self, creators, quota, run_id):
            return CrawlOutcome(error="登录失效")

    monkeypatch.setattr(cli, "load_settings", lambda *args, **kwargs: settings)
    monkeypatch.setattr(cli, "default_now", lambda: datetime(2026, 11, 23, 9, 0))
    monkeypatch.setattr(cli, "MediaCrawlerAdapter", FakeCrawler)

    assert cli.run(_args(tmp_path)) == 1
    assert "抓取失败" in capsys.readouterr().err


def test_config_error_returns_two(tmp_path, capsys):
    args = _args(tmp_path, config=str(tmp_path / "missing.yaml"))

    assert cli.run(args) == 2
    assert "配置错误" in capsys.readouterr().err
