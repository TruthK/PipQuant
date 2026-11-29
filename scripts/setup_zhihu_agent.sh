#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if ! command -v node >/dev/null 2>&1; then
  echo "缺少 Node.js。Pi 需要 Node.js 22.19 或更高版本。" >&2
  exit 1
fi
if ! command -v npm >/dev/null 2>&1; then
  echo "缺少 npm。" >&2
  exit 1
fi

NODE_MAJOR="$(node -p 'process.versions.node.split(".")[0]')"
if [ "$NODE_MAJOR" -lt 22 ]; then
  echo "Node.js 版本过低：$(node --version)，需要 22.19 或更高。" >&2
  exit 1
fi

if ! command -v pi >/dev/null 2>&1; then
  echo "安装 Pi：@earendil-works/pi-coding-agent"
  npm install -g --ignore-scripts @earendil-works/pi-coding-agent
fi

echo "Pi 版本：$(pi --version)"

if ! command -v uvx >/dev/null 2>&1; then
  echo "缺少 uvx。请先安装 uv。" >&2
  exit 1
fi

echo "检查 AKTools MCP（首次会下载依赖）"
timeout 300 uvx --from aktools aktools-mcp --help >/dev/null

if [ ! -f .pi/mcp.json ]; then
  echo "缺少 .pi/mcp.json" >&2
  exit 1
fi
if [ ! -x .venv/bin/python ]; then
  echo "缺少 .venv。先按 README 安装核心环境。" >&2
  exit 1
fi
.venv/bin/python -c "import baostock" >/dev/null

echo
echo "完成。下一步："
echo "1. 复制 plugins/zhihu_intel/config/zhihu_intel.example.yaml 为 workspace/config/zhihu_intel.yaml，填写 pi.api_key；search.api_key 用 YAML 锚点引用同一个值。"
echo "2. 首次抓取前运行 scripts/zhihu_login.py 扫码。"
echo "3. 运行 .venv/bin/python -m ashare.cli zhihu-intel --mode inspect 验证抓取。"
echo "4. 运行 .venv/bin/python -m ashare.cli zhihu-intel --mode full 生成简报。"