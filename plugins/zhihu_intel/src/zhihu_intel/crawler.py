"""MediaCrawler assembly with the per-creator quota applied at request time.

The vendored MediaCrawler is invoked by the plugin; it is neither installed as
a package nor imported.  The quota is
``min(时间窗覆盖的日历日数 × 每日额度, 每位创作者硬上限)``.
"""

from __future__ import annotations

import json
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from .calendar_utils import calendar_days
from .content import normalize_crawled_rows
from .domain import Creator, RawContent, TimeWindow
from .settings import CrawlSettings


@dataclass(frozen=True, slots=True)
class CrawlOutcome:
    records: tuple[RawContent, ...] = ()
    raw_rows: int = 0
    skipped: int = 0
    error: str = ""

    @property
    def ok(self) -> bool:
        return not self.error


def quota_for(window: TimeWindow, daily_quota: int, hard_cap: int) -> int:
    return min(calendar_days(window) * daily_quota, hard_cap)


class MediaCrawlerAdapter:
    def __init__(self, settings: CrawlSettings, temp_dir: Path) -> None:
        self._settings = settings
        self._temp_dir = temp_dir

    def crawl(
        self, creators: Sequence[Creator], quota: int, run_id: str
    ) -> CrawlOutcome:
        crawler_dir = self._settings.media_crawler_dir
        if not (crawler_dir / "main.py").exists():
            return CrawlOutcome(error=f"MediaCrawler 不存在: {crawler_dir}")
        python = self._settings.python or (crawler_dir / ".venv/bin/python")
        if not python.exists():
            return CrawlOutcome(
                error=(
                    f"找不到抓取专用 Python: {python}。"
                    "请先运行 scripts/setup_zhihu_crawler.sh"
                ),
            )
        raw_root = self._temp_dir / run_id / "crawl"
        raw_root.mkdir(parents=True, exist_ok=True)
        config_path = raw_root / "crawler_config.json"
        config_path.write_text(
            json.dumps(
                {
                    "output_dir": str(raw_root),
                    "quota": quota,
                    "headless": self._settings.headless,
                    "login_type": self._settings.login_type,
                    "creator_ids": [creator.id for creator in creators],
                    "sleep_seconds": self._settings.sleep_seconds,
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        bootstrap = Path(__file__).with_name("crawler_bootstrap.py")
        try:
            completed = subprocess.run(
                [str(python), str(bootstrap), str(config_path)],
                cwd=str(crawler_dir),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self._settings.timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return CrawlOutcome(
                error=f"抓取超时（>{self._settings.timeout_seconds:.0f}s）",
            )
        except OSError as exc:
            return CrawlOutcome(error=f"无法启动 MediaCrawler: {exc}")
        if completed.returncode != 0:
            tail = (completed.stderr or completed.stdout or "").strip()[-2000:]
            return CrawlOutcome(
                error=f"MediaCrawler 退出码 {completed.returncode}: {tail}",
            )

        raw_files = sorted(
            raw_root.rglob("creator_contents_*.jsonl"),
            key=lambda path: path.stat().st_mtime,
        )
        if not raw_files:
            return CrawlOutcome(error=f"抓取完成但没有内容文件: {raw_root}")
        rows, invalid_rows = _read_rows(raw_files)
        raw_rows = len(rows) + invalid_rows
        creators_by_id = {
            creator.id: (creator.id, creator.name) for creator in creators
        }
        records, skipped = normalize_crawled_rows(rows, creators_by_id)
        skipped += invalid_rows
        if not records:
            return CrawlOutcome(
                raw_rows=raw_rows,
                skipped=skipped,
                error=f"抓取结果中没有可用回答（跳过 {skipped} 行）",
            )
        return CrawlOutcome(
            records=tuple(records),
            raw_rows=raw_rows,
            skipped=skipped,
        )


def _read_rows(paths: Sequence[Path]) -> tuple[list[dict], int]:
    rows: list[dict] = []
    invalid = 0
    for path in paths:
        with path.open("r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    value = json.loads(line)
                except json.JSONDecodeError:
                    invalid += 1
                    continue
                if isinstance(value, dict):
                    rows.append(value)
                else:
                    invalid += 1
    return rows, invalid
