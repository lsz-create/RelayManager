"""Relay Manager 后端：SSH 复用 relayctl，含离线模拟模式。"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

IS_WINDOWS = sys.platform == "win32"
if IS_WINDOWS:
    import winreg
    CREATE_NO_WINDOW = 0x08000000
    STARTF_USESHOWWINDOW = 0x00000001
    SW_HIDE = 0


def _windows_ssh_exe() -> str:
    """定位真正的控制台版 ssh.exe，避开 Microsoft.Windows.AppExecutionAlias 弹窗别名。"""
    candidates: list[str] = []
    try:
        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\ssh.exe",
        ) as k:
            candidates.append(winreg.QueryValueEx(k, None)[0])
    except OSError:
        pass
    windir = os.getenv("WINDIR", r"C:\Windows")
    candidates += [
        os.path.join(windir, "System32", "OpenSSH", "ssh.exe"),
        os.path.join(os.getenv("ProgramFiles", r"C:\Program Files"), "OpenSSH-Win64", "ssh.exe"),
    ]
    for p in candidates:
        if p and Path(p).is_file():
            return p
    return "ssh"


def _silent_kwargs() -> dict:
    """Windows 下所有子进程静默执行：CREATE_NO_WINDOW + STARTUPINFO/SW_HIDE。"""
    if not IS_WINDOWS:
        return {}
    si = subprocess.STARTUPINFO()
    si.dwFlags |= STARTF_USESHOWWINDOW
    si.wShowWindow = SW_HIDE
    return {
        "startupinfo": si,
        "creationflags": CREATE_NO_WINDOW,
        "stdin": subprocess.DEVNULL,
    }


APP_NAME = "RelayManager"
APPDATA = Path(os.getenv("APPDATA", str(Path.home()))) / APP_NAME
CONFIG_PATH = APPDATA / "config.json"
LOCAL_LOG_PATH = APPDATA / "relay-manager.log"


def _official_exe() -> str:
    """当前客户端可执行文件：打包后为 exe 自身，源码运行回退到项目根目录。"""
    if getattr(sys, "frozen", False):
        return sys.executable
    return str(Path(__file__).resolve().parent.parent / f"{APP_NAME}.exe")


# 快捷方式与开机自启指向实际安装位置，不硬编码任何个人路径
OFFICIAL_EXE = _official_exe()
AUTOSTART_KEY = APP_NAME
RUN_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"


def is_autostart() -> bool:
    """客户端开机自启状态（默认关闭；与服务器 tailscaled 自启无关）。"""
    if not IS_WINDOWS:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_REG_PATH) as k:
            value, _ = winreg.QueryValueEx(k, AUTOSTART_KEY)
            return bool(value)
    except OSError:
        return False


def set_autostart(enabled: bool) -> tuple[bool, str]:
    """开启/关闭客户端开机自启；仅操作 HKCU Run 项，不触碰服务器。"""
    if not IS_WINDOWS:
        return False, "仅 Windows 支持客户端开机自启"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_REG_PATH, 0, winreg.KEY_SET_VALUE) as k:
            if enabled:
                if not Path(OFFICIAL_EXE).is_file():
                    return False, f"正式版 EXE 不存在：{OFFICIAL_EXE}"
                winreg.SetValueEx(
                    k, AUTOSTART_KEY, 0, winreg.REG_SZ, f'"{OFFICIAL_EXE}"'
                )
            else:
                try:
                    winreg.DeleteValue(k, AUTOSTART_KEY)
                except FileNotFoundError:
                    pass
        return True, "已启用" if enabled else "已关闭"
    except OSError as exc:
        return False, str(exc)


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


# 全部为通用占位值；可用环境变量预设，或在设置窗口填写并保存到 config.json。
# 环境变量：RELAY_SERVER_NAME / RELAY_HOST_ALIAS / RELAY_HOST /
#           RELAY_SSH_USER / RELAY_SSH_PORT / RELAY_SSH_KEY
DEFAULT_CONFIG = {
    "server_name": os.getenv("RELAY_SERVER_NAME", "My Relay Server"),
    "host_alias": os.getenv("RELAY_HOST_ALIAS", ""),
    "hostname": os.getenv("RELAY_HOST", ""),
    "user": os.getenv("RELAY_SSH_USER", ""),
    "port": _env_int("RELAY_SSH_PORT", 22),
    "key_path": os.getenv("RELAY_SSH_KEY", ""),
    "mock": False,
    "refresh_sec": 3,
    "theme": "dark",  # dark / light / system
    "autostart": False,  # 客户端开机自启，默认关闭；以注册表 Run 项为准
    "hide_on_close": True,  # 关闭窗口时隐藏至托盘
    "auto_reconnect": True,  # 连接异常自动重连
    "start_minimized": False,  # 启动时最小化至托盘
}


def connection_signature(cfg: dict) -> tuple:
    """SSH 连接参数签名，用于判断是否需要安全重连。"""
    return (
        cfg.get("host_alias", "").strip(), cfg.get("hostname", "").strip(),
        int(cfg.get("port", 22)), cfg.get("user", "").strip(),
        cfg.get("key_path", "").strip(), bool(cfg.get("mock")),
    )


def load_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    try:
        if CONFIG_PATH.exists():
            cfg.update(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
    except Exception:
        pass
    return cfg


def save_config(cfg: dict) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def local_log(line: str) -> None:
    LOCAL_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LOCAL_LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {line}\n")


@dataclass
class Status:
    on: bool = False
    port: int = 0
    endpoint: str = ""
    active: str = ""
    enabled: str = ""
    sessions: int = 0
    bytes_total: int = 0
    packets_total: int = 0
    bandwidth_bps: int = 0
    packet_rate: int = 0
    cpu: float = 0.0
    mem_mb: int = 0
    raw: str = ""


def parse_status(text: str) -> Status:
    s = Status(raw=text)
    m = re.search(r"状态\s*:\s*(\w+)", text)
    s.on = bool(m and m.group(1).upper() == "ON")
    m = re.search(r"端口\s*:\s*UDP\s+(\d+)", text)
    s.port = int(m.group(1)) if m else 0
    m = re.search(r"静态端点\s*:\s*(\S+)", text)
    s.endpoint = m.group(1) if m else ""
    m = re.search(r"active=(\w+)\s*/\s*开机自启=(\w+)", text)
    if m:
        s.active, s.enabled = m.group(1), m.group(2)
    m = re.search(r"中继会话\s*:\s*(\d+)", text)
    s.sessions = int(m.group(1)) if m else 0
    m = re.search(r"累计转发\s*:\s*(\d+) bytes / (\d+) packets", text)
    if m:
        s.bytes_total, s.packets_total = int(m.group(1)), int(m.group(2))
    m = re.search(r"实时带宽\s*:\s*(\d+) B/s / (\d+) pkt/s", text)
    if m:
        s.bandwidth_bps, s.packet_rate = int(m.group(1)), int(m.group(2))
    m = re.search(r"^\s*\d+\s+([\d.]+)\s+([\d.]+)\s+(\d+)\s+\S+", text, re.M)
    if m:
        s.cpu, s.mem_mb = float(m.group(1)), int(int(m.group(3)) / 1024)
    return s


class SSHBackend:
    def __init__(self, cfg: dict):
        self.cfg = cfg

    def _base(self) -> list[str]:
        args = [_windows_ssh_exe() if IS_WINDOWS else "ssh",
                "-o", "BatchMode=yes", "-o", "ConnectTimeout=8",
                "-o", "StrictHostKeyChecking=accept-new",
                "-o", "LogLevel=ERROR"]
        alias = self.cfg.get("host_alias", "").strip()
        if alias:
            args.append(alias)
        else:
            key = self.cfg.get("key_path", "").strip()
            if key:
                args += ["-i", key]
            args += ["-p", str(self.cfg.get("port", 22)),
                     f"{self.cfg.get('user', '')}@{self.cfg.get('hostname', '')}"]
        return args

    def run(self, action: str) -> tuple[bool, str]:
        cmd_map = {
            "status": "sudo -n relayctl status",
            "on": "sudo -n relayctl on",
            "off": "sudo -n relayctl off --yes",
            "log": "sudo -n relayctl log 30",
            "test": "sudo -n relayctl status",  # 连接测试仅执行只读命令
        }
        remote = cmd_map.get(action)
        if not remote:
            return False, f"未知操作: {action}"
        try:
            proc = subprocess.run(
                self._base() + [remote],
                capture_output=True, text=True, timeout=20, encoding="utf-8", errors="replace",
                **_silent_kwargs(),
            )
        except subprocess.TimeoutExpired:
            return False, "SSH 连接超时"
        except FileNotFoundError:
            return False, "未找到 ssh 客户端，请安装 OpenSSH"
        if proc.returncode != 0:
            return False, (proc.stderr or proc.stdout or f"SSH 退出码 {proc.returncode}").strip()
        return True, proc.stdout.strip()


class MockBackend:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.on = True
        self.sessions = 0
        self.bytes_total = int(133.7 * 1024 * 1024)
        self.packets_total = 244_229
        self.t = 0
        self.logs = [
            "2026-01-01 00:00:00 [demo] relayctl installed",
            "2026-01-01 00:00:01 [demo] ENABLE done port=40000 endpoint=relay.example.com:40000",
        ]

    def run(self, action: str) -> tuple[bool, str]:
        if action == "status":
            self.t += 1
            bw = pr = 0
            sessions = self.sessions if self.on else 0
            text = (
                "===== Peer Relay demo-server =====\n"
                f"状态      : {'ON' if self.on else 'OFF (relay port=none)'}\n"
                f"端口      : UDP {40000 if self.on else 0}\n"
                "静态端点  : relay.example.com:40000\n"
                "tailscaled: active=active / 开机自启=enabled\n"
                f"中继会话  : {sessions}\n"
                f"累计转发  : {self.bytes_total} bytes / {self.packets_total} packets\n"
                f"实时带宽  : {bw} B/s / {pr} pkt/s (2秒采样)\n"
                "CPU/内存  :\n"
                "3735090  0.1  1.1 43008    02:00:43 /usr/sbin/tailscaled\n"
                "               total        used        free\n"
                "Mem:            3659         868         354\n"
            )
            return True, text
        if action == "on":
            self.on = True
            self.logs.append("本地模拟: ENABLE done")
            return True, "已开启 Peer Relay（模拟）"
        if action == "off":
            self.on = False
            self.logs.append("本地模拟: DISABLE done")
            return True, "已关闭 Peer Relay（模拟）"
        if action == "log":
            return True, "\n".join(self.logs[-30:])
        if action == "test":
            return True, "连接成功（模拟）：SSH 只读命令 relayctl status 执行正常"
        return False, f"未知操作: {action}"


def make_backend(cfg: dict):
    return MockBackend(cfg) if cfg.get("mock") else SSHBackend(cfg)


def test_connection(cfg: dict) -> tuple[bool, str]:
    """用给定配置执行只读连接测试（relayctl status），不修改任何服务器状态。"""
    ok, out = make_backend(cfg).run("test")
    if not ok:
        return False, f"连接失败：{out[:200]}"
    return True, "连接成功：SSH 可用，relayctl 只读命令执行正常"
