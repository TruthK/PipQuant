# 部署与运行

## 环境

建议 Ubuntu 22.04 或 24.04，Python 3.10 以上。本机验证使用 Python 3.12.3。

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip build-essential

cd /path/to/PipQuant
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
pip install -e .
```

锁定版本：

```text
baostock==0.9.4
duckdb>=1.4,<2
pandas>=2.2,<3
PyYAML>=6,<7
akquant==0.3.75
```

AKQuant 上游有新版本。V1 不自动升级。升级需要单独评估 API、成交语义和费用模型。

## 首次运行

```bash
python -m ashare.cli update --daily-only
python -m ashare.cli update --minute-only
python -m ashare.cli validate
python -m ashare.cli analyze
python -m ashare.cli analyze --history-step 5 --no-report
python -m ashare.cli state-eval
```

`update --minute-only` 只会请求配置中 `minute_enabled=true` 的标的。指数自动跳过。

## 知乎情报插件

```bash
# 一次性安装（抓取环境需要系统 Google Chrome）
.venv/bin/pip install -e plugins/zhihu_intel
scripts/setup_zhihu_crawler.sh
scripts/setup_zhihu_agent.sh
# 在 workspace/config/zhihu_intel.yaml 填写 pi.api_key

# 首次扫码登录，二维码保存到 workspace/logs/zhihu_qr.png
third_party/MediaCrawler/.venv/bin/python scripts/zhihu_login.py

# 只抓取，检查时间窗和作者覆盖，不调用 Pi
.venv/bin/python -m ashare.cli zhihu-intel --mode inspect

# 盘前全流程
.venv/bin/python -m ashare.cli zhihu-intel --mode full
```

插件使用独立 YAML、独立日志（`workspace/logs/zhihu_intel.log`）和独立抓取环境；不建 DuckDB，唯一持久化产物是 `workspace/reports/zhihu/brief_<run_id>.md`。Pi 通过 `skills/` 和 AKTools MCP 做语义研究。MediaCrawler 使用系统 Google Chrome，不依赖 Playwright 自带 Chromium。安装、密钥、定时任务、额度和排错见 `plugins/zhihu_intel/docs/operations.md`。

## 版本库

主分支是 `main`。提交只包含源码、配置模板、测试、文档和 vendored 源码。

不提交：

- `workspace/`：本地配置、数据、日志、报告、研究记录和临时文件。
- `.vscode/`：本机编辑器状态和令牌。
- `.pi/sessions/`、`.pi/cache/`、`.pi/auth*`：Pi 本地状态。
- 虚拟环境、缓存，以及 MediaCrawler 的 `browser_data/`、`.venv/`。
- MediaCrawler 的 `webui/`、上游 `test/` 和 `tests/`、`.github/` 和前端 `package*.json`。

根 `.gitignore` 管宿主文件；`third_party/MediaCrawler` 保留上游 `.gitignore`，只提交知乎抓取运行时源码和脚本，不提交其运行时和未使用的上游前端/测试。提交前检查：

```bash
git status --short
git check-ignore -v workspace .vscode plugins/zhihu_intel/config/zhihu_intel.yaml
git diff --cached --check
```

提交信息使用 `type(scope): 说明`。按功能拆分提交，每个提交可以单独回滚。改动代码、配置或测试时，按 `docs/README.md` 的维护规则同步文档。

## 每日更新

手动运行：

```bash
chmod +x scripts/update.sh
./scripts/update.sh
```

脚本做四件事：

1. 激活 `.venv`。
2. 用 `flock` 防止任务重叠。
3. 执行增量更新。
4. 执行数据校验。

脚本会导出 `TZ=Asia/Shanghai`，避免主机时区影响“今天”的判断。

加入 cron：

```cron
CRON_TZ=Asia/Shanghai
30 17 * * 1-5 /path/to/PipQuant/scripts/update.sh >> /path/to/PipQuant/workspace/logs/update.log 2>&1
```

17:30 在收盘后运行。`CRON_TZ` 保证节假日和服务器时区不影响触发时间。

## 文件与目录

| 路径 | 内容 |
|---|---|
| `workspace/data/market.duckdb` | 行情、更新记录、状态历史 |
| `workspace/reports/analysis/` | 状态 HTML / CSV / JSON |
| `workspace/reports/backtests/<运行>/` | metadata、metrics、orders、trades、executions、decisions、equity_curve、state_performance、report |
| `workspace/reports/state_eval/` | 状态评价 detail、全证券 summary、分证券 summary_by_symbol 和 JSON |
| `workspace/reports/data_quality/latest.json` | 最近一次数据校验的质量报告 |
| `workspace/research/experiment_log.csv` | 本地研究实验索引（不提交） |
| `workspace/research/notes/` | 本地实验详情（不提交） |
| `workspace/logs/ashare.log` | CLI 日志 |
| `AGENTS.md` | Agent 工作规范，提交前必须遵守 |
| `workspace/logs/update.lock` | 更新任务文件锁 |
| `workspace/logs/update.log` | cron 标准输出 |

## 备份

DuckDB 是单文件。备份前停止写入：

```bash
cp workspace/data/market.duckdb workspace/data/market.duckdb.bak
```

不要在更新任务运行时直接复制。需要在线备份时，先停 cron，再执行复制。

## 排错

### BaoStock 登录失败

现象：`BaoStock 登录失败`。

检查服务器能否访问 BaoStock 服务。重试 `python -m ashare.cli update --daily-only`。失败不会删除已有数据。

### 5 分钟数据为空或很短

现象：`EMPTY_MINUTE`，或实际起点远晚于请求起点。

BaoStock 免费 5 分钟历史有限。本机只有 2026-01-05 起的数据。查看 `data_updates` 的实际区间。需要更长历史时，用 CNEquity/TDX 导出文件，再执行 `import-minutes`。

### ETF 复权因子不可用

现象：报告中出现“ETF 复权因子不可用”。

BaoStock 不提供这三只 ETF 的复权因子。系统使用原始价格，并在风险中提示。不要手动把复权价格写进成交价格。

### 结算规则未知或未确认

现象：`证券结算规则未知，未确认前不做 T`，或提示 `settlement_confirmed`。

在 `workspace/config/universe.yaml` 中确认该 ETF 或股票的 `settlement_mode`，ETF 还要设置 `settlement_confirmed: true`。不要为了让回测跑通而随便填 T1。

### 状态评价没有信号

现象：`没有可评价的状态信号（可能缺少后续行情）`。

先运行 `python -m ashare.cli analyze --history-step 5 --no-report` 生成历史快照。最新一天的状态还没有后续行情，不能评价。

### 成交量单位

`import-minutes` 必须传入 `--volume-unit`。单位或来源与日线不一致时，系统不做成交量对账。不要为了消除警告把单位改成 `shares`。

### 股票回测跨越 2023-08-28

现象：`股票印花税在 2023-08-28 由 0.1% 调整为 0.05%`。

AKQuant 0.3.75 的印花税率是运行级参数。把回测起点放到 2023-08-28 之后，或显式传入 `--allow-single-stamp-rate` 并接受近似结果。

### 5 分钟回测 14:45 出现未执行决策

这是设计行为。14:45 会评估交易意图并写入 `decisions.csv`，`executed` 为 `false`，原因列写明“14:45 无当日平仓窗口，仅记录交易意图，不执行”。已有 T 仓会在 14:45 平掉。

### 没有可分析数据

现象：`没有行情数据，请先运行 update`。

先执行 `update`。`analyze --as-of` 的日期也要落在已有数据范围内。

### 报告在哪里

`analyze` 会打印报告路径。回测目录会打印在 `结果目录` 一行。默认都在 `workspace/reports/` 下。

### 数据库被占用

DuckDB 同一时间只允许一个写进程。`scripts/update.sh` 已加文件锁。不要同时手动运行多个 `update` 或回测。

## 日志级别

CLI 默认输出 `INFO`。需要更详细的 AKQuant 日志时，设置环境变量 `AKQUANT_LOG_LEVEL=DEBUG`，或在代码中调用 `akquant.set_log_level("DEBUG")`。

## 升级流程

1. 先在独立分支评估 AKQuant 新版本。
2. 跑 `tests/test_backtest.py`，确认 `NextOpen`、T+1、费用和回调语义没有变化。
3. 检查 `run_backtest` 参数是否仍然兼容。
4. 更新 `requirements.txt` 和 `pyproject.toml`。
5. 记录变更，不直接用新版本覆盖锁定版本。
