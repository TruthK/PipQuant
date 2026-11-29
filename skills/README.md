# Skills

Pi 的项目级技能库。插件运行时用 `pi --skill <仓库根>/skills` 显式加载整个目录；不复制到 `.pi/skills`。

## 技能

| 技能 | 用途 | 何时使用 |
|---|---|---|
| `zhihu-intel` | 知乎财经创作者观点简报总控 | 已有首抓 JSONL 和 manifest，需要筛选、查证、写四节简报 |
| `mediacrawler` | 知乎/小红书定向补采 | 用户明确要求或人工排查；主流程不自动补采 |
| `baostock` | A 股、指数、ETF 的历史行情、复权、财务、交易日历、行业与指数成分 | 需要精确的历史数据或点位 |
| `akshare` | AKShare / AKTools MCP 的广泛财经数据 | BaoStock 没有的数据：实时、资金流、北向、板块、基金、期货、期权、债券、外汇、港美股、宏观 |

## 数据源路由

先判断数据类型，再选来源。上一级能回答，就不调用下一级。

| 数据需求 | 首选 | 说明 |
|---|---|---|
| A 股、指数、ETF 的日/周/月/分钟 K 线，复权，财务，业绩，交易日历，行业分类，指数成分 | BaoStock | 精确、字段稳定；指数没有分钟线 |
| A 股实时行情、资金流、北向、龙虎榜、大宗交易、限售解禁、行业/概念板块 | AKShare | 通过 AKTools MCP 查询 |
| 基金/ETF 净值、持仓、排名；期货、期权、债券、可转债、外汇；港股、美股、全球指数；中国/美国/全球宏观 | AKShare | BaoStock 不覆盖 |
| 新闻、政策、公告、网页原文 | DeepSeek Search / Fetch | 需要来源和发布日期；关键政策用 Fetch 读原文 |
| 知乎回答、作者主页、指定回答正文 | MediaCrawler | 只做定向补采，首抓由插件完成 |

## 目录约定

```text
skills/
├── README.md
├── zhihu-intel/
│   ├── SKILL.md
│   ├── references/
│   └── scripts/
├── mediacrawler/
│   ├── SKILL.md
│   └── references/
├── baostock/
│   ├── SKILL.md
│   ├── references/
│   └── scripts/
└── akshare/
    ├── SKILL.md
    └── references/
```

- 每个技能一个目录，入口是 `SKILL.md`。
- 详细资料放 `references/`，只在需要时读取。
- 可执行脚本放 `scripts/`，用相对仓库根或相对 Skill 目录的路径调用。
- 技能不保存密钥；需要配置时读取 `workspace/config/zhihu_intel.yaml` 或命令行参数。

## 新增技能

1. 新建 `skills/<name>/SKILL.md`，写清用途和触发条件。
2. 需要细节时增加 `references/`，不要把所有内容塞进 `SKILL.md`。
3. 需要脚本时放 `scripts/`，并在 `SKILL.md` 写明调用命令。
4. 在本文件登记技能和数据源路由。
