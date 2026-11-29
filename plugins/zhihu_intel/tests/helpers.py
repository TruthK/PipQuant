from __future__ import annotations

from datetime import datetime
from pathlib import Path

import yaml
from zhihu_intel.domain import RawContent
from zhihu_intel.settings import ZhihuIntelSettings, load_settings

CREATORS = [
    {"id": "alpha", "name": "作者甲", "url": "https://www.zhihu.com/people/alpha"},
    {"id": "beta", "name": "作者乙", "url": "https://www.zhihu.com/people/beta"},
]


def write_plugin_config(
    tmp_path: Path,
    mode: str = "no-crawl",
    creators: list[dict] | None = None,
    overrides: dict | None = None,
) -> Path:
    config_dir = tmp_path / "config"
    config_dir.mkdir(parents=True, exist_ok=True)
    data = {
        "creators": creators or CREATORS,
        "time_window": {"anchor_time": "14:30"},
        "crawl": {
            "media_crawler_dir": str(tmp_path / "MediaCrawler"),
            "python": str(tmp_path / "MediaCrawler/.venv/bin/python"),
        },
        "pi": {
            "command": "pi",
            "provider": "deepseek",
            "model": "fake-model",
            "reasoning": "max",
            "timeout_seconds": 30,
            "skills_dir": str(tmp_path / "skills"),
            "api_key": "test-key",
        },
        "search": {
            "base_url": "https://example.invalid/v1/tools",
            "api_key": "test-key",
            "max_results": 5,
        },
        "paths": {
            "temp_dir": str(tmp_path / "work"),
            "report_dir": str(tmp_path / "reports"),
        },
        "delivery": {"email": False, "cleanup": True},
        "run": {"mode": mode},
    }
    for section, values in (overrides or {}).items():
        data.setdefault(section, {}).update(values)
    path = config_dir / "zhihu_intel.yaml"
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    return path


def load_test_settings(tmp_path: Path, **kwargs) -> ZhihuIntelSettings:
    return load_settings(write_plugin_config(tmp_path, **kwargs), repo_root=tmp_path)


def make_raw(
    content_id: str = "a1",
    creator_id: str = "alpha",
    creator_name: str = "作者甲",
    published: datetime = datetime(2026, 11, 14, 9, 0),
    body: str = "沪深300指数本周回落，市场成交额下降。作者认为政策预期是主要变量。",
    title: str = "测试回答",
    url: str = "https://www.zhihu.com/question/1/answer/1",
) -> RawContent:
    return RawContent(
        content_id=content_id,
        content_type="answer",
        creator_id=creator_id,
        creator_name=creator_name,
        title=title,
        summary="",
        body=body,
        published_at=published,
        url=url,
        source="test",
    )
