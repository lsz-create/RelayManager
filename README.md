# Relay Manager

> A native Windows desktop manager for Tailscale Peer Relay. Built with Qt — not a web wrapper.

[简体中文](README.zh-CN.md) | English

Relay Manager brings the state and controls of a remote Tailscale Peer Relay into a small Windows tray application: live session count, traffic totals, CPU / memory usage and a bandwidth chart, plus one-click relay on/off. The connection test is read-only, no passwords are stored, and quitting the client never touches the relay on the server.

## Screenshots

All screenshots were captured in offline mock mode and contain no real server address, key, or personal configuration.

| Dark theme | Light theme |
| --- | --- |
| ![Dark main window](docs/screenshots/main-dark.png) | ![Light main window](docs/screenshots/main-light.png) |

Server connection settings:

![Server connection settings](docs/screenshots/settings-server.png)

## Features

- **Relay state and switch**: ON / OFF at a glance, confirmation before shutdown, with busy / error / failed feedback.
- **Runtime metrics**: active sessions, forwarded bytes and packets, relay process CPU / memory, tailscaled memory.
- **Live bandwidth**: last 60 seconds of samples, per-point tooltip, automatic stale marking after 15 seconds.
- **Read-only connection test**: runs `relayctl status` only; never toggles the relay or changes server configuration.
- **Configurable connection**: SSH alias, or host + port + user + private key path. No passwords stored; keys stay in place.
- **Themes**: dark / light / follow system, with the native Windows title bar following the app theme.
- **System tray**: close-to-tray, double-click to restore, relay on/off directly from the tray menu.
- **Auto reconnect**: retries on connection errors and shows the retry count.
- **Client autostart**: optional HKCU Run entry, disabled by default; independent of server-side tailscaled autostart.
- **Single instance**: a second launch activates the existing window; a stable instance key is used across versions.
- **Offline mock mode**: `--mock` flag or settings checkbox for a full UI walkthrough without a server.

## Architecture

```
┌──────────────────────────┐   SSH    ┌──────────────────────────┐
│  Relay Manager (Windows) │ ───────▶ │  Linux host              │
│  Native Qt GUI           │ relayctl│  Tailscale Peer Relay    │
│  main.py / relay_client  │ ◀─────── │  tailscaled              │
└──────────────────────────┘  status  └──────────────────────────┘
```

- `src/main.py`: UI, interaction, tray, themes, request scheduling.
- `src/relay_client.py`: config I/O, SSH backend, status parser, mock backend, autostart handling.
- The backend calls four remote `relayctl` subcommands over `ssh`: `status` / `on` / `off` / `log`. The server-side command contract is documented in [RELAYCTL.md](docs/RELAYCTL.md).

The repository also ships a **reference server helper** in `server/relayctl.sh`, so third-party users can deploy the complete stack independently. Follow [server/README.md](server/README.md): install Tailscale 1.86+, set the relay port, add the `tailscale.com/cap/relay` grant, open the UDP port, and install the helper. No private address is baked in — all values are configurable. Without a server you can still explore the full UI with `--mock`.

## Installation

### Option 1: Run from source

Requires Windows 10 1903+ / Windows 11 and Python 3.10+.

```bat
git clone <your-repository-url> RelayManager
cd RelayManager
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python src\main.py --mock
```

### Option 2: Build a standalone EXE

```bat
pip install -r requirements-dev.txt
pyinstaller RelayManager.spec --noconfirm
```

The single-file executable is produced at `dist\RelayManager.exe`. Version resources and DPI awareness come from `version.txt` and `RelayManager.manifest`. See [BUILD.md](docs/BUILD.md).

### Option 3: Download a release

Download `RelayManager-v1.2.2-win64.zip` from the Releases page, extract it, and run `RelayManager.exe`. Checksums are in `SHA256SUMS`.

## Usage

1. On first launch, open the gear icon (Settings) and fill in the **Server connection** tab:
   - **SSH alias (preferred)**: use an existing `~/.ssh/config` alias to reuse its key.
   - **Host / port / user / private key path**: used when no alias is set; the key file stays where it is.
   - **Server name**: display label only.
2. Click **Test connection (read-only)** to verify SSH access.
3. Save; the main window starts polling at the configured interval.
4. Toggle the relay from the main switch or tray menu. Shutdown requires confirmation.

### Command line

| Argument | Description |
| --- | --- |
| none | Connect using saved configuration |
| `--mock` | Offline mock mode; no SSH connection is made |

### Configuration

Config: `%APPDATA%\RelayManager\config.json` — Log: `%APPDATA%\RelayManager\relay-manager.log`.

Environment variables can preset defaults for fleet deployment:

| Variable | Field |
| --- | --- |
| `RELAY_SERVER_NAME` | Display name |
| `RELAY_HOST_ALIAS` | SSH alias |
| `RELAY_HOST` | Server address |
| `RELAY_SSH_USER` | SSH user |
| `RELAY_SSH_PORT` | SSH port (default 22) |
| `RELAY_SSH_KEY` | Private key path |

See [CONFIGURATION.md](docs/CONFIGURATION.md) for the full reference.

## Development and tests

```bat
pip install -r requirements-dev.txt
python tests\test_smoke.py
```

Tests use the mock backend exclusively: no server connection and no writes to the real `%APPDATA%` (automatically redirected to `.sandbox-appdata` inside the project). The screenshot generator is `scripts\capture_screenshots.py` and is sandboxed the same way.

## License

Released under the [MIT License](LICENSE). Third-party license notes are in [NOTICE](NOTICE) and [DEPENDENCIES.md](docs/DEPENDENCIES.md). PySide6 is distributed under LGPLv3 / GPLv2 / GPLv3; this project uses the LGPLv3 dynamic-linking option and its obligations apply when redistributing the binary.

No real server addresses, accounts, keys, or personal identity data are included. All sample values are reserved domains such as `example.com` or empty placeholders.

## Version history

Current version: V1.2.2. See [CHANGELOG.md](CHANGELOG.md). The original project did not use Git, so the repository's initial commit is a genuine source import — no fabricated history.
