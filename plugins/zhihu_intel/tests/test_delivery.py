import smtplib

import pytest
from zhihu_intel.delivery import DeliveryError, SmtpMailer, cleanup_dir, render_html
from zhihu_intel.settings import SmtpSettings


def test_render_html_contains_markdown_tables():
    html = render_html("| a | b |\n| --- | --- |\n| 1 | 2 |")

    assert "<table>" in html
    assert "1" in html


def test_cleanup_dir_removes_directory_and_tolerates_missing(tmp_path):
    target = tmp_path / "run"
    target.mkdir()
    (target / "file.txt").write_text("x", encoding="utf-8")

    assert cleanup_dir(target) is True
    assert not target.exists()
    assert cleanup_dir(target) is True


def test_smtp_mailer_requires_complete_settings():
    assert SmtpMailer.from_settings(SmtpSettings()) is None
    settings = SmtpSettings(
        host="smtp.example.com",
        username="u",
        password="p",
        sender="u@example.com",
        recipients=("to@example.com",),
    )
    assert SmtpMailer.from_settings(settings) is not None


def test_smtp_send_failure_is_a_delivery_error(monkeypatch):
    class BrokenSMTP:
        def __init__(self, *args, **kwargs):
            raise OSError("boom")

    monkeypatch.setattr(smtplib, "SMTP_SSL", BrokenSMTP)
    mailer = SmtpMailer(
        "smtp.example.com", 465, "u", "p", "u@example.com", ("to@example.com",)
    )

    with pytest.raises(DeliveryError, match="邮件发送失败"):
        mailer.send("subject", "text", "<p>html</p>")
