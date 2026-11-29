#!/usr/bin/env python3
"""DeepSeek Search/Fetch CLI for the zhihu-intel skill.

Reads the search endpoint and key from the plugin YAML.  The API key never
comes from the environment.  Prints the API's JSON response to stdout and
exits non-zero on any error.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

import yaml


def _request(config_path: Path, endpoint: str, payload: dict) -> dict:
    raw = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    search = raw.get("search") if isinstance(raw, dict) else None
    if not isinstance(search, dict):
        raise TypeError("配置缺少 search 段")
    base_url = str(search.get("base_url") or "").rstrip("/")
    api_key = str(search.get("api_key") or "")
    if not base_url or not api_key:
        raise ValueError("search.base_url 或 search.api_key 为空")
    request = urllib.request.Request(
        f"{base_url}/{endpoint}",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    timeout = float(search.get("timeout_seconds", 30))
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8", "replace"))


def main() -> int:
    parser = argparse.ArgumentParser(description="DeepSeek Search/Fetch")
    parser.add_argument("--config", required=True, type=Path)
    sub = parser.add_subparsers(dest="command", required=True)

    search = sub.add_parser("search", help="搜索网页")
    search.add_argument("query")
    search.add_argument("--count", type=int, default=5)
    search.add_argument("--need-content", action="store_true")
    search.add_argument("--ori-question", default=None)
    search.add_argument("--localization", default=None)

    fetch = sub.add_parser("fetch", help="读取网页正文")
    fetch.add_argument("url")

    args = parser.parse_args()
    if args.command == "search":
        payload = {
            "query": args.query,
            "count": args.count,
            "need_content": args.need_content,
        }
        if args.ori_question:
            payload["ori_question"] = args.ori_question
        if args.localization:
            payload["localization"] = args.localization
        endpoint = "search"
    else:
        payload = {"url": args.url}
        endpoint = "fetch"

    try:
        result = _request(args.config, endpoint, payload)
    except (OSError, TypeError, ValueError, urllib.error.URLError) as exc:
        print(f"DeepSeek {endpoint} 失败: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
