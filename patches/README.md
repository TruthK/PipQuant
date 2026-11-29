# 第三方源码补丁

这里存放对 `third_party/` 下 vendored 源码的最小补丁。补丁与业务代码分离：

- `third_party/<name>/` 只保存上游源码和 `VENDORED.md`。
- `patches/third-party/<name>/` 保存可重放的 unified diff。
- 补丁只解决宿主必需的行为，不夹带重构。

## 目录

```text
patches/
└── third-party/
    └── MediaCrawler/
        ├── 0001-zhihu-creator-quota.patch
        └── 0002-zhihu-creator-identity.patch
```

## MediaCrawler 补丁

上游：`https://github.com/NanmiCoder/MediaCrawler`

固定提交：`94e233e5021686eacc219592efe812d5e855a95a`

补丁内容：

1. `media_platform/zhihu/client.py`
   - `get_all_anwser_by_creator` 增加 `max_count`。
   - 请求 `limit` 取 `min(20, 剩余额度)`，达到额度立即停止分页。
   - 回调不会收到超过额度的条目。
   - 请求固定 `order_by=created`，逐页与跨页校验创建时间不增；顺序不符抛 `DataFetchError`，保证“最近 N 条”而不是任意 N 条。
2. `media_platform/zhihu/core.py`
   - 创作者回答分页传入 `ZHIHU_CREATOR_MAX_ANSWERS`。
   - 创作者评论抓取受 `ENABLE_GET_COMMENTS` 控制。
3. `config/base_config.py`
   - 新增 `ZHIHU_CREATOR_MAX_ANSWERS = None`。
4. `cmd_arg/arg.py`
   - 为知乎补上 `creator_id` 分支。上游漏掉该分支，命令行传入的创作者列表会被忽略。
5. `model/m_zhihu.py`、`media_platform/zhihu/client.py`
   - 内容行新增 `creator_url_token`，在回调前写入配置的创作者 token。
   - 插件按该字段归属作者，不依赖知乎内部数字 ID 的哈希。

额度、顺序和作者归属由 `plugins/zhihu_intel/tests/test_crawler.py` 守住。

## 应用

从 `third_party/MediaCrawler` 根目录按顺序执行：

```bash
cd third_party/MediaCrawler
patch -p1 < ../../patches/third-party/MediaCrawler/0001-zhihu-creator-quota.patch
patch -p1 < ../../patches/third-party/MediaCrawler/0002-zhihu-creator-identity.patch
```

或从仓库根目录：

```bash
patch -d third_party/MediaCrawler -p1 < patches/third-party/MediaCrawler/0001-zhihu-creator-quota.patch
patch -d third_party/MediaCrawler -p1 < patches/third-party/MediaCrawler/0002-zhihu-creator-identity.patch
```

两个补丁已用上游固定提交的干净副本验证可按顺序无冲突应用。

## 升级上游

1. 更新 `third_party/MediaCrawler` 到新提交，更新 `VENDORED.md`。
2. 在新源码上重放本目录全部补丁。
3. 运行 `plugins/zhihu_intel/tests/test_crawler.py`，确认：
   - 额度在分页请求层生效；
   - `order_by=created` 倒序校验存在；
   - 评论与子评论默认关闭；
   - 知乎 `creator_id` 会写入 `ZHIHU_CREATOR_URL_LIST`；
   - 内容行带 `creator_url_token`；
   - 补丁文件存在且可重放。
4. 运行一次 `python -m ashare.cli zhihu-intel --mode inspect` 做数据加载冒烟。

## 规则

- 不修改上游业务语义，只加宿主需要的限流、顺序保证和开关。
- 新补丁按 `NNNN-short-name.patch` 命名，编号递增。
- 每个补丁在 `VENDORED.md` 和本 README 中登记。
- 不把补丁直接写进 `third_party` 而不留 diff；否则升级时无法重放。