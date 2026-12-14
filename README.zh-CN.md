# Relay Manager

> Tailscale Peer Relay 的 Windows 原生桌面管理端。独立 Qt 程序，不是网页套壳。

English | [简体中文](README.zh-CN.md) — 英文为主，本页为辅助翻译

Relay Manager 把远端服务器上 Tailscale Peer Relay 的运行状态与开关操作收进一个轻量 Windows 托盘应用：实时查看会话数、累计流量、CPU / 内存占用与带宽曲线，一键开启或关闭中继。连接测试只执行只读命令，不保存密码，退出客户端不会影响服务器上的中继服务。

## 界面预览

所有截图均在离线模拟模式下生成，不含任何真实服务器地址、密钥或个人配置。

| 深色主题 | 浅色主题 |
| --- | --- |
| ![深色主界面](docs/screenshots/main-dark.png) | ![浅色主界面](docs/screenshots/main-light.png) |

服务器连接设置：

![服务器连接设置](docs/screenshots/settings-server.png)

## 功能

- **中继状态与开关**：运行中 / 已关闭状态一目了然；关闭前二次确认，带忙碌 / 错误 / 失败状态反馈。
- **运行指标**：活跃会话数、累计转发字节与数据包数、中继进程 CPU / 内存、tailscaled 内存占用。
- **实时带宽**：最近 60 秒采样曲线，鼠标悬停显示具体时间点与速率；数据超过 15 秒自动标记为过期。
- **只读连接测试**：仅执行 `relayctl status`，不会开关中继、不修改服务器配置。
- **连接参数可配置**：支持 SSH 别名或「地址 + 端口 + 用户名 + 私钥」两种方式；不保存密码，私钥留在原位置。
- **主题**：深色 / 浅色 / 跟随系统，原生 Windows 标题栏跟随应用主题。
- **系统托盘**：关闭窗口隐藏至托盘，双击托盘图标恢复；托盘菜单可直接开关中继。
- **自动重连**：连接异常时自动重试，界面显示重连次数。
- **客户端开机自启**：可选写入当前用户注册表 Run 项，默认关闭；与服务器 tailscaled 自启无关。
- **单实例**：重复启动会激活已有窗口；跨版本使用固定实例键。
- **离线模拟模式**：`--mock` 参数或设置项，无服务器也可完整体验界面与交互。

## 架构

```
┌──────────────────────────┐   SSH    ┌──────────────────────────┐
│  Relay Manager (Windows) │ ───────▶ │  Linux 服务器            │
│  PySide6 原生 GUI        │  relayctl│  Tailscale Peer Relay    │
│  main.py / relay_client  │ ◀─────── │  tailscaled              │
└──────────────────────────┘  状态文本└──────────────────────────┘
```

- `src/main.py`：界面、交互、托盘、主题、请求调度。
- `src/relay_client.py`：配置读写、SSH 后端、状态解析、模拟后端、自启管理。
- 后端通过 `ssh` 调用远端 `relayctl` 的四个子命令：`status` / `on` / `off` / `log`。服务端工具接口约定见 [RELAYCTL.md](docs/RELAYCTL.md)。

仓库同时在 `server/relayctl.sh` 提供**服务端参考实现**，第三方用户可独立部署完整链路。按 [server/README.md](server/README.md) 操作：安装 Tailscale 1.86+、设置中继端口、添加 `tailscale.com/cap/relay` grant、开放 UDP 端口并安装脚本。脚本不含任何私有地址，全部可配置。没有服务器时可用 `--mock` 体验界面。

## 安装

### 方式一：直接运行（推荐用于体验）

需要 Windows 10 1903+ / Windows 11 与 Python 3.10+。

```bat
git clone <your-repository-url> RelayManager
cd RelayManager
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python src\main.py --mock
```

### 方式二：构建独立 EXE

```bat
pip install -r requirements-dev.txt
pyinstaller RelayManager.spec --noconfirm
```

产物位于 `dist\RelayManager.exe`，单文件、无需安装 Python。`version.txt` 与 `RelayManager.manifest` 提供版本资源和 DPI 感知声明。详见 [BUILD.md](docs/BUILD.md)。

### 方式三：从 Releases 下载

下载发布页提供的 `RelayManager-v1.2.2-win64.zip`，解压后双击 `RelayManager.exe` 即可。校验和见同目录 `SHA256SUMS`。

## 使用

1. 首次启动点击右上角「设置」，在「服务器连接」页填写服务器信息：
   - **SSH 别名（优先）**：已配置 `~/.ssh/config` 时填别名，复用现有密钥。
   - **服务器地址 / 端口 / 用户名 / SSH 私钥路径**：未使用别名时填写，私钥文件保留在原位置。
   - **服务器名称**：仅用于界面显示。
2. 点击「测试连接（只读）」确认 SSH 可用。
3. 保存后主界面开始按设定间隔刷新状态。
4. 用主开关或托盘菜单开启 / 关闭中继；关闭操作需要二次确认。

### 命令行参数

| 参数 | 说明 |
| --- | --- |
| 无 | 按已保存配置连接服务器 |
| `--mock` | 离线模拟模式，不发起任何 SSH 连接 |

### 配置

配置文件：`%APPDATA%\RelayManager\config.json`，日志：`%APPDATA%\RelayManager\relay-manager.log`。

也可使用环境变量预设默认值，便于批量部署：

| 环境变量 | 对应字段 |
| --- | --- |
| `RELAY_SERVER_NAME` | 服务器显示名称 |
| `RELAY_HOST_ALIAS` | SSH 别名 |
| `RELAY_HOST` | 服务器地址 |
| `RELAY_SSH_USER` | SSH 用户名 |
| `RELAY_SSH_PORT` | SSH 端口（默认 22） |
| `RELAY_SSH_KEY` | 私钥文件路径 |

完整配置说明见 [CONFIGURATION.md](docs/CONFIGURATION.md)。

## 开发与测试

```bat
pip install -r requirements-dev.txt
python tests\test_smoke.py
```

测试全程使用模拟后端，不连接服务器、不写真实 `%APPDATA%`（自动重定向到项目内的 `.sandbox-appdata`）。截图生成脚本位于 `scripts\capture_screenshots.py`，同样在沙箱目录中运行。

## 许可证

本项目采用 [MIT 许可证](LICENSE)。第三方依赖的许可证与合规说明见 [NOTICE](NOTICE) 与 [DEPENDENCIES.md](docs/DEPENDENCIES.md)。特别是 PySide6 以 LGPLv3 / GPLv2 / GPLv3 三许可分发，本项目按 LGPLv3 动态链接方式使用，分发时须一并遵守其条款。

本项目不含任何真实服务器地址、账号、密钥或个人身份信息；发布包中的示例值均为 `example.com` 等保留域名或空占位。

## 版本记录

当前版本 V1.2.2。真实版本沿革见 [CHANGELOG.md](CHANGELOG.md)。原始项目未使用 Git，因此开源仓库的初始提交为一次真实的代码导入提交，不含伪造的历史记录。
