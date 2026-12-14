# Dependencies / 依赖与许可兼容性

Versions below were read from the installed package metadata in the original
development environment (Python 3.13.14, Windows, 2026-12), not guessed.

以下版本读取自原始开发环境已安装包的元数据（Python 3.13.14 / Windows / 2026-12），
非推测。

## Direct dependencies / 直接依赖

| Package | Version | Purpose | License | MIT compatibility |
| --- | --- | --- | --- | --- |
| PySide6 | 6.12.1 | GUI framework | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only | Compatible when used under LGPLv3 with dynamic linking and its notices honored. |
| PyInstaller | 6.22.3 | Build standalone EXE | GPLv2-or-later with special exception | Compatible; the exception explicitly allows bundling applications under other licenses. |

## Transitive / build-time components / 间接与构建期组件

| Package | Version | License | Notes |
| --- | --- | --- | --- |
| shiboken6 | 6.12.1 | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only | PySide6 binding runtime; LGPLv3 option. |
| PySide6_Essentials / Addons / Pdf / WebEngine | 6.12.1 / 6.12.1.140 | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only | Only QtCore/QtGui/QtWidgets/QtNetwork are imported, all in Essentials. |
| pyinstaller-hooks-contrib | 2026.10 | GPL-2.0-or-later (standard hooks); Apache-2.0 (runtime hooks) | Build-time only. |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause | Permissive. |
| altgraph | 0.17.5 | MIT | Permissive. |
| pefile | 2024.8.26 | MIT | Permissive. |
| pywin32-ctypes | 0.2.3 | BSD-3-Clause | Permissive. |
| Pillow | 13.0.0 | MIT-CMU | Helper scripts only (icon, screenshots). |
| setuptools | 84.2.1 | MIT | Build environment only. |

## Compatibility conclusion / 兼容性结论

- The project's own code can be released under **MIT**.
- PySide6's LGPLv3 option permits MIT code to use it via dynamic linking. The
  redistributed binary must ship Qt as separate DLLs (PyInstaller does), keep
  Qt notices, and provide access to the corresponding Qt source and relinking
  route per LGPLv3 sections 4-6.
- PyInstaller's GPL exception permits using it as a build tool without
  imposing GPL on the bundled application.
- No GPL-only library is linked into the application. `pyinstaller-hooks-contrib`
  standard hooks are GPLv2-or-later but are build-time tooling, not linked code.
- If you prefer to avoid LGPL obligations entirely, the alternative is a
  GPL-3.0-or-later license for the whole application, which is compatible with
  PySide6's GPLv3 option but will require derivative works to be GPL as well.

项目自身代码可按 **MIT** 发布。PySide6 的 LGPLv3 选项允许 MIT 代码动态链接使用；
分发二进制时需随附 Qt DLL、保留声明，并按 LGPLv3 第 4-6 条提供对应 Qt 源码与
重新链接方式。PyInstaller 的例外条款允许其作为构建工具而不传染应用许可。
应用未链接任何仅 GPL 的库。

## Verification / 核验方式

```bat
python -c "from importlib.metadata import distributions; [print(d.metadata['Name'], d.version, d.metadata.get('License-Expression') or d.metadata.get('License')) for d in distributions()]"
```

Regenerate this table whenever dependency versions change.
依赖版本变化时请重新生成本表。
