# Security policy / 安全策略

## Supported versions / 支持版本

| Version | Supported |
| --- | --- |
| V1.2.x | Yes |
| < V1.2 | No |

## Reporting a vulnerability / 报告漏洞

Please use the repository's private vulnerability reporting channel
(Security → Report a vulnerability). **Do not** open a public issue for
security details. Include affected version, reproduction steps and impact.

请使用仓库的私有漏洞报告入口（Security → Report a vulnerability）。
**不要**在公开 Issue 中披露漏洞细节。请附上受影响版本、复现步骤与影响范围。

## What is in scope / 范围

- Command injection through configuration values.
- Unintended relay state changes from read-only operations.
- Leakage of private keys or configuration to logs / UI.
- Insecure handling of autostart registry entries.

## Out of scope / 不在范围

- Vulnerabilities in the server-side Tailscale Peer Relay deployment.
- Vulnerabilities in `relayctl`, which is not part of this repository.
- Issues that require the reporter to already have SSH access to a host.

## Design boundaries / 设计边界

- The client never accepts or stores passwords; SSH authentication uses keys
  or an SSH agent only.
- The connection test runs `relayctl status` only.
- Closing or quitting the client does not change relay state on the server.
- Subprocesses are created without a shell, with `CREATE_NO_WINDOW` on Windows.
- No real server address, account or key is shipped in the repository.
