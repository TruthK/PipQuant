# 知乎市场情报插件

PipQuant 的一级插件：抓取配置中的知乎创作者回答，交给 Pi 做筛选、观点提取和事实查证，输出四节观点简报。

插件是独立限界上下文：

- 有自己的配置、Skill、日志和简报目录。
- 不写核心的 `bars` 和 `analysis_states`。
- 核心不导入插件；插件通过 `ashare.plugins` 入口点注册 `ashare zhihu-intel`。

## 工作流

```text
单一 YAML
  → 最近一个 A 股交易日 14:30 至现在
  → MediaCrawler 抓 12 位作者回答
  → contents.jsonl + manifest.json
  → Pi 读取 skills/zhihu-intel
      → 筛选、观点提取
      → BaoStock / AKShare MCP / DeepSeek 三轮内查证
      → 四节简报和自检修订
  → 检查四个标题
  → workspace/reports/zhihu/brief_<run_id>.md
  → 可选邮件
  → 清理临时目录
```

Python 只做确定性 I/O。语义工作全部交给 Pi Skill。

## 安装

```bash
# 插件本体（使用核心 .venv）
.venv/bin/pip install -e plugins/zhihu_intel

# MediaCrawler 独立抓取环境
scripts/setup_zhihu_crawler.sh

# Pi、AKTools MCP 和依赖检查
scripts/setup_zhihu_agent.sh
```

抓取环境需要本机 Google Chrome。MediaCrawler 的知乎启动器固定使用 Playwright `channel="chrome"`。首次登录：

```bash
third_party/MediaCrawler/.venv/bin/python scripts/zhihu_login.py
```

二维码保存到 `workspace/logs/zhihu_qr.png`，会话写入 MediaCrawler 用户目录。

## 配置

所有运行参数和密钥在同一个文件：

```bash
cp plugins/zhihu_intel/config/zhihu_intel.example.yaml \
   workspace/config/zhihu_intel.yaml
chmod 600 workspace/config/zhihu_intel.yaml
```

```text
workspace/config/zhihu_intel.yaml
```

关键段：

```yaml
pi:
  command: pi
  provider: deepseek
  model: deepseek-flash
  reasoning: max
  timeout_seconds: 3600
  skills_dir: skills
  api_key: &deepseek_api_key "..."

search:
  base_url: https://api.deepseek.com/v1/tools
  api_key: *deepseek_api_key
  max_results: 5
  timeout_seconds: 30

paths:
  temp_dir: workspace/tmp/zhihu_intel
  report_dir: workspace/reports/zhihu
```

插件不读取环境变量。文件含密钥，权限保持 600，不要提交真实值。

Pi 的模型通过 `--provider`、`--model`、`--api-key` 显式传入；`search` 由 Skill 里的 DeepSeek CLI 读取同一个 YAML。

## 运行

```bash
# 只抓取和检查时间窗，不调用 Pi
.venv/bin/python -m ashare.cli zhihu-intel --mode inspect

# 使用已有交接目录，不抓取
.venv/bin/python -m ashare.cli zhihu-intel --mode no-crawl --input workspace/tmp/zhihu_intel/<run_id>

# 完整流程；本次不发邮件、不清理、打印简报
.venv/bin/python -m ashare.cli zhihu-intel --mode full --no-email --no-cleanup --print-brief
```

退出码：`0` 成功；`1` 抓取、Pi、报告校验或邮件失败；`2` 配置错误。

## 输出

```text
workspace/reports/zhihu/brief_<run_id>.md    # 唯一持久化产物
workspace/logs/zhihu_intel.log
workspace/tmp/zhihu_intel/<run_id>/     # 成功默认删除
├── contents.jsonl
├── manifest.json
└── crawl/
```

没有 DuckDB，没有内容表、检索表或运行表。

## Skills

Pi 加载仓库根 `skills/`：

| Skill | 用途 |
| --- | --- |
| `zhihu-intel` | 总控：筛选、观点、三轮查证、四节简报、自检 |
| `baostock` | A 股/指数/ETF 历史行情、财务、交易日历、行业、指数成分 |
| `akshare` | AKTools MCP 的广泛财经数据 |
| `mediacrawler` | 人工排查或用户明确要求时定向补采 |

项目 MCP 配置在 `.pi/mcp.json`，提供 AKTools。

## 行为红线

- 只汇总、分类、统计和摘录作者观点。
- 不推演市场、不预测涨跌、不判断作者对错、不生成交易策略或买卖指令。
- 不写六位证券代码、目标价、预测点位或买卖点。
- 具体点位或价格只允许在第四节出现，且必须有来源和数据日期。
- 12 位作者全部出现，零回答也要写。
- 每条观点有作者归属和原文链接；每条事实有来源和数据日期。
- 只有四个章节，不增加第五节。

程序只检查四个标题。作者覆盖、来源、点位口径和不推演由 Pi 的自检清单保证，见 `skills/zhihu-intel/references/report.md`。

## 文档

- `docs/architecture.md`：边界、模块和设计取舍。
- `docs/contracts.md`：配置、交接文件、Pi 调用和报告契约。
- `docs/operations.md`：安装、运行、排错和安全注意事项。

## 测试

```bash
.venv/bin/python -m pytest plugins/zhihu_intel/tests
.venv/bin/ruff check plugins/zhihu_intel skills
.venv/bin/ruff format --check plugins/zhihu_intel skills
```

CI 不访问真实知乎、Pi、AKShare 或 DeepSeek。真实抓取需要扫码，真实 Pi 需要在 `scripts/setup_zhihu_agent.sh` 之后运行。