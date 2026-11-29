---
name: mediacrawler
description: 指导Pi使用仓库third_party/MediaCrawler已有源码定向查询知乎回答或小红书笔记，支持search/detail/creator；通常不参与知乎情报首抓，只有抓取数据明显异常或用户明确要查时才执行。
---

# MediaCrawler：查询指导（不是安装指南）

已存在 `third_party/MediaCrawler` 本地源码，不要重装、创建包装 CLI 或重做登录环境。优先检查本地 `main.py --help`、`cmd_arg/arg.py`、`config` 和业务内 `crawler_bootstrap.py`，本地补丁优先于网上上游说明。

## 分层导航

1. **共通查询**：`references/common.md`（三模式、CLI 参数、选择规则）。
2. **知乎**：`references/zhihu.md`（指定作者回答、回答 URL 定向详情、话题关键词）。
3. **小红书**：`references/xiaohongshu.md`（笔记关键词、指定笔记、指定创作者，token 与搜索排序）。

## 默认什么时候用

知乎情报总控的首抓由现有 Python 程序完成。首抓失败时主流程直接报错退出，不自动补采。本 Skill 只在**用户明确要求或人工排查**时使用；不要为了核对每篇文章或增加几条样本就重抓。

对补采结果：只在现有业务窗口内按发布时间过滤；去重并合并；保留原始 URL。永远不要直接把不属于配置作者的搜索结果算进 12 位创作者统计。

遵循站点规则与项目许可证；不在 Skill 中提供绕过登录验证或站点风控操作。
