# Server-side setup / 服务端部署

Relay Manager is a client. It controls a Tailscale **Peer Relay** on a Linux
host over SSH by running `relayctl`. This directory provides a reference
implementation of that helper so third-party users can deploy the full stack
independently.

Relay Manager 是客户端，通过 SSH 调用 `relayctl` 控制 Linux 主机上的 Tailscale
**Peer Relay**。本目录提供参考实现，使第三方用户可独立部署完整链路。

## What you need / 前置条件

Per the official [Tailscale Peer Relays documentation](https://tailscale.com/kb/1591/peer-relays):

根据 Tailscale 官方 Peer Relays 文档：

- Tailscale **1.86+** on the relay host and on client devices.
- A tailnet with Owner / Admin / Network admin access to add a `grants` policy.
- At least one configurable UDP port reachable from tailnet peers (default `40000`).
- An SSH account on the host with passwordless sudo for `relayctl` only.

## Steps / 步骤

1. Install and authenticate Tailscale on the Linux host, then set the relay port:

```bash
sudo tailscale set --relay-server-port=40000
```

2. Add a grant in the Tailscale admin console (JSON editor) so clients may use
   the relay. Example, replace tags with your own:

```json
{
  "grants": [
    {
      "src": ["tag:clients"],
      "dst": ["tag:relays"],
      "app": { "tailscale.com/cap/relay": [] }
    }
  ]
}
```

3. Open the UDP port in your firewall / cloud security group (e.g. ufw):

```bash
sudo ufw allow 40000/udp
```

4. Install the reference helper:

```bash
sudo install -m 0755 server/relayctl.sh /usr/local/bin/relayctl
```

5. Verify from the host:

```bash
relayctl status
tailscale status | grep peer-relay
```

6. In the Windows client, fill in SSH alias (or host + port + user + key path)
   in Settings → Server connection and run the read-only connection test.

## Optional configuration / 可选配置

The helper reads these environment variables (set them in the sudoers command
or a wrapper). No private address is baked into the script.

脚本不含任何私有地址，可通过环境变量配置：

| Variable | Meaning | Default |
| --- | --- | --- |
| `RELAY_PORT` | UDP relay port | `40000` |
| `RELAY_STATIC_ENDPOINT` | Advertised endpoint(s), `ip:port` | empty (auto-discover) |
| `RELAY_LOG` | Log path | `/var/log/relayctl.log` |
| `TAILSCALE_BIN` | tailscale binary path | auto-detect |

When `RELAY_STATIC_ENDPOINT` is empty, Tailscale auto-discovers endpoints —
suitable for hosts with a public IP. Set it only when behind port forwarding
or a load balancer. Official syntax:

```bash
tailscale set --relay-server-port=40000 \
  --relay-server-static-endpoints="192.0.2.2:40000"
```

## Design notes / 设计说明

- `on` / `off` only change relay parameters. They never modify login state,
  ACL grants, node tags or firewall rules, so toggling needs no re-authorization.
- `status` output matches the parser in `src/relay_client.py`. See
  `docs/RELAYCTL.md` for the exact field contract.
- The 2-second bandwidth sample reads `tailscale metrics print`; some Tailscale
  builds may not expose these counters, in which case values fall back to 0.
- Disable requires an explicit `--yes` or interactive confirmation to avoid
  accidental relay shutdown.

This reference implementation was derived from a real deployment helper and
generalized. It has been syntax-checked but **not executed against a live
server from this repository** — verify on your own test host before production.

本参考实现由真实部署脚本通用化而来，已通过语法检查，但**未在本仓库针对真实
服务器执行验证**；上线前请在自有测试主机确认。
