# Build guide / 构建说明

Verified environment / 已验证环境：Windows, Python 3.13.14, PySide6 6.12.1,
PyInstaller 6.22.3.

## From source / 源码运行

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python src\main.py --mock
```

`--mock` avoids any SSH connection. Remove it once a compatible server and
configuration are available.

## Standalone executable / 独立可执行文件

```bat
pip install -r requirements-dev.txt
pyinstaller RelayManager.spec --noconfirm --clean
```

`RelayManager.spec` is a one-file build:

- entry point: `src/main.py`, with `src` on the import path;
- icon: `src/app.ico`;
- version resource: `version.txt` (`filevers=1.2.2.0`);
- Windows manifest: `RelayManager.manifest` (Per-Monitor V2 DPI awareness);
- console disabled, UPX enabled.

Output: `dist\RelayManager.exe`. Copy it together with nothing else — the
single-file bundle extracts Qt runtime files to a temporary directory at
startup.

产物为 `dist\RelayManager.exe`，单文件分发。PyInstaller 启动时会把 Qt 运行时
解压到临时目录。

## Verify a build / 构建后验证

```bat
dist\RelayManager.exe --mock
python tests\test_smoke.py
```

Both commands must complete without connecting to any server. The smoke tests
redirect `%APPDATA%` into `.sandbox-appdata` inside the project.

两条命令都应完成且不连接任何服务器。冒烟测试会把 `%APPDATA%` 重定向到项目内的
`.sandbox-appdata`。

## Reproducibility / 可复现性

Use the pinned versions in `requirements.txt` and `requirements-dev.txt`.
Record the resulting SHA256 in `releases/SHA256SUMS` when producing an official
asset. A build is not considered valid unless its checksum is published with it.

使用 `requirements.txt` 与 `requirements-dev.txt` 中的固定版本可复现构建。
生成正式资产时把 SHA256 写入 `releases/SHA256SUMS`；未发布校验和的构建不视为
有效发布。

## Qt licensing / Qt 许可

PySide6 is linked dynamically. When redistributing the executable, follow the
LGPLv3 obligations summarized in `NOTICE` — especially making the corresponding
Qt source and relinking instructions available.

PySide6 以动态链接方式使用。重新分发可执行文件时须遵守 `NOTICE` 中列出的
LGPLv3 义务，特别是提供对应的 Qt 源码与重新链接方式。
