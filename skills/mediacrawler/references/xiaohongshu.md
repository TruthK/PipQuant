# 小红书：笔记搜索、详情、作者

这是 MediaCrawler 的**第二个可选平台层**，不参与主线知乎的 12 作者简报。

| 目的 | 模式 | 示例 |
| --- | --- | --- |
| 按主题搜笔记 | `search` | `--platform xhs --type search --keywords '机器人,储能'` |
| 指定笔记 | `detail` | `--platform xhs --type detail --specified_id '<带访问参数的笔记URL>'` |
| 指定作者的笔记 | `creator` | `--platform xhs --type creator --creator_id '<含xsec_token等参数的主页URL>'` |

```bash
# 关键词查询，评论、媒体下载关闭；输出到主程序的临时目录
uv run main.py --platform xhs --type search --keywords '机器人,储能' \
  --get_comment no --get_sub_comment no --get_media false \
  --save_data_option jsonl

# 指定笔记
uv run main.py --platform xhs --type detail \
  --specified_id '<小红书笔记完整URL>' \
  --get_comment no --get_media false --save_data_option jsonl
```

## 参数细节

- 上游 `cmd_arg/arg.py` 会把 XHS `--specified_id` 映射 `XHS_SPECIFIED_NOTE_URL_LIST`、`--creator_id` 映射 `XHS_CREATOR_ID_LIST`。
- 上游 `config/xhs_config.py` 指出笔记完整 URL 需携带 `xsec_token`，创作者 URL 需要 `xsec_token`、`xsec_source`；不要只靠裸 ID 假定所有入口能访问。
- `SORT_TYPE` 控制搜索排序，默认示例为 `popularity_descending`，并非最新时间排序。当前搜索源码 `xhs_limit_count=20`，且当 `CRAWLER_MAX_NOTES_COUNT < 20` 时上调到 20，因此**不能承诺把上限配置成 5 就只访问 5 条**。实际有效额度须通过本地源码确认。
- 可取字段通常包括笔记 ID、作者 ID、标题、正文、发布时间、互动计数、笔记 URL、话题标签等，取决于本地字段映射；不同模式字段完整度不同。
- 对评论抓取/媒体下载不开启，除非用户的独立任务明确要求。

参考：
- https://github.com/NanmiCoder/MediaCrawler/blob/main/config/xhs_config.py
- https://github.com/NanmiCoder/MediaCrawler/blob/main/media_platform/xhs/core.py
- https://github.com/NanmiCoder/MediaCrawler/blob/main/cmd_arg/arg.py
