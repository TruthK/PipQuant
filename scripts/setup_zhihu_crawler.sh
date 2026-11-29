#!/usr/bin/env bash
# 为 third_party/MediaCrawler 创建独立虚拟环境并安装抓取依赖。
# 与核心的 .venv 隔离，避免爬虫依赖覆盖行情和回测依赖。
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CRAWLER="$ROOT/third_party/MediaCrawler"
VENV="$CRAWLER/.venv"

if [ ! -f "$CRAWLER/main.py" ]; then
    echo "错误: 找不到 $CRAWLER/main.py" >&2
    exit 1
fi

if ! command -v google-chrome >/dev/null 2>&1 && ! command -v google-chrome-stable >/dev/null 2>&1; then
    echo "错误: 未找到 Google Chrome。MediaCrawler 的知乎启动器固定使用 channel=\"chrome\"，Playwright 自带的 Chromium 不能替代。" >&2
    echo "请先安装 Google Chrome，再重新运行本脚本。" >&2
    exit 1
fi

python3 -m venv "$VENV"
"$VENV/bin/pip" install --upgrade pip
"$VENV/bin/pip" install -r "$CRAWLER/requirements.txt"

echo "完成。抓取专用 Python: $VENV/bin/python"
echo "首次运行需要扫码登录，登录后会话会在浏览器用户目录中复用。"
echo "手动扫码: $VENV/bin/python $ROOT/scripts/zhihu_login.py"