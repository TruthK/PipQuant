"""用 MediaCrawler 的知乎扫码登录，保存二维码到 workspace/logs/zhihu_qr.png。

用法（必须使用抓取专用虚拟环境）：

    third_party/MediaCrawler/.venv/bin/python scripts/zhihu_login.py

脚本只做登录和一次创作者信息请求，不抓取回答。登录态写入
``third_party/MediaCrawler/zhihu_user_data_dir``，后续抓取会复用。

登录使用独立的持久化浏览器目录，不走 CDP；这里显式关闭 CDP 模式，避免
MediaCrawler 默认等待不存在的 9222 endpoint 60 秒。
"""

from __future__ import annotations

import asyncio
import base64
import io
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CRAWLER_DIR = REPO_ROOT / "third_party" / "MediaCrawler"
QR_PATH = REPO_ROOT / "workspace" / "logs" / "zhihu_qr.png"
DONE_PATH = REPO_ROOT / "workspace" / "logs" / "zhihu_login.done"


def _install_qr_saver() -> None:
    """把二维码同时保存成图片；终端/ImageShow 不可用时用户仍能扫码。"""

    from tools import utils as mc_utils

    original = mc_utils.show_qrcode

    def show_and_save(qr_code) -> None:
        payload = qr_code.split(",", 1)[1] if "," in qr_code else qr_code
        try:
            from PIL import Image

            image = Image.open(io.BytesIO(base64.b64decode(payload)))
            QR_PATH.parent.mkdir(parents=True, exist_ok=True)
            image.save(QR_PATH)
            print(f"[zhihu-login] 二维码已保存: {QR_PATH}", flush=True)
        except Exception as exc:  # noqa: BLE001 - 保存失败仍尝试原显示
            print(f"[zhihu-login] 保存二维码失败: {exc}", flush=True)
        try:
            original(qr_code)
        except Exception as exc:  # noqa: BLE001 - 无图形环境时忽略
            print(f"[zhihu-login] 自动显示二维码失败: {exc}", flush=True)

    mc_utils.show_qrcode = show_and_save


def main() -> int:
    if not (CRAWLER_DIR / "main.py").is_file():
        print(f"MediaCrawler 不存在: {CRAWLER_DIR}", file=sys.stderr)
        return 1
    os.chdir(CRAWLER_DIR)
    sys.path.insert(0, str(CRAWLER_DIR))

    _install_qr_saver()

    import config  # noqa: PLC0415 - 必须在 sys.path/chdir 之后
    import main as mc_main  # noqa: PLC0415

    config.ENABLE_GET_COMMENTS = False
    config.ENABLE_GET_SUB_COMMENTS = False
    config.HEADLESS = False
    config.LOGIN_TYPE = "qrcode"
    config.ENABLE_CDP_MODE = False
    config.CDP_CONNECT_EXISTING = False
    config.SAVE_DATA_OPTION = "jsonl"
    config.ZHIHU_CREATOR_MAX_ANSWERS = 0  # 只登录，不抓回答

    sys.argv = [
        "main.py",
        "--platform",
        "zhihu",
        "--lt",
        "qrcode",
        "--type",
        "creator",
        "--creator_id",
        "zhihu",
        "--save_data_option",
        "jsonl",
        "--get_comment",
        "no",
        "--get_sub_comment",
        "no",
    ]
    DONE_PATH.parent.mkdir(parents=True, exist_ok=True)
    try:
        asyncio.run(mc_main.main())
    except SystemExit as exc:
        DONE_PATH.write_text(f"exit={exc.code!r}\n", encoding="utf-8")
        print(f"[zhihu-login] 退出: {exc.code!r}", file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001 - 登录失败要留下明确原因
        DONE_PATH.write_text(f"error={type(exc).__name__}: {exc}\n", encoding="utf-8")
        print(f"[zhihu-login] 失败: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    DONE_PATH.write_text("ok\n", encoding="utf-8")
    print("[zhihu-login] 登录流程结束", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())