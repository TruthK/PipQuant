"""Bootstrap executed inside the MediaCrawler virtual environment.

The plugin runs MediaCrawler as a subprocess because its dependency pins are
incompatible with the core environment.  This module is the only plugin code
loaded by that interpreter; it uses the standard library plus the vendored
MediaCrawler modules.

It mirrors the host's expectations:

* comments and sub-comments stay off;
* the per-creator answer quota is set;
* an existing CDP browser is preflighted for one second, then the run falls
  back to the standard persistent browser instead of waiting for a dead
  endpoint.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from urllib import request as url_request

CDP_PREFLIGHT_TIMEOUT_SECONDS = 1.0


def cdp_endpoint_ready(port: int) -> bool:
    if not 1 <= port <= 65535:
        return False
    try:
        with url_request.urlopen(
            f"http://127.0.0.1:{port}/json/version",
            timeout=CDP_PREFLIGHT_TIMEOUT_SECONDS,
        ) as response:
            payload = json.load(response)
    except (OSError, ValueError):
        return False
    return bool(
        isinstance(payload, dict)
        and str(payload.get("webSocketDebuggerUrl") or "").strip()
    )


def apply_cdp_preflight(config) -> dict[str, object]:
    """Disable CDP mode for this run when the endpoint is not listening."""

    if not bool(getattr(config, "ENABLE_CDP_MODE", False)):
        return {}
    if not bool(getattr(config, "CDP_CONNECT_EXISTING", False)):
        return {}
    try:
        port = int(getattr(config, "CDP_DEBUG_PORT", 9222))
    except (TypeError, ValueError):
        port = 0
    if cdp_endpoint_ready(port):
        return {}
    snapshot = {"ENABLE_CDP_MODE": config.ENABLE_CDP_MODE}
    config.ENABLE_CDP_MODE = False
    print(
        "[zhihu-intel] existing CDP endpoint unavailable on "
        f"localhost:{port}; falling back to the standard persistent browser",
        flush=True,
    )
    return snapshot


def configure(config, run_config: dict) -> None:
    config.SAVE_DATA_OPTION = "jsonl"
    config.SAVE_DATA_PATH = str(run_config["output_dir"])
    config.ENABLE_GET_COMMENTS = False
    config.ENABLE_GET_SUB_COMMENTS = False
    config.HEADLESS = bool(run_config["headless"])
    config.LOGIN_TYPE = str(run_config["login_type"])
    config.ZHIHU_CREATOR_MAX_ANSWERS = int(run_config["quota"])
    config.CRAWLER_MAX_SLEEP_SEC = float(run_config["sleep_seconds"])


def main() -> int:
    with open(sys.argv[1], encoding="utf-8") as handle:
        run_config = json.load(handle)
    sys.path.insert(0, os.getcwd())
    import config

    apply_cdp_preflight(config)
    configure(config, run_config)
    sys.argv = [
        "main.py",
        "--platform",
        "zhihu",
        "--lt",
        config.LOGIN_TYPE,
        "--type",
        "creator",
        "--creator_id",
        ",".join(run_config["creator_ids"]),
        "--save_data_option",
        "jsonl",
        "--save_data_path",
        config.SAVE_DATA_PATH,
        "--get_comment",
        "no",
        "--get_sub_comment",
        "no",
    ]
    import main as mc_main

    asyncio.run(mc_main.main())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
