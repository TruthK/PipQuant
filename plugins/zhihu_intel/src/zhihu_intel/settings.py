"""Validated configuration for the Zhihu intelligence plugin.

One YAML file carries every runtime parameter, including the Pi model key and
the search key.  Relative paths resolve against the repository root.  The
plugin does not read environment variables or a second provider directory.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from .domain import Creator

VALID_MODES = {"full", "no-crawl", "inspect"}
VALID_LOGIN_TYPES = {"qrcode", "phone", "cookie"}


class SettingsError(ValueError):
    """Raised when the plugin configuration is missing, unknown or invalid."""


@dataclass(frozen=True, slots=True)
class CrawlSettings:
    daily_quota: int = 3
    creator_hard_cap: int = 10
    login_type: str = "qrcode"
    headless: bool = True
    media_crawler_dir: Path = Path("third_party/MediaCrawler")
    timeout_seconds: float = 1800.0
    sleep_seconds: float = 2.0
    python: Path | None = None


@dataclass(frozen=True, slots=True)
class PiSettings:
    command: str
    api_key: str
    provider: str = "deepseek"
    model: str = "deepseek-flash"
    reasoning: str = "max"
    timeout_seconds: float = 3600.0
    skills_dir: Path = Path("skills")


@dataclass(frozen=True, slots=True)
class SearchSettings:
    api_key: str
    base_url: str = "https://api.deepseek.com/v1/tools"
    max_results: int = 5
    timeout_seconds: float = 30.0


@dataclass(frozen=True, slots=True)
class PathSettings:
    temp_dir: Path = Path("workspace/tmp/zhihu_intel")
    report_dir: Path = Path("workspace/reports/zhihu")


@dataclass(frozen=True, slots=True)
class SmtpSettings:
    host: str = ""
    port: int = 465
    username: str = ""
    password: str = ""
    sender: str = ""
    recipients: tuple[str, ...] = ()

    def is_complete(self) -> bool:
        return bool(self.host and self.username and self.password and self.recipients)


@dataclass(frozen=True, slots=True)
class DeliverySettings:
    email: bool = False
    cleanup: bool = True
    smtp: SmtpSettings = field(default_factory=SmtpSettings)


@dataclass(frozen=True, slots=True)
class ZhihuIntelSettings:
    repo_root: Path
    creators: tuple[Creator, ...]
    anchor_time: str
    crawl: CrawlSettings
    pi: PiSettings
    search: SearchSettings
    paths: PathSettings
    delivery: DeliverySettings
    mode: str


def load_settings(
    path: str | Path,
    repo_root: str | Path | None = None,
    mode_override: str | None = None,
) -> ZhihuIntelSettings:
    config_path = Path(path)
    if not config_path.exists():
        raise SettingsError(f"缺少配置文件: {config_path}")
    raw = _read_yaml(config_path)
    root = Path(repo_root) if repo_root is not None else Path.cwd()
    root = root.resolve()

    _reject_unknown(
        raw,
        {
            "creators",
            "time_window",
            "crawl",
            "pi",
            "search",
            "paths",
            "delivery",
            "run",
        },
        "顶层",
    )

    creators = _parse_creators(raw.get("creators"))
    time_window = _mapping(raw.get("time_window"), "time_window")
    _reject_unknown(time_window, {"anchor_time"}, "time_window")
    anchor_time = str(time_window.get("anchor_time", "14:30"))
    _validate_hhmm(anchor_time, "time_window.anchor_time")

    crawl_raw = _mapping(raw.get("crawl"), "crawl")
    _reject_unknown(
        crawl_raw,
        {
            "daily_quota",
            "creator_hard_cap",
            "login_type",
            "headless",
            "media_crawler_dir",
            "timeout_seconds",
            "sleep_seconds",
            "python",
        },
        "crawl",
    )
    login_type = str(crawl_raw.get("login_type", "qrcode"))
    if login_type not in VALID_LOGIN_TYPES:
        raise SettingsError(
            f"crawl.login_type 必须是 {sorted(VALID_LOGIN_TYPES)}，收到 {login_type!r}"
        )
    crawl = CrawlSettings(
        daily_quota=_positive_int(crawl_raw.get("daily_quota", 3), "crawl.daily_quota"),
        creator_hard_cap=_positive_int(
            crawl_raw.get("creator_hard_cap", 10), "crawl.creator_hard_cap"
        ),
        login_type=login_type,
        headless=_bool(crawl_raw.get("headless", True), "crawl.headless"),
        media_crawler_dir=_path(
            root, crawl_raw.get("media_crawler_dir", "third_party/MediaCrawler")
        ),
        timeout_seconds=_positive_float(
            crawl_raw.get("timeout_seconds", 1800), "crawl.timeout_seconds"
        ),
        sleep_seconds=_positive_float(
            crawl_raw.get("sleep_seconds", 2.0), "crawl.sleep_seconds"
        ),
        python=(
            None
            if crawl_raw.get("python") in (None, "")
            else _path(root, crawl_raw.get("python"))
        ),
    )

    pi_raw = _mapping(raw.get("pi"), "pi")
    _reject_unknown(
        pi_raw,
        {
            "command",
            "provider",
            "model",
            "reasoning",
            "timeout_seconds",
            "skills_dir",
            "api_key",
        },
        "pi",
    )
    command = str(pi_raw.get("command", "pi")).strip()
    if not command:
        raise SettingsError("pi.command 不能为空")
    provider = str(pi_raw.get("provider", "deepseek")).strip()
    if not provider:
        raise SettingsError("pi.provider 不能为空")
    model = str(pi_raw.get("model", "deepseek-flash")).strip()
    if not model:
        raise SettingsError("pi.model 不能为空")
    reasoning = str(pi_raw.get("reasoning", "max")).strip().lower()
    if reasoning != "max":
        raise SettingsError(f"pi.reasoning 只允许 max，收到 {reasoning!r}")
    pi_key = str(pi_raw.get("api_key", "")).strip()
    if not pi_key:
        raise SettingsError("pi.api_key 不能为空")
    pi = PiSettings(
        command=command,
        api_key=pi_key,
        provider=provider,
        model=model,
        reasoning=reasoning,
        timeout_seconds=_positive_float(
            pi_raw.get("timeout_seconds", 3600), "pi.timeout_seconds"
        ),
        skills_dir=_path(root, pi_raw.get("skills_dir", "skills")),
    )

    search_raw = _mapping(raw.get("search"), "search")
    _reject_unknown(
        search_raw,
        {"base_url", "api_key", "max_results", "timeout_seconds"},
        "search",
    )
    search_base_url = str(
        search_raw.get("base_url", "https://api.deepseek.com/v1/tools")
    ).strip()
    if not search_base_url.startswith(("http://", "https://")):
        raise SettingsError("search.base_url 必须以 http(s):// 开头")
    search_key = str(search_raw.get("api_key", "")).strip()
    if not search_key:
        raise SettingsError("search.api_key 不能为空")
    max_results = _positive_int(search_raw.get("max_results", 5), "search.max_results")
    if max_results > 50:
        raise SettingsError("search.max_results 不能大于 50")
    search = SearchSettings(
        api_key=search_key,
        base_url=search_base_url,
        max_results=max_results,
        timeout_seconds=_positive_float(
            search_raw.get("timeout_seconds", 30), "search.timeout_seconds"
        ),
    )

    paths_raw = _mapping(raw.get("paths"), "paths")
    _reject_unknown(paths_raw, {"temp_dir", "report_dir"}, "paths")
    paths = PathSettings(
        temp_dir=_path(root, paths_raw.get("temp_dir", "workspace/tmp/zhihu_intel")),
        report_dir=_path(root, paths_raw.get("report_dir", "workspace/reports/zhihu")),
    )

    delivery_raw = _mapping(raw.get("delivery"), "delivery")
    _reject_unknown(delivery_raw, {"email", "cleanup", "smtp"}, "delivery")
    smtp_raw = _mapping(delivery_raw.get("smtp"), "delivery.smtp")
    _reject_unknown(
        smtp_raw,
        {"host", "port", "username", "password", "sender", "recipients"},
        "delivery.smtp",
    )
    recipients_raw = smtp_raw.get("recipients", [])
    if not isinstance(recipients_raw, list) or not all(
        isinstance(item, str) for item in recipients_raw
    ):
        raise SettingsError("delivery.smtp.recipients 必须是字符串数组")
    username = str(smtp_raw.get("username", "")).strip()
    smtp = SmtpSettings(
        host=str(smtp_raw.get("host", "")).strip(),
        port=_positive_int(smtp_raw.get("port", 465), "delivery.smtp.port"),
        username=username,
        password=str(smtp_raw.get("password", "")),
        sender=str(smtp_raw.get("sender", "")).strip() or username,
        recipients=tuple(item.strip() for item in recipients_raw if item.strip()),
    )
    delivery = DeliverySettings(
        email=_bool(delivery_raw.get("email", False), "delivery.email"),
        cleanup=_bool(delivery_raw.get("cleanup", True), "delivery.cleanup"),
        smtp=smtp,
    )

    run_raw = _mapping(raw.get("run"), "run")
    _reject_unknown(run_raw, {"mode"}, "run")
    mode = str(mode_override or run_raw.get("mode", "full"))
    if mode not in VALID_MODES:
        raise SettingsError(f"run.mode 必须是 {sorted(VALID_MODES)}，收到 {mode!r}")

    return ZhihuIntelSettings(
        repo_root=root,
        creators=creators,
        anchor_time=anchor_time,
        crawl=crawl,
        pi=pi,
        search=search,
        paths=paths,
        delivery=delivery,
        mode=mode,
    )


def _read_yaml(path: Path) -> dict[str, Any]:
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise SettingsError(f"YAML 解析失败: {path}: {exc}") from exc
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise SettingsError(f"配置文件顶层必须是映射: {path}")
    return raw


def _mapping(value: object, field_name: str) -> Mapping[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, Mapping):
        raise SettingsError(f"{field_name} 必须是映射")
    return value


def _reject_unknown(raw: Mapping[str, Any], allowed: set[str], field_name: str) -> None:
    unknown = sorted(set(raw) - allowed)
    if unknown:
        raise SettingsError(f"{field_name} 含未知配置项: {unknown}")


def _parse_creators(value: object) -> tuple[Creator, ...]:
    if not isinstance(value, list) or not value:
        raise SettingsError("creators 必须是非空列表")
    creators: list[Creator] = []
    seen_ids: set[str] = set()
    seen_names: set[str] = set()
    for index, item in enumerate(value):
        if not isinstance(item, Mapping):
            raise SettingsError(f"creators[{index}] 必须是映射")
        _reject_unknown(item, {"id", "name", "url"}, f"creators[{index}]")
        creator_id = str(item.get("id", "")).strip()
        if not creator_id:
            raise SettingsError(f"creators[{index}].id 不能为空")
        if creator_id in seen_ids:
            raise SettingsError(f"creators 中存在重复 id: {creator_id}")
        seen_ids.add(creator_id)
        name = str(item.get("name") or creator_id).strip()
        if name in seen_names:
            raise SettingsError(f"creators 中存在重复 name: {name}")
        seen_names.add(name)
        url = str(item.get("url", f"https://www.zhihu.com/people/{creator_id}"))
        if url.rstrip("/").split("/")[-1] != creator_id:
            raise SettingsError(
                f"creators[{index}].url 与 id 不一致: {url} vs {creator_id}"
            )
        creators.append(Creator(id=creator_id, name=name, url=url))
    return tuple(creators)


def _path(root: Path, value: object) -> Path:
    path = Path(str(value))
    return path if path.is_absolute() else (root / path).resolve()


def _positive_int(value: object, field_name: str) -> int:
    try:
        result = int(value)
    except (TypeError, ValueError) as exc:
        raise SettingsError(f"{field_name} 必须是整数") from exc
    if result < 1:
        raise SettingsError(f"{field_name} 必须大于 0")
    return result


def _positive_float(value: object, field_name: str) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise SettingsError(f"{field_name} 必须是数字") from exc
    if result <= 0:
        raise SettingsError(f"{field_name} 必须大于 0")
    return result


def _bool(value: object, field_name: str) -> bool:
    if not isinstance(value, bool):
        raise SettingsError(f"{field_name} 必须是布尔值")
    return value


def _validate_hhmm(value: str, field_name: str) -> None:
    parts = value.split(":")
    if len(parts) != 2 or not all(part.isdigit() for part in parts):
        raise SettingsError(f"{field_name} 必须是 HH:MM")
    hour, minute = int(parts[0]), int(parts[1])
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise SettingsError(f"{field_name} 不是合法时间")
