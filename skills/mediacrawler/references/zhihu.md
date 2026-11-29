# 知乎：回答查询与定向补采

## 任务 → 查询

| 任务 | 模式 | 操作要点 |
| --- | --- | --- |
| 补采指定知乎创作者回答 | `creator` | 使用本地 `crawler_bootstrap.py` 配置 `ZHIHU_CREATOR_URL_LIST`，只配置失败的作者 |
| 某一已知回答缺正文 | `detail` | `--specified_id 'https://www.zhihu.com/question/<question>/answer/<answer>'` |
| 根据关键词查找问答 | `search` | `--keywords '关键词1,关键词2'`，按本地配置检索，再按发布时间筛选 |

### 源码事实与本地补丁

上游 `media_platform/zhihu/core.py` 的 creator 遍历 `config.ZHIHU_CREATOR_URL_LIST`，调用 `get_all_anwser_by_creator`；**当前上游 `cmd_arg/arg.py` 在 `--creator_id` 映射中缺少知乎分支**。业务当前本地补丁包括“creator_id 分支/creator_url_token”和“按发布时间倒序/分页额度停止”。因此总控不能仅照通用上游 CLI 猜用法；应检查 `crawler_bootstrap.py` 和补丁是否仍存在。

### 实用查询

```bash
# 已知回答 URL，补全指定回答（在 third_party/MediaCrawler 执行）
uv run main.py --platform zhihu --type detail \
  --specified_id 'https://www.zhihu.com/question/826896610/answer/4885821440' \
  --get_comment no --get_sub_comment no --save_data_option jsonl

# 关键词检索（仅查询，不自动计入指定作者统计）
uv run main.py --platform zhihu --type search \
  --keywords '货币政策,银行业' \
  --get_comment no --save_data_option jsonl
```

指定作者：首选业务里已有的 `MediaCrawlerAdapter.crawl()` / `crawler_bootstrap.py` 路径；将作者列表从 12 人临时收缩到失败作者，不要直接修改全局项目配置后忘记恢复。原有首抓每日 3/作者硬上限10及 `order_by=created` 以本地补丁实现为准，不由 Pi 重新实现翻页。

### 能获得哪些数据

知乎回答本体、问题关联、作者/主页 token、发布时间、标题/摘要/正文（取决于本地 store 输出）、内容 URL/ID；评论、文章与视频在当前财经主链路中一律不需要。若原始 JSON 里作者字段是内部数字 ID，用补丁写入的 `creator_url_token` 还原配置作者。重要字段丢失时，优先定向详情，无法恢复则标记缺失。

页面更新时间不等于首次发布时间；最终一律按原始发布时间窗筛选。

源码：
- https://github.com/NanmiCoder/MediaCrawler/blob/main/media_platform/zhihu/core.py
- https://github.com/NanmiCoder/MediaCrawler/blob/main/config/zhihu_config.py
- https://github.com/NanmiCoder/MediaCrawler/blob/main/cmd_arg/arg.py
