import json
from datetime import datetime

from helpers import make_raw
from zhihu_intel.content import (
    build_manifest,
    dedupe,
    filter_window,
    normalize_crawled_rows,
    read_handoff,
    write_handoff,
)
from zhihu_intel.domain import Creator, TimeWindow

URL = "https://www.zhihu.com/question/1/answer/1"


def test_normalize_skips_articles_missing_fields_and_unknown_authors():
    creators = {"alpha": ("alpha", "作者甲")}
    rows = [
        {
            "content_id": "a1",
            "content_type": "answer",
            "content_text": "沪深300 收盘",
            "title": "回答",
            "desc": "摘要",
            "created_time": 1763168400,
            "creator_url_token": "alpha",
            "content_url": URL,
        },
        {
            "content_id": "a2",
            "content_type": "article",
            "content_text": "文章",
            "created_time": 1763168400,
            "creator_url_token": "alpha",
            "content_url": URL,
        },
        {
            "content_id": "a3",
            "content_type": "answer",
            "content_text": "没有时间",
            "created_time": 0,
            "creator_url_token": "alpha",
            "content_url": URL,
        },
        {
            "content_id": "a4",
            "content_type": "answer",
            "content_text": "没有 URL",
            "created_time": 1763168400,
            "creator_url_token": "alpha",
        },
        {
            "content_id": "a5",
            "content_type": "answer",
            "content_text": "陌生作者",
            "created_time": 1763168400,
            "creator_url_token": "beta",
            "content_url": URL,
        },
    ]

    records, skipped = normalize_crawled_rows(rows, creators)

    assert skipped == 4
    assert len(records) == 1
    record = records[0]
    assert record.content_id == "a1"
    assert record.creator_name == "作者甲"
    assert record.published_at.year == 2025
    assert record.url == URL
    assert record.source == "mediacrawler.zhihu"


def test_normalize_does_not_attribute_by_internal_creator_hash():
    rows = [
        {
            "content_id": "a1",
            "content_type": "answer",
            "content_text": "正文",
            "created_time": 1763168400,
            "creator_hash": "fb1a70f32f6dd12f",
            "content_url": URL,
        }
    ]

    records, skipped = normalize_crawled_rows(rows, {"alpha": ("alpha", "作者甲")})

    assert records == []
    assert skipped == 1


def test_handoff_roundtrip_and_manifest_includes_zero_answer_authors(tmp_path):
    records = [
        make_raw(content_id="a1"),
        make_raw(content_id="a2", body="第二篇"),
    ]
    creators = (
        Creator("alpha", "作者甲", "https://www.zhihu.com/people/alpha"),
        Creator("beta", "作者乙", "https://www.zhihu.com/people/beta"),
    )
    window = TimeWindow(
        start=datetime(2026, 11, 13, 14, 30), end=datetime(2026, 11, 16, 10, 0)
    )
    manifest = build_manifest(
        run_id="run-1",
        repo_root=tmp_path,
        config_path=tmp_path / "config.yaml",
        window=window,
        records=records,
        creators=creators,
        raw_rows=3,
        skipped=1,
        contents_path=tmp_path / "contents.jsonl",
    )
    write_handoff(tmp_path, records, manifest)

    loaded, loaded_manifest = read_handoff(tmp_path)

    assert [record.content_id for record in loaded] == ["a1", "a2"]
    assert loaded[0].published_at == datetime(2026, 11, 14, 9, 0)
    assert loaded_manifest["creators"] == [
        {"id": "alpha", "name": "作者甲", "answer_count": 2},
        {"id": "beta", "name": "作者乙", "answer_count": 0},
    ]
    assert loaded_manifest["stats"] == {
        "raw_rows": 3,
        "valid_rows": 2,
        "skipped": 1,
    }
    first_line = (
        (tmp_path / "contents.jsonl").read_text(encoding="utf-8").splitlines()[0]
    )
    assert json.loads(first_line)["published_at"].endswith("+08:00")
    assert json.loads(first_line)["url"] == URL


def test_read_handoff_skips_invalid_json_and_missing_url(tmp_path):
    path = tmp_path / "contents.jsonl"
    path.write_text(
        "\n".join(
            [
                "{not json}",
                json.dumps(
                    {
                        "content_id": "a1",
                        "content_type": "answer",
                        "published_at": "2026-11-14T09:00:00+08:00",
                        "body": "正文",
                    }
                ),
                json.dumps(
                    {
                        "content_id": "a2",
                        "content_type": "answer",
                        "creator_id": "alpha",
                        "creator_name": "作者甲",
                        "published_at": "2026-11-14T09:00:00+08:00",
                        "body": "正文",
                        "url": URL,
                    }
                ),
            ]
        ),
        encoding="utf-8",
    )

    records, _manifest = read_handoff(path)

    assert [record.content_id for record in records] == ["a2"]


def test_dedupe_keeps_last_occurrence():
    first = make_raw(body="旧正文")
    last = make_raw(body="新正文")

    records = dedupe([first, last])

    assert len(records) == 1
    assert records[0].body == "新正文"


def test_filter_window_uses_publish_time_only():
    inside = make_raw(published=datetime(2026, 11, 14, 9, 0))
    outside = make_raw(content_id="a2", published=datetime(2026, 11, 12, 9, 0))
    window = TimeWindow(
        start=datetime(2026, 11, 13, 14, 30), end=datetime(2026, 11, 16, 10, 0)
    )

    assert filter_window([inside, outside], window) == [inside]
