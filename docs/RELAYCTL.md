# relayctl interface contract / relayctl 接口约定

Relay Manager talks to the Linux host over SSH and runs a small set of
`relayctl` commands. A ready-to-deploy reference implementation is provided in
[`server/relayctl.sh`](../server/relayctl.sh), with setup steps in
[`server/README.md`](../server/README.md). This document describes the exact
contract the client relies on, so a compatible implementation can be written or
adapted if you do not use the reference helper.

Relay Manager 通过 SSH 在 Linux 服务器上调用 `relayctl`。本仓库在
[`server/relayctl.sh`](../server/relayctl.sh) 提供了可直接部署的参考实现，
部署步骤见 [`server/README.md`](../server/README.md)。本文记录客户端依赖的
确切接口约定，便于在不使用参考实现时自行实现或适配兼容版本。

## Commands / 命令

| Client action | Command executed | Required behavior |
| --- | --- | --- |
| status / test | `sudo -n relayctl status` | Read-only. Print status text in the format below. |
| on | `sudo -n relayctl on` | Enable Peer Relay; exit code 0 on success. |
| off | `sudo -n relayctl off --yes` | Disable Peer Relay; `--yes` suppresses interactive confirmation. |
| log | `sudo -n relayctl log 30` | Print the last 30 log lines. |

`sudo -n` means non-interactive: the SSH user must have passwordless sudo for
these commands. The client never sends a password and never stores one.

`sudo -n` 表示非交互执行：SSH 用户需要对这些命令具备免密 sudo 权限。
客户端不发送、也不保存密码。

## status output format / status 输出格式

The parser uses tolerant regular expressions (whitespace flexible, Chinese
labels required). A minimal valid output:

解析使用宽松正则（空白可变，中文标签必需）。最小合法输出示例：

```text
状态      : ON
端口      : UDP 40000
静态端点  : relay.example.com:40000
tailscaled: active=active / 开机自启=enabled
中继会话  : 2
累计转发  : 96421218 bytes / 151414 packets
实时带宽  : 180000 B/s / 120 pkt/s (2秒采样)
CPU/内存  :
3735090  1.5  1.1 41516    02:00:43 /usr/sbin/tailscaled
```

Field mapping / 字段映射：

| Label | Parsed into | Notes |
| --- | --- | --- |
| `状态` | `on` | `ON` → enabled; anything else → disabled. |
| `端口` | `port` | Integer after `UDP`. |
| `静态端点` | `endpoint` | Host or host:port; shown in the UI. |
| `tailscaled` | `active`, `enabled` | Matches `active=(\w+) / 开机自启=(\w+)`. |
| `中继会话` | `sessions` | Integer. |
| `累计转发` | `bytes_total`, `packets_total` | `N bytes / N packets`. |
| `实时带宽` | `bandwidth_bps`, `packet_rate` | `N B/s / N pkt/s`. |
| CPU line | `cpu`, `mem_mb` | `ps`-style row: PID CPU MEM RSS … command; RSS is divided by 1024. |

Missing fields degrade gracefully to zero / placeholder values and mark the
sample as stale after 15 seconds. Unknown extra lines are ignored.

缺失字段会安全降级为 0 / 占位值；超过 15 秒未刷新会标记为数据过期。
其它额外行会被忽略。

## Mock mode / 模拟模式

`python src\main.py --mock` uses a built-in `MockBackend` that implements the
same contract locally. No SSH process is spawned, which makes UI development
and CI verification possible without a server.

`python src\main.py --mock` 使用内置的 `MockBackend` 在本地实现同一约定，
不会启动 SSH 进程，因此无服务器也能进行界面开发与验证。
