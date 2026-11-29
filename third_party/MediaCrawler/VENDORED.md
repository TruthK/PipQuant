# Vendored MediaCrawler

- 上游：https://github.com/NanmiCoder/MediaCrawler
- 固定提交：94e233e5021686eacc219592efe812d5e855a95a
- 许可证：NON-COMMERCIAL LEARNING LICENSE 1.1（见 `LICENSE`）
- 纳入日期：2026-11-22
- 未纳入：`.git/`、上游 `docs/`、`webui/`、上游 `test/` 与 `tests/`（含贴吧测试 HTML）、`.github/`、前端 `package*.json`。这些内容与知乎抓取运行时无关，保留在本地但不随仓库分发。

## 本地补丁（相对上游）

1. `media_platform/zhihu/client.py::get_all_anwser_by_creator` 增加 `max_count`，
   在分页请求层按剩余额度停止；回调不会收到超过额度的条目。
2. `media_platform/zhihu/core.py` 把 `ZHIHU_CREATOR_MAX_ANSWERS` 传给创作者分页。
3. `media_platform/zhihu/core.py` 的创作者评论抓取改为受 `ENABLE_GET_COMMENTS` 控制
   （上游创作者流程会无条件抓评论）。
4. `config/base_config.py` 新增 `ZHIHU_CREATOR_MAX_ANSWERS = None`。
5. `cmd_arg/arg.py` 为知乎补上 `creator_id` 分支：上游漏掉该分支，命令行传入的
   创作者列表被忽略，会一直抓内置示例账号。
6. `model/m_zhihu.py` 新增 `creator_url_token`，`client.py` 在回调前写入配置的
   创作者 token；插件按该字段归属作者，不依赖知乎内部数字 ID 的哈希。

升级上游时先重放以上补丁，再运行 `plugins/zhihu_intel/tests/test_crawler.py`。

## 说明

- 上游为教学版：昵称脱敏、用户 ID 哈希。插件按 `creator_url_token` 映射配置中的
  创作者，不依赖昵称或内部数字 ID。
- 本仓库只用其知乎创作者回答抓取；文章、视频、评论、子评论均关闭。

## 补丁文件

可重放的 unified diff 放在仓库一级目录 `patches/`：

```bash
patch -d third_party/MediaCrawler -p1 \
  < patches/third-party/MediaCrawler/0001-zhihu-creator-quota.patch
patch -d third_party/MediaCrawler -p1 \
  < patches/third-party/MediaCrawler/0002-zhihu-creator-identity.patch
```

补丁清单与升级步骤见 `patches/README.md`。

两个 patch 已用上游 `94e233e` 的干净副本验证可以按顺序无冲突应用。

## 关于“最近 N 条”

- 请求固定 `order_by=created`，知乎按创建时间倒序返回。
- 每页都会校验创建时间严格不增；跨页还会校验新页第一条不晚于上一页最后一条。
- 一旦顺序不符合“最新在前”，直接抛出 `DataFetchError`，不静默返回旧内容；
  因为此时 `max_count` 无法保证“最近 N 条”。
- 额度仍在分页请求层停止，回调不会收到超过额度的条目。
