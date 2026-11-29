"""Delivery: optional mail, HTML rendering and cleanup of consumed files.

Mail credentials and recipients come from the plugin YAML configuration.
Missing configuration or a send failure is recorded and never turns a
successful run into a failed one.
"""

from __future__ import annotations

import logging
import shutil
import smtplib
from email.message import EmailMessage
from pathlib import Path

import markdown

from .settings import SmtpSettings

logger = logging.getLogger("zhihu_intel")


class DeliveryError(RuntimeError):
    """Raised when mail is requested but cannot be configured or sent."""


def render_html(brief: str) -> str:
    body = markdown.markdown(brief, extensions=["tables", "fenced_code"])
    return (
        "<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'>"
        "<style>body{font-family:system-ui,'PingFang SC',sans-serif;"
        "max-width:860px;margin:2em auto;line-height:1.6}"
        "table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:4px 8px}"
        "</style></head><body>"
        f"{body}</body></html>"
    )


class SmtpMailer:
    def __init__(
        self,
        host: str,
        port: int,
        username: str,
        password: str,
        sender: str,
        recipients: tuple[str, ...],
    ) -> None:
        self._host = host
        self._port = port
        self._username = username
        self._password = password
        self._sender = sender
        self._recipients = recipients

    @classmethod
    def from_settings(cls, settings: SmtpSettings) -> SmtpMailer | None:
        if not settings.is_complete():
            return None
        return cls(
            settings.host,
            settings.port,
            settings.username,
            settings.password,
            settings.sender,
            settings.recipients,
        )

    def send(self, subject: str, text: str, html: str) -> None:
        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = self._sender
        message["To"] = ", ".join(self._recipients)
        message.set_content(text)
        message.add_alternative(html, subtype="html")
        try:
            with smtplib.SMTP_SSL(self._host, self._port, timeout=30) as smtp:
                smtp.login(self._username, self._password)
                smtp.send_message(message)
        except (OSError, smtplib.SMTPException) as exc:
            raise DeliveryError(f"邮件发送失败: {type(exc).__name__}: {exc}") from exc


def cleanup_dir(path: Path | None) -> bool:
    """Delete the temporary run directory; failure is logged, not raised."""

    if path is None or not path.exists():
        return True
    try:
        shutil.rmtree(path)
        return True
    except OSError as exc:
        logger.warning("清理临时目录失败 %s: %s", path, exc)
        return False
