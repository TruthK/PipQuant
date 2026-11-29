"""Crawler normalization and the handoff files consumed by Pi.

Python owns the time window, deduplication and the author manifest.  The Pi
skill receives two temporary files: ``contents.jsonl`` and ``manifest.json``.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from .domain import CONTENT_TYPE_ANSWER, Creator, RawContent, TimeWindow

SHANGHAI = ZoneInfo("Asia/Shanghai")
SOURCE_MEDIA_CRAWLER = "mediacrawler.zhihu"
CONTENTS_FILE = "contents.jsonl"
MANIFEST_FILE = "manifest.json"


def normalize_crawled_rows(
    rows: Iterable[Mapping],
    creators_by_id: Mapping[str, tuple[str, str]],
) -> tuple[list[RawContent], int]:
    """Translate crawler rows; rows missing required fields are dropped.

    ``creator_url_token`` is written by the vendored crawler patch and equals
    the configured creator id.  A missing URL is rejected because every brief
    item must be traceable to the original answer.
    """

    records: list[RawContent] = []
    skipped = 0
    for row in rows:
        if str(row.get("content_type") or "") != CONTENT_TYPE_ANSWER:
            skipped += 1
            continue
        content_id = str(row.get("content_id") or "").strip()
        created = row.get("created_time")
        url = str(row.get("content_url") or "").strip()
        if not content_id or not created or not url:
            skipped += 1
            continue
        try:
            published = _epoch_to_local(int(created))
        except (TypeError, ValueError, OSError):
            skipped += 1
            continue
        author = creators_by_id.get(str(row.get("creator_url_token") or ""))
        if author is None:
            skipped += 1
            continue
        body = str(row.get("content_text") or "")
        summary = str(row.get("desc") or "").strip()
        title = str(row.get("title") or "").strip() or summary or body[:40]
        records.append(
            RawContent(
                content_id=content_id,
                content_type=CONTENT_TYPE_ANSWER,
                creator_id=author[0],
                creator_name=author[1],
                title=title,
                summary=summary,
                body=body,
                published_at=published,
                url=url,
                source=SOURCE_MEDIA_CRAWLER,
            )
        )
    return records, skipped


def build_manifest(
    *,
    run_id: str,
    repo_root: Path,
    config_path: Path,
    window: TimeWindow,
    records: Sequence[RawContent],
    creators: Sequence[Creator],
    raw_rows: int,
    skipped: int,
    contents_path: Path,
) -> dict[str, object]:
    counts = Counter(record.creator_id for record in records)
    return {
        "run_id": run_id,
        "repo_root": str(repo_root),
        "config_path": str(config_path),
        "contents_path": str(contents_path),
        "window": {
            "start": _iso(window.start),
            "end": _iso(window.end),
        },
        "creators": [
            {"id": creator.id, "name": creator.name, "answer_count": counts[creator.id]}
            for creator in creators
        ],
        "stats": {
            "raw_rows": raw_rows,
            "valid_rows": len(records),
            "skipped": skipped,
        },
    }


def write_handoff(
    directory: Path, records: Sequence[RawContent], manifest: Mapping[str, object]
) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    contents_path = directory / CONTENTS_FILE
    with contents_path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(
                json.dumps(
                    {
                        "content_id": record.content_id,
                        "content_type": record.content_type,
                        "creator_id": record.creator_id,
                        "creator_name": record.creator_name,
                        "title": record.title,
                        "summary": record.summary,
                        "body": record.body,
                        "published_at": _iso(record.published_at),
                        "url": record.url,
                        "source": record.source,
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
    (directory / MANIFEST_FILE).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return contents_path


def read_handoff(path: Path) -> tuple[list[RawContent], dict]:
    """Read a handoff directory or a standalone JSONL file."""

    if path.is_dir():
        contents_path = path / CONTENTS_FILE
        manifest_path = path / MANIFEST_FILE
    else:
        contents_path = path
        manifest_path = path.with_name(MANIFEST_FILE)
    if not contents_path.is_file():
        raise FileNotFoundError(f"缺少交接文件: {contents_path}")
    manifest = {}
    if manifest_path.is_file():
        raw_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if isinstance(raw_manifest, dict):
            manifest = raw_manifest
    records: list[RawContent] = []
    with contents_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            record = _row_to_content(row)
            if record is not None:
                records.append(record)
    return records, manifest


def filter_window(
    records: Sequence[RawContent], window: TimeWindow
) -> list[RawContent]:
    return [record for record in records if window.contains(record.published_at)]


def dedupe(records: Sequence[RawContent]) -> list[RawContent]:
    """Keep the last occurrence of each (content_id, content_type)."""

    by_key: dict[tuple[str, str], RawContent] = {}
    for record in records:
        by_key[record.key] = record
    return list(by_key.values())


def _row_to_content(row: object) -> RawContent | None:
    if not isinstance(row, Mapping):
        return None
    content_id = str(row.get("content_id") or "").strip()
    content_type = str(row.get("content_type") or "").strip()
    creator_id = str(row.get("creator_id") or "").strip()
    creator_name = str(row.get("creator_name") or "").strip()
    published = row.get("published_at")
    url = str(row.get("url") or "").strip()
    if (
        not content_id
        or not content_type
        or not creator_id
        or not creator_name
        or not published
        or not url
    ):
        return None
    try:
        published_at = _parse_datetime(str(published))
    except ValueError:
        return None
    return RawContent(
        content_id=content_id,
        content_type=content_type,
        creator_id=creator_id,
        creator_name=creator_name,
        title=str(row.get("title") or ""),
        summary=str(row.get("summary") or ""),
        body=str(row.get("body") or ""),
        published_at=published_at,
        url=url,
        source=str(row.get("source") or "unknown"),
    )


def _epoch_to_local(seconds: int) -> datetime:
    if seconds <= 0:
        raise ValueError("发布时间必须为正的时间戳")
    return datetime.fromtimestamp(seconds, tz=SHANGHAI).replace(tzinfo=None)


def _parse_datetime(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(SHANGHAI).replace(tzinfo=None)
    return parsed


def _iso(value: datetime) -> str:
    aware = value if value.tzinfo is not None else value.replace(tzinfo=SHANGHAI)
    return aware.astimezone(SHANGHAI).isoformat()
