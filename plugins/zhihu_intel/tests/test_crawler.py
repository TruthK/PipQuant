from datetime import datetime
from pathlib import Path

from helpers import load_test_settings
from zhihu_intel.crawler import MediaCrawlerAdapter, quota_for
from zhihu_intel.domain import Creator, TimeWindow

REPO_ROOT = Path(__file__).resolve().parents[3]
URL = "https://www.zhihu.com/question/1/answer/1"


def test_quota_is_min_of_window_days_and_hard_cap():
    window = TimeWindow(
        start=datetime(2026, 11, 13, 14, 30), end=datetime(2026, 11, 16, 10, 0)
    )
    assert quota_for(window, daily_quota=3, hard_cap=10) == 10

    short = TimeWindow(
        start=datetime(2026, 11, 16, 14, 30), end=datetime(2026, 11, 16, 15, 0)
    )
    assert quota_for(short, daily_quota=3, hard_cap=10) == 3


def test_missing_media_crawler_returns_failed_outcome(tmp_path):
    settings = load_test_settings(tmp_path)
    adapter = MediaCrawlerAdapter(settings.crawl, tmp_path)
    creators = (Creator("alpha", "作者甲", "https://www.zhihu.com/people/alpha"),)

    outcome = adapter.crawl(creators, 3, "run-1")

    assert not outcome.ok
    assert "MediaCrawler 不存在" in outcome.error


def test_crawler_writes_and_normalizes_rows(tmp_path):
    crawler_dir = tmp_path / "MediaCrawler"
    (crawler_dir / ".venv/bin").mkdir(parents=True)
    (crawler_dir / "main.py").write_text("", encoding="utf-8")
    fake_python = crawler_dir / ".venv/bin/python"
    fake_python.write_text(
        """#!/usr/bin/env python3
import json, sys
from pathlib import Path
config = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
out = Path(config["output_dir"]) / "zhihu" / "jsonl"
out.mkdir(parents=True, exist_ok=True)
rows = [
    {"content_id": "a1", "content_type": "answer", "content_text": "正文",
     "created_time": 1763168400, "creator_url_token": "alpha", "content_url": "URL"},
    {"content_id": "a2", "content_type": "article", "content_text": "文章",
     "created_time": 1763168400, "creator_url_token": "alpha", "content_url": "URL"},
    {"content_id": "a3", "content_type": "answer", "content_text": "陌生",
     "created_time": 1763168400, "creator_url_token": "beta", "content_url": "URL"},
]
(out / "creator_contents_2026-11-14.jsonl").write_text(
    "\\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\\n",
    encoding="utf-8",
)
""".replace("URL", URL),
        encoding="utf-8",
    )
    fake_python.chmod(0o755)
    settings = load_test_settings(tmp_path)
    adapter = MediaCrawlerAdapter(settings.crawl, tmp_path)
    creators = (Creator("alpha", "作者甲", "https://www.zhihu.com/people/alpha"),)

    outcome = adapter.crawl(creators, 3, "run-1")

    assert outcome.ok
    assert outcome.raw_rows == 3
    assert len(outcome.records) == 1
    assert outcome.records[0].creator_id == "alpha"
    assert outcome.records[0].url == URL
    assert outcome.skipped == 2


def test_vendored_crawler_keeps_quota_and_comment_patches():
    """Guards the vendored patch against an accidental upstream overwrite."""

    client = REPO_ROOT / "third_party/MediaCrawler/media_platform/zhihu/client.py"
    core = REPO_ROOT / "third_party/MediaCrawler/media_platform/zhihu/core.py"
    config = REPO_ROOT / "third_party/MediaCrawler/config/base_config.py"
    args = REPO_ROOT / "third_party/MediaCrawler/cmd_arg/arg.py"
    model = REPO_ROOT / "third_party/MediaCrawler/model/m_zhihu.py"

    client_text = client.read_text(encoding="utf-8")
    core_text = core.read_text(encoding="utf-8")
    config_text = config.read_text(encoding="utf-8")
    args_text = args.read_text(encoding="utf-8")
    model_text = model.read_text(encoding="utf-8")

    assert "max_count" in client_text
    assert '"order_by": "created"' in client_text
    assert "_is_descending_by_created" in client_text
    assert "cannot guarantee the latest" in client_text
    assert "content.creator_url_token = url_token" in client_text
    assert "ZHIHU_CREATOR_MAX_ANSWERS" in core_text
    assert "if config.ENABLE_GET_COMMENTS:" in core_text
    assert "ZHIHU_CREATOR_MAX_ANSWERS" in config_text
    assert "creator_url_token" in model_text
    assert "config.ZHIHU_CREATOR_URL_LIST = [" in args_text
    assert (
        REPO_ROOT / "patches/third-party/MediaCrawler/0001-zhihu-creator-quota.patch"
    ).exists()
    assert (
        REPO_ROOT / "patches/third-party/MediaCrawler/0002-zhihu-creator-identity.patch"
    ).exists()

    launcher = REPO_ROOT / "plugins/zhihu_intel/src/zhihu_intel/crawler.py"
    launcher_text = launcher.read_text(encoding="utf-8")
    assert "crawler_bootstrap.py" in launcher_text
    assert "crawler_config.json" in launcher_text
    assert "os.environ" not in launcher_text
    bootstrap = REPO_ROOT / "plugins/zhihu_intel/src/zhihu_intel/crawler_bootstrap.py"
    bootstrap_text = bootstrap.read_text(encoding="utf-8")
    assert "apply_cdp_preflight" in bootstrap_text
    assert "os.environ" not in bootstrap_text
