# Release assets / 发布资产

## Current release / 当前版本

**V1.2.2** — Windows x64, single-file executable.

| File | Description |
| --- | --- |
| `RelayManager-v1.2.2-win64.zip` | Standalone build produced from the desensitized source tree. |
| `SHA256SUMS` | Checksums of the distributable files. |

## Verify / 校验

```bat
certutil -hashfile RelayManager.exe SHA256
```

Compare the result with `SHA256SUMS`. A build without a published checksum is
not an official release.

请将结果与 `SHA256SUMS` 比对。未发布校验和的构建不属于正式发布。

## Contents / 内容

The archive contains only the application executable and a short readme.
It does **not** contain a config file, private key, log file, or any real
server address. On first launch the app creates `%APPDATA%\RelayManager\`
with default, empty connection settings.

压缩包仅包含可执行程序与简短说明，不含配置文件、私钥、日志或任何真实服务器地址。
首次启动时会创建 `%APPDATA%\RelayManager\`，连接配置默认为空。

## Provenance / 来源

Built with the pinned versions in `requirements-dev.txt` from this repository's
source tree. The version resource is `version.txt` (`filevers=1.2.2.0`).
See `docs/BUILD.md` for the exact build command.

使用本仓库源码与 `requirements-dev.txt` 中的固定版本构建。版本资源来自
`version.txt`（`filevers=1.2.2.0`）。构建命令见 `docs/BUILD.md`。
