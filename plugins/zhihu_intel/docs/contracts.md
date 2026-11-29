# 数据契约

## 领域词汇

| 需求语言 | 代码 | 含义 |
| --- | --- | --- |
| 创作者 | `Creator` | 配置中的知乎用户，`id` 为 url token |
| 时间窗 | `TimeWindow` | 最近一个 A 股交易日 14:30 至运行时刻 |
| 回答 | `RawContent` | 一条抓取结果，未经 Pi 判断 |
| 交接目录 | `contents.jsonl` + `manifest.json` | Python 交给 Pi 的临时输入 |
| 简报 | `workspace/reports/zhihu/brief_<run_id>.md` | 唯一持久化产物 |

## 配置文件

路径：`workspace/config/zhihu_intel.yaml`。运行期不读环境变量。

```yaml
creators:
  - id: example-creator-1
    name: 创作者示例 1
    url: https://www.zhihu.com/people/example-creator-1

time_window:
  anchor_time: "14:30"

crawl:
  daily_quota: 3
  creator_hard_cap: 10
  login_type: qrcode
  headless: true
  media_crawler_dir: third_party/MediaCrawler
  python: ""
  timeout_seconds: 1800
  sleep_seconds: 2.0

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

delivery:
  email: false
  cleanup: true
  smtp:
    host: ""
    port: 465
    username: ""
    password: ""
    sender: ""
    recipients: []

run:
  mode: full
```

规则：

- 未知配置项直接拒绝。
- `pi.api_key` 和 `search.api_key` 不能为空。
- `pi.reasoning` 只允许 `max`。
- `search.max_results` 在 1～50 之间。
- 相对路径按仓库根解析。

## 交接 JSONL

`workspace/tmp/zhihu_intel/<run_id>/contents.jsonl`，每行一条回答：

```json
{
  "content_id": "2107137530625905096",
  "content_type": "answer",
  "creator_id": "example-creator-1",
  "creator_name": "创作者示例 1",
  "title": "",
  "summary": "今日仓位，9成仓……",
  "body": "今日仓位，9成仓……",
  "published_at": "2026-11-20T21:05:36+08:00",
  "url": "https://www.zhihu.com/question/.../answer/...",
  "source": "mediacrawler.zhihu"
}
```

- `content_id`、`content_type`、`published_at`、`url`、`creator_id` 缺失的记录不得写入。
- `published_at` 是上海时区、带 `+08:00` 的 ISO 时间。
- 同一 `(content_id, content_type)` 只保留最后一条。
- 只写时间窗内的回答。

## Manifest

`workspace/tmp/zhihu_intel/<run_id>/manifest.json`：

```json
{
  "run_id": "20261123T235634-36e1c4",
  "repo_root": "/path/to/PipQuant",
  "config_path": "/path/to/PipQuant/workspace/config/zhihu_intel.yaml",
  "contents_path": "/path/to/PipQuant/workspace/tmp/zhihu_intel/.../contents.jsonl",
  "window": {
    "start": "2026-11-23T14:30:00+08:00",
    "end": "2026-11-23T23:56:34+08:00"
  },
  "creators": [
    {"id": "example-creator-1", "name": "创作者示例 1", "answer_count": 1},
    {"id": "example-creator-2", "name": "创作者示例 2", "answer_count": 0}
  ],
  "stats": {
    "raw_rows": 36,
    "valid_rows": 9,
    "skipped": 0
  }
}
```

- `creators` 按配置顺序列出全部 12 位作者，零回答也出现。
- `stats.raw_rows` 是解析到的行数，`stats.valid_rows` 是时间窗内去重后的回答数，`stats.skipped` 是解析或字段缺失跳过的行数。
- Pi 的第二节必须按这个顺序写。

## Pi 调用

```bash
pi --print --no-session --approve --offline --no-context-files --no-skills \
  --provider deepseek --model deepseek-flash --api-key <YAML 中的密钥> \
  --thinking max \
  --skill /path/to/PipQuant/skills \
  -- "/skill:zhihu-intel ..."
```

- `--print`：最终回答写 stdout，Python 捕获。
- `--no-session`：不写会话文件。
- `--approve`：允许加载项目 `.pi/mcp.json`。
- `--offline`：关闭 Pi 的模型目录刷新；MCP 和本地脚本仍可用。
- `--no-context-files`：不把仓库 `AGENTS.md` 当业务指令。
- `--no-skills`：关闭用户级 Skill，只加载 `--skill` 指定的项目 Skill。
- 默认工具全开：`read/bash/edit/write` + AKTools MCP。
- Python 传给 Pi 的环境只有 `PATH/HOME/LANG/LC_ALL`，不继承 `DEEPSEEK_API_KEY`。
- 只调用一次；超时、非零退出或输出不合格直接失败。

## 报告契约

```markdown
# 知乎财经创作者观点简报｜YYYY-MM-DD

## 一、总体统计
## 二、创作者逐人汇总
## 三、主题分类与观点统计
## 四、必要事实补充与信息缺口
```

程序检查：

- 只允许这四个二级标题，顺序固定。
- 不检查作者名、证券代码、价格点位或语义。
- 标题不合格退出 1，不重试。

语义检查由 `skills/zhihu-intel/references/report.md` 的自检清单保证：

- 12 位作者全部出现。
- 每条观点有作者和原文链接。
- 中性/无法判断分开。
- 事实有来源和数据日期。
- 具体点位/价格只在第四节。
- 没有证券代码、目标价、预测或买卖点。

## 数据脚本

### BaoStock

`skills/baostock/scripts/query.py`：

```bash
.venv/bin/python skills/baostock/scripts/query.py kline \
  --code sh.600519 --start 2026-11-01 --end 2026-11-20 --frequency d
.venv/bin/python skills/baostock/scripts/query.py financial profit \
  --code sh.600519 --year 2025 --quarter 4
```

输出：

```json
{"ok": true, "api": "...", "params": {...}, "fields": [...], "rows": [...], "row_count": 1}
```

失败输出 `{"ok": false, "error": "..."}`，退出 1。脚本内部登录/登出，不读环境变量。

### DeepSeek

`skills/zhihu-intel/scripts/deepseek.py`：

```bash
.venv/bin/python skills/zhihu-intel/scripts/deepseek.py \
  --config workspace/config/zhihu_intel.yaml \
  search "沪深300 2026-11-21 收盘" --count 5
.venv/bin/python skills/zhihu-intel/scripts/deepseek.py \
  --config workspace/config/zhihu_intel.yaml \
  fetch "https://..."
```

- Search 返回 `results[]`，字段包括 `title/url/snippet/summary/content/site_name/date/authority/rerank_score`。
- Fetch 返回 `title/content`。
- 失败退出 1，不在脚本里重试。

### AKShare

`.pi/mcp.json`：

```json
{
  "mcpServers": {
    "aktools": {
      "command": "uvx",
      "args": ["--from", "aktools", "aktools-mcp"],
      "exposure": "direct",
      "description": "AKShare 金融数据"
    }
  }
}
```

Pi 用 `search_interfaces → describe_interface → get_data`。不调用 `save_data`。

## 持久化

| 路径 | 默认处理 |
| --- | --- |
| `workspace/reports/zhihu/brief_<run_id>.md` | 保留 |
| `workspace/logs/zhihu_intel.log` | 保留 |
| `workspace/tmp/zhihu_intel/<run_id>/` | 成功后删除；`--no-cleanup` 保留 |
| DuckDB / 内容表 / 检索表 / 运行表 | 不创建 |

## 退出码

| 码 | 含义 |
| --- | --- |
| 0 | 成功 |
| 1 | 抓取、Pi、报告校验或邮件失败 |
| 2 | 配置或参数错误 |