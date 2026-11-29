# MediaCrawler 共通查询层

目录 `third_party/MediaCrawler`。先确认本地 `main.py`/`cmd_arg/arg.py` 支持命令和枚举。上游主 CLI 参数：

| CLI 参数 | 用途 |
| --- | --- |
| `--platform zhihu` / `--platform xhs` | 平台 |
| `--type search/detail/creator` | 关键词/指定内容/创作者主页 |
| `--keywords "词1,词2"` | 关键词检索，逗号分隔 |
| `--specified_id URL或ID` | 指定内容详情，多个逗号分隔 |
| `--creator_id URL或ID` | 部分平台的创作者入口；**知乎上游未映射此参数** |
| `--start 1` | 开始页 |
| `--crawler_max_notes_count N` | 爬虫上限；注意平台/模式差异及源码真实生效位置 |
| `--get_comment no` / `--get_sub_comment no` | 关闭评论 |
| `--get_media false` | 不下载媒体 |
| `--save_data_option jsonl` | 轻量标准化前的临时输出 |
| `--save_data_path <临时目录>` | 指定输出到临时目录，最终完成后由主程序清理 |

查询映射：已知明确 URL → `detail`；指定作者缺失 → `creator`；只有主题关键词 → `search`。输出字段要经过业务层标准化，不能假定每个平台返回相同 JSON。若命令行不能表达的参数（如知乎作者 URL 列表），检查并使用项目中已有 `crawler_bootstrap.py` 配置入口。

只关注知乎和小红书，不读取或指导其他平台。真实可用命令以本地源码为准。

参考： https://github.com/NanmiCoder/MediaCrawler/blob/main/cmd_arg/arg.py
