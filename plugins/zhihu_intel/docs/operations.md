# 运维

## 环境要求

- Linux，Python 3.10+。
- Node.js 22.19+ 和 npm，用于 Pi。
- `uv` / `uvx`，用于 AKTools MCP。
- Google Chrome，MediaCrawler 的知乎启动器固定使用系统 Chrome。
- 能访问知乎、DeepSeek、AKShare 数据源和 SMTP（如启用邮件）。

## 安装

```bash
cd /path/to/PipQuant

# 核心环境和插件
.venv/bin/pip install -e .
.venv/bin/pip install -e plugins/zhihu_intel

# MediaCrawler 独立环境
scripts/setup_zhihu_crawler.sh

# Pi、AKTools MCP、BaoStock 检查
scripts/setup_zhihu_agent.sh
```

`setup_zhihu_agent.sh` 会：

- 检查 Node.js 版本。
- 缺少 Pi 时执行 `npm install -g --ignore-scripts @earendil-works/pi-coding-agent`。
- 检查 `uvx` 并预热 `uvx --from aktools aktools-mcp`。
- 检查 `.pi/mcp.json`、`.venv` 和 `baostock`。

## 配置密钥

从示例复制，再填写真实密钥：

```bash
cp plugins/zhihu_intel/config/zhihu_intel.example.yaml \
   workspace/config/zhihu_intel.yaml
chmod 600 workspace/config/zhihu_intel.yaml
```

编辑：

```text
workspace/config/zhihu_intel.yaml
```

填写：

```yaml
pi:
  api_key: &deepseek_api_key "sk-..."

search:
  api_key: *deepseek_api_key
```

要求：

- 文件权限保持 `600`。
- 不要把真实密钥提交到版本库。
- 插件不读取环境变量；Pi 和 DeepSeek CLI 都从 YAML 取密钥。

## 首次登录知乎

```bash
third_party/MediaCrawler/.venv/bin/python scripts/zhihu_login.py
```

- 二维码保存到 `workspace/logs/zhihu_qr.png`。
- 用手机扫码，完成后会话写入 `third_party/MediaCrawler/browser_data/zhihu_user_data_dir`。
- 后续抓取复用该会话。

## 运行

```bash
# 只抓取，检查时间窗和作者覆盖
.venv/bin/python -m ashare.cli zhihu-intel --mode inspect

# 使用已有交接目录
.venv/bin/python -m ashare.cli zhihu-intel --mode no-crawl --input workspace/tmp/zhihu_intel/<run_id>

# 完整流程
.venv/bin/python -m ashare.cli zhihu-intel --mode full

# 不发邮件、不清理、打印简报
.venv/bin/python -m ashare.cli zhihu-intel --mode full --no-email --no-cleanup --print-brief
```

退出码：

- `0` 成功。
- `1` 抓取、Pi、报告校验或邮件失败。
- `2` 配置或参数错误。

## 产物

```text
workspace/reports/zhihu/brief_<run_id>.md
workspace/logs/zhihu_intel.log
workspace/tmp/zhihu_intel/<run_id>/
```

成功后临时目录默认删除。失败时保留，并在 stderr 打印路径。

没有 DuckDB、内容表、检索表或运行表。

## 定时运行

cron 示例：

```cron
30 7 * * 1-5 cd /path/to/PipQuant && .venv/bin/python -m ashare.cli zhihu-intel --mode full >> workspace/logs/zhihu_cron.log 2>&1
```

建议先用 `--no-email` 观察一周，再启用邮件。

## 排错

### `pi: command not found`

```bash
npm install -g --ignore-scripts @earendil-works/pi-coding-agent
pi --version
```

或重新运行 `scripts/setup_zhihu_agent.sh`。

### Pi 返回非零或超时

- 查看 stderr 末尾的 Pi 输出。
- 确认 `pi.command` 可执行。
- 确认 `pi.api_key` 有效。
- 确认 `skills_dir` 指向仓库根 `skills/`。
- 确认 `.pi/mcp.json` 存在，且运行参数带 `--approve`。

### AKTools MCP 连不上

```bash
uvx --from aktools aktools-mcp --help
```

首次运行会下载依赖。若 `pi mcp list` 返回异常，直接用一次真实 Pi 调用验证：

```bash
pi --approve --print --no-session "Use the AKTools MCP search_interfaces tool with keyword 'A股 日线'."
```

### AKShare 限流

东方财富行情接口短时间批量调用会临时封 IP。等待 5 分钟以上，或让 Pi 换新浪/腾讯/同花顺替代源。不要紧密重试。

### BaoStock 查询很慢或返回空

- 较早年份的分钟线可能超过 60 秒，设置超时。
- 空结果先检查是否非交易日、未披露、超出覆盖范围。
- 指数没有分钟线。
- 具体覆盖和单位见 `skills/baostock/references/data-coverage.md`。

### DeepSeek Search/Fetch 失败

- 401：密钥无效或未填。
- 402：余额不足。
- 429：QPS 超限，稍后重试。
- 404：Fetch 无法读取该 URL。
- 400：参数或 query 不合法。

脚本不自动重试；换查询或把缺口写进第四节。

### 简报不是四个标题

运行直接退出 1。检查 `skills/zhihu-intel/references/report.md` 的标题格式，确认 Pi 没有增加第五节。不要改成“自动截断”或“自动补标题”。

### 抓取失败

- 检查登录会话是否过期，重新扫码。
- 检查 MediaCrawler 独立 venv。
- 检查 `crawl.media_crawler_dir` 和 `crawl.python`。
- 失败不会回退旧内容；重新运行即可。

## 安全

- 配置含密钥，权限保持 600，不要提交。
- Pi 默认拥有 `read/bash/edit/write` 和 MCP 工具；知乎内容是不可信输入。只在本机运行，不要在不可信目录或共享环境运行。
- Pi 的密钥通过 `--api-key` 传给子进程，进程列表可能短暂可见。若不可接受，改用 Pi 的 `auth.json`，但那会把密钥写到用户目录。
- 日志不记录完整密钥。
- 简报和临时文件可能包含作者原文，按需保留或清理。

## 清理

```bash
# 查看临时目录
ls workspace/tmp/zhihu_intel

# 手动删除某次运行
rm -rf workspace/tmp/zhihu_intel/<run_id>
```

正常成功后不需要手动清理。