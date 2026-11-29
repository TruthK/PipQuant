"""CLI adapter for ``ashare zhihu-intel``.

The core CLI discovers this module through the ``ashare.plugins`` entry-point
group and lets it register one subcommand.  The plugin loads its own config
and never reads the core market configuration.
"""

from __future__ import annotations

import argparse
import logging
import secrets
import sys
from collections import Counter
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from .agent import AgentError, run_pi
from .calendar_utils import time_window
from .content import (
    CONTENTS_FILE,
    MANIFEST_FILE,
    build_manifest,
    dedupe,
    filter_window,
    read_handoff,
    write_handoff,
)
from .crawler import MediaCrawlerAdapter, quota_for
from .delivery import DeliveryError, SmtpMailer, cleanup_dir, render_html
from .domain import TimeWindow
from .report import ReportError, save_report
from .settings import SettingsError, ZhihuIntelSettings, load_settings

logger = logging.getLogger("zhihu_intel")
SHANGHAI = ZoneInfo("Asia/Shanghai")

DEFAULT_CONFIG = Path("workspace/config/zhihu_intel.yaml")


class RunError(RuntimeError):
    """Raised when one run cannot produce a report."""


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser(
        "zhihu-intel", help="知乎市场情报：抓取、Pi 研究、四节简报"
    )
    parser.add_argument(
        "--config",
        default=str(DEFAULT_CONFIG),
        help=f"插件配置，默认 {DEFAULT_CONFIG}",
    )
    parser.add_argument("--repo-root", help="相对路径的解析根目录，默认当前目录")
    parser.add_argument(
        "--mode",
        choices=("full", "no-crawl", "inspect"),
        help="运行模式；默认取配置 run.mode",
    )
    parser.add_argument(
        "--input",
        help="no-crawl 或 inspect 使用的交接目录（含 contents.jsonl 和 manifest.json）",
    )
    parser.add_argument("--no-email", action="store_true", help="本次不发送邮件")
    parser.add_argument(
        "--no-cleanup", action="store_true", help="运行后不删除临时目录"
    )
    parser.add_argument(
        "--print-brief", action="store_true", help="把简报正文打印到标准输出"
    )
    parser.set_defaults(plugin_run=run)


def run(args) -> int:
    try:
        settings = load_settings(
            args.config, repo_root=args.repo_root, mode_override=args.mode
        )
    except SettingsError as exc:
        print(f"配置错误: {exc}", file=sys.stderr)
        return 2
    if args.no_email:
        settings = replace(settings, delivery=replace(settings.delivery, email=False))
    if args.no_cleanup:
        settings = replace(settings, delivery=replace(settings.delivery, cleanup=False))
    _setup_logging(settings.repo_root / "workspace" / "logs" / "zhihu_intel.log")

    try:
        if settings.mode == "inspect":
            return _run_inspect(settings, args)
        if settings.mode == "no-crawl":
            return _run_no_crawl(settings, args)
        return _run_full(settings, args)
    except (
        RunError,
        AgentError,
        ReportError,
        DeliveryError,
        OSError,
        ValueError,
    ) as exc:
        logger.exception("运行失败")
        print(f"错误: {exc}", file=sys.stderr)
        return 1


def default_now() -> datetime:
    return datetime.now(tz=SHANGHAI).replace(tzinfo=None)


def _run_full(settings: ZhihuIntelSettings, args) -> int:
    started = default_now()
    run_id = _run_id(started)
    window = time_window(started, settings.anchor_time)
    run_dir = settings.paths.temp_dir / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    try:
        adapter = MediaCrawlerAdapter(settings.crawl, settings.paths.temp_dir)
        outcome = adapter.crawl(
            settings.creators,
            quota_for(
                window,
                settings.crawl.daily_quota,
                settings.crawl.creator_hard_cap,
            ),
            run_id,
        )
        if not outcome.ok:
            raise RunError(f"抓取失败: {outcome.error}")

        records = dedupe(filter_window(outcome.records, window))
        if not records:
            raise RunError("时间窗内没有可用内容")

        manifest = build_manifest(
            run_id=run_id,
            repo_root=settings.repo_root,
            config_path=_config_path(settings, args.config),
            window=window,
            records=records,
            creators=settings.creators,
            raw_rows=outcome.raw_rows,
            skipped=outcome.skipped,
            contents_path=run_dir / CONTENTS_FILE,
        )
        write_handoff(run_dir, records, manifest)
        report_path = _generate_report(settings, run_id, run_dir)
        _deliver(settings, report_path, started)
        _print_summary(run_id, settings.mode, window, len(records), report_path)
        if args.print_brief:
            print(report_path.read_text(encoding="utf-8"))
        if settings.delivery.cleanup:
            cleanup_dir(run_dir)
        return 0
    except Exception:
        print(f"临时目录保留: {run_dir}", file=sys.stderr)
        raise


def _run_no_crawl(settings: ZhihuIntelSettings, args) -> int:
    input_dir = _input_dir(settings, args.input)
    records, manifest = read_handoff(input_dir)
    if not records:
        raise RunError(f"交接目录没有可用内容: {input_dir}")
    run_id = str(manifest.get("run_id") or _run_id(default_now()))
    report_path = _generate_report(settings, run_id, input_dir)
    _deliver(settings, report_path, default_now())
    _print_summary(
        run_id,
        settings.mode,
        _manifest_window(manifest),
        len(records),
        report_path,
    )
    if args.print_brief:
        print(report_path.read_text(encoding="utf-8"))
    return 0


def _run_inspect(settings: ZhihuIntelSettings, args) -> int:
    if args.input:
        input_dir = _input_dir(settings, args.input)
        records, manifest = read_handoff(input_dir)
        _print_inspect(records, manifest, input_dir)
        return 0

    started = default_now()
    window = time_window(started, settings.anchor_time)
    run_id = _run_id(started)
    run_dir = settings.paths.temp_dir / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    try:
        adapter = MediaCrawlerAdapter(settings.crawl, settings.paths.temp_dir)
        outcome = adapter.crawl(
            settings.creators,
            quota_for(
                window,
                settings.crawl.daily_quota,
                settings.crawl.creator_hard_cap,
            ),
            run_id,
        )
        if not outcome.ok:
            raise RunError(f"抓取失败: {outcome.error}")
        records = dedupe(filter_window(outcome.records, window))
        counts = Counter(record.creator_id for record in records)
        print(f"运行: {run_id} 模式: inspect")
        print(f"时间窗: {window.start:%Y-%m-%d %H:%M} ~ {window.end:%Y-%m-%d %H:%M}")
        print(
            f"抓取 {outcome.raw_rows} 行，标准化 {len(outcome.records)} 条，"
            f"时间窗内 {len(records)} 条"
        )
        for creator in settings.creators:
            print(f"- {creator.name}: {counts.get(creator.id, 0)}")
        return 0
    finally:
        if settings.delivery.cleanup:
            cleanup_dir(run_dir)


def _generate_report(
    settings: ZhihuIntelSettings, run_id: str, handoff_dir: Path
) -> Path:
    manifest_path = handoff_dir / MANIFEST_FILE
    contents_path = handoff_dir / CONTENTS_FILE
    if not manifest_path.is_file() or not contents_path.is_file():
        raise RunError(f"交接目录缺少 manifest.json 或 contents.jsonl: {handoff_dir}")
    report = run_pi(
        settings.pi,
        repo_root=settings.repo_root,
        manifest_path=manifest_path,
        contents_path=contents_path,
    )
    return save_report(settings.paths.report_dir, run_id, report)


def _deliver(
    settings: ZhihuIntelSettings, report_path: Path, started: datetime
) -> None:
    if not settings.delivery.email:
        return
    mailer = SmtpMailer.from_settings(settings.delivery.smtp)
    if mailer is None:
        raise RunError("邮件配置不完整，已保留简报")
    text = report_path.read_text(encoding="utf-8")
    try:
        mailer.send(
            f"知乎财经创作者观点简报 {started:%Y-%m-%d %H:%M}",
            text,
            render_html(text),
        )
    except DeliveryError as exc:
        raise RunError(f"{exc}；简报已保存: {report_path}") from exc


def _input_dir(settings: ZhihuIntelSettings, value: str | None) -> Path:
    if not value:
        raise RunError("该模式需要 --input 指定交接目录")
    path = Path(value)
    if not path.is_absolute():
        path = settings.repo_root / path
    return path.resolve()


def _config_path(settings: ZhihuIntelSettings, value: str) -> Path:
    path = Path(value)
    if not path.is_absolute():
        path = settings.repo_root / path
    return path.resolve()


def _manifest_window(manifest: dict) -> TimeWindow | None:
    window = manifest.get("window")
    if not isinstance(window, dict):
        return None
    return TimeWindow(
        start=datetime.fromisoformat(str(window.get("start"))).replace(tzinfo=None),
        end=datetime.fromisoformat(str(window.get("end"))).replace(tzinfo=None),
    )


def _print_inspect(records, manifest: dict, input_dir: Path) -> None:
    print(f"交接目录: {input_dir}")
    stats = manifest.get("stats") if isinstance(manifest, dict) else None
    if isinstance(stats, dict):
        print(
            f"原始 {stats.get('raw_rows', '?')} 条，"
            f"有效 {stats.get('valid_rows', len(records))} 条，"
            f"跳过 {stats.get('skipped', '?')} 条"
        )
    counts = Counter(record.creator_name for record in records)
    print(f"内容 {len(records)} 条")
    for name, count in counts.items():
        print(f"- {name}: {count}")
    for record in records[:5]:
        print(
            f"[{record.creator_name}] {record.published_at:%Y-%m-%d %H:%M} "
            f"{record.title}"
        )
        print(f"  {record.body[:200]}")


def _print_summary(
    run_id: str,
    mode: str,
    window: TimeWindow | None,
    content_count: int,
    report_path: Path,
) -> None:
    print(f"运行: {run_id} 模式: {mode} 状态: success")
    if window is not None:
        print(f"时间窗: {window.start:%Y-%m-%d %H:%M} ~ {window.end:%Y-%m-%d %H:%M}")
    print(f"内容 {content_count} 条")
    print(f"简报: {report_path}")


def _run_id(now: datetime) -> str:
    return f"{now:%Y%m%dT%H%M%S}-{secrets.token_hex(3)}"


def _setup_logging(path: Path) -> None:
    if logger.handlers:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    file_handler = logging.FileHandler(path, encoding="utf-8")
    file_handler.setFormatter(formatter)
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    logger.addHandler(stream_handler)


__all__ = ["DEFAULT_CONFIG", "RunError", "register", "run"]
