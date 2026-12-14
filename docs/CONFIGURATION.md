# Configuration / 配置说明

## Files / 文件位置

| Item | Path |
| --- | --- |
| Config / 配置 | `%APPDATA%\RelayManager\config.json` |
| Log / 日志 | `%APPDATA%\RelayManager\relay-manager.log` |
| Autostart / 自启 | `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` → `RelayManager` |

The application never writes outside these locations. The private key file is
only read by the `ssh` process at its original path; it is never copied or
stored in the config.

程序只在这些位置写入。私钥文件仍由 `ssh` 进程在原路径读取，不会复制到配置中。

## Fields / 字段

| Field | Default | Description |
| --- | --- | --- |
| `server_name` | `My Relay Server` | Display label only. |
| `host_alias` | `""` | SSH alias from `~/.ssh/config`; takes priority over host fields. |
| `hostname` | `""` | Server address, used when no alias is set. |
| `user` | `""` | SSH user. |
| `port` | `22` | SSH port. |
| `key_path` | `""` | Private key path; leave empty to use SSH defaults / agent. |
| `mock` | `false` | Offline simulation, no SSH connection. |
| `refresh_sec` | `3` | Poll interval; allowed values 3 / 5 / 10 / 30. |
| `theme` | `dark` | `dark` / `light` / `system`. |
| `autostart` | `false` | Client autostart (HKCU Run), disabled by default. |
| `hide_on_close` | `true` | Hide to tray on window close. |
| `auto_reconnect` | `true` | Retry after connection errors. |
| `start_minimized` | `false` | Start minimized to tray. |

## Environment overrides / 环境变量预设

Defaults can be preset before first launch, useful for unattended deployment.
Values are read once at process start; the settings window can still override
and persist them to `config.json`.

可在首次启动前预设默认值，适用于批量部署。进程启动时读取一次；设置窗口仍可
覆盖并保存到 `config.json`。

| Variable | Field |
| --- | --- |
| `RELAY_SERVER_NAME` | `server_name` |
| `RELAY_HOST_ALIAS` | `host_alias` |
| `RELAY_HOST` | `hostname` |
| `RELAY_SSH_USER` | `user` |
| `RELAY_SSH_PORT` | `port` |
| `RELAY_SSH_KEY` | `key_path` |

Example / 示例：

```bat
set RELAY_HOST=relay.example.com
set RELAY_SSH_USER=relayadmin
set RELAY_SSH_KEY=%USERPROFILE%\.ssh\id_ed25519
python src\main.py
```

## Connection modes / 连接方式

1. **Alias mode**: set `host_alias` to an entry in `~/.ssh/config`. The client
   runs `ssh <alias> <remote-command>` and reuses that entry's key, user and port.
2. **Explicit mode**: leave `host_alias` empty and fill `hostname`, `port`,
   `user`, `key_path`. The client runs
   `ssh -i <key> -p <port> <user>@<host> <remote-command>`.

In both modes SSH options `BatchMode=yes`, `ConnectTimeout=8`,
`StrictHostKeyChecking=accept-new` and `LogLevel=ERROR` are applied. On Windows
the real console `ssh.exe` is resolved to avoid the App Execution Alias popup.

两种方式都会附加 SSH 选项 `BatchMode=yes`、`ConnectTimeout=8`、
`StrictHostKeyChecking=accept-new`、`LogLevel=ERROR`。Windows 下会定位真正的
控制台版 `ssh.exe`，避开应用执行别名弹窗。

## Safety / 安全边界

- Connection test runs only `relayctl status`.
- No password is accepted or stored.
- Closing or quitting the client never changes the relay state on the server.
- Autostart only writes the current user's Run key and points to the actual
  executable path, resolved at runtime.
