from types import SimpleNamespace

from zhihu_intel import crawler_bootstrap


def _config():
    return SimpleNamespace(
        ENABLE_CDP_MODE=True,
        CDP_CONNECT_EXISTING=True,
        CDP_DEBUG_PORT=9222,
        SAVE_DATA_OPTION="jsonl",
        SAVE_DATA_PATH="",
        ENABLE_GET_COMMENTS=True,
        ENABLE_GET_SUB_COMMENTS=True,
        HEADLESS=True,
        LOGIN_TYPE="qrcode",
        ZHIHU_CREATOR_MAX_ANSWERS=None,
        CRAWLER_MAX_SLEEP_SEC=1.0,
    )


def test_cdp_preflight_disables_dead_endpoint(monkeypatch):
    config = _config()
    monkeypatch.setattr(crawler_bootstrap, "cdp_endpoint_ready", lambda port: False)

    snapshot = crawler_bootstrap.apply_cdp_preflight(config)

    assert config.ENABLE_CDP_MODE is False
    assert snapshot == {"ENABLE_CDP_MODE": True}


def test_cdp_preflight_keeps_live_endpoint(monkeypatch):
    config = _config()
    monkeypatch.setattr(crawler_bootstrap, "cdp_endpoint_ready", lambda port: True)

    snapshot = crawler_bootstrap.apply_cdp_preflight(config)

    assert config.ENABLE_CDP_MODE is True
    assert snapshot == {}


def test_configure_reads_run_config_and_disables_comments():
    config = _config()
    run_config = {
        "output_dir": "/tmp/out",
        "quota": 10,
        "headless": False,
        "login_type": "qrcode",
        "creator_ids": ["alpha"],
        "sleep_seconds": 0.5,
    }

    crawler_bootstrap.configure(config, run_config)

    assert config.SAVE_DATA_PATH == "/tmp/out"
    assert config.ENABLE_GET_COMMENTS is False
    assert config.ENABLE_GET_SUB_COMMENTS is False
    assert config.HEADLESS is False
    assert config.ZHIHU_CREATOR_MAX_ANSWERS == 10
    assert config.CRAWLER_MAX_SLEEP_SEC == 0.5
