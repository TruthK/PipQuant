# third_party

固定版本的第三方源码，只做最小补丁。

| 目录 | 上游 | 用途 |
|---|---|---|
| `MediaCrawler/` | NanmiCoder/MediaCrawler @ 94e233e | 知乎创作者回答抓取 |

规则：

- 记录上游地址、提交、许可证和补丁清单（见各目录 `VENDORED.md`）。
- 可重放补丁放在仓库一级 `patches/third-party/<name>/`，规则见 `patches/README.md`；本目录只保留上游源码。
- 不在本目录内开发业务逻辑。
- 升级时先重放补丁并运行对应插件测试。
