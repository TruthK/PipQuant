"""Run the Pi agent and capture its final Markdown report.

Pi is an external CLI.  This module owns the command line, the minimal process
environment and the one-shot output contract; it does not retry.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from .report import ReportError, extract_report, validate_report
from .settings import PiSettings


class AgentError(RuntimeError):
    """Raised when Pi fails, times out or returns an invalid report."""


def run_pi(
    settings: PiSettings,
    *,
    repo_root: Path,
    manifest_path: Path,
    contents_path: Path,
) -> str:
    if not settings.skills_dir.is_dir():
        raise AgentError(f"缺少 Skills 目录: {settings.skills_dir}")
    prompt = (
        "/skill:zhihu-intel\n"
        f"读取 manifest：{manifest_path}\n"
        f"读取内容：{contents_path}\n"
        "按 Skill 执行筛选、观点提取、最多三轮查证、四节简报和自检修订。\n"
        "最终回答只包含完整 Markdown 简报，不写文件，不解释过程。"
    )
    command = [
        settings.command,
        "--print",
        "--no-session",
        "--approve",
        "--offline",
        "--no-context-files",
        "--no-skills",
        "--provider",
        settings.provider,
        "--model",
        settings.model,
        "--api-key",
        settings.api_key,
        "--thinking",
        settings.reasoning,
        "--skill",
        str(settings.skills_dir),
        "--",
        prompt,
    ]
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": os.environ.get("HOME", str(Path.home())),
        "LANG": os.environ.get("LANG", "C.UTF-8"),
        "LC_ALL": os.environ.get("LC_ALL", "C.UTF-8"),
    }
    try:
        completed = subprocess.run(
            command,
            cwd=str(repo_root),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=settings.timeout_seconds,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise AgentError(f"Pi 超时（>{settings.timeout_seconds:.0f}s）") from exc
    except OSError as exc:
        raise AgentError(f"无法启动 Pi: {exc}") from exc
    if completed.returncode != 0:
        tail = (completed.stderr or completed.stdout or "").strip()[-2000:]
        raise AgentError(f"Pi 退出码 {completed.returncode}: {tail}")
    try:
        report = extract_report(completed.stdout)
    except ReportError as exc:
        raise AgentError(str(exc)) from exc
    errors = validate_report(report)
    if errors:
        raise AgentError("；".join(errors))
    return report
