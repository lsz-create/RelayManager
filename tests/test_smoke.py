"""离线模拟测试：不连接服务器、不写真实 APPDATA，仅验证界面与逻辑。"""
import os
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
os.environ["APPDATA"] = str(ROOT / ".sandbox-appdata")
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtCore import QTimer, Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

import main  # noqa: E402
from relay_client import (  # noqa: E402
    DEFAULT_CONFIG, IS_WINDOWS, MockBackend, SSHBackend, connection_signature,
    parse_status, test_connection, _silent_kwargs,
)

SAMPLE = """状态      : ON
端口      : UDP 40000
静态端点  : relay.example.com:40000
tailscaled: active=active / 开机自启=enabled
中继会话  : 2
累计转发  : 96421218 bytes / 151414 packets
实时带宽  : 180000 B/s / 120 pkt/s (2秒采样)
CPU/内存  :
3735090  1.5  1.1 41516    02:00:43 /usr/sbin/tailscaled
"""


def test_parse() -> None:
    s = parse_status(SAMPLE)
    assert s.on and s.port == 40000 and s.sessions == 2
    assert s.bytes_total == 96421218 and s.bandwidth_bps == 180000
    assert s.mem_mb == 40 and s.enabled == "enabled"
    print("PASS parse_status")


def test_mock_backend() -> None:
    b = MockBackend(dict(DEFAULT_CONFIG))
    ok, out = b.run("status")
    assert ok and parse_status(out).on
    ok, out = b.run("off")
    assert ok and not parse_status(b.run("status")[1]).on
    ok, out = b.run("on")
    assert ok and parse_status(b.run("status")[1]).on
    print("PASS mock backend on/off")


def test_silent_subprocess() -> None:
    kw = _silent_kwargs()
    if IS_WINDOWS:
        assert kw.get("creationflags") == 0x08000000
        assert kw.get("startupinfo") is not None
        assert kw.get("stdin") is not None
    captured = {}

    def fake_run(cmd, **kwargs):
        captured.update(kwargs)
        captured["cmd"] = cmd
        return type("P", (), {"returncode": 0, "stdout": "status-ok", "stderr": ""})()

    with patch("relay_client.subprocess.run", fake_run):
        ok, out = SSHBackend(dict(DEFAULT_CONFIG)).run("status")
    assert ok and out == "status-ok"
    if IS_WINDOWS:
        assert captured.get("creationflags") == 0x08000000
        assert captured.get("startupinfo") is not None
        assert "cmd.exe" not in " ".join(captured["cmd"]).lower()
        assert "powershell" not in " ".join(captured["cmd"]).lower()
    print("PASS silent subprocess (CREATE_NO_WINDOW / STARTUPINFO / no shell)")


def test_no_refresh_pileup() -> None:
    cfg = dict(DEFAULT_CONFIG)
    cfg["mock"] = True
    app = QApplication.instance() or QApplication(sys.argv)
    w = main.MainWindow(cfg)
    calls: list[str] = []
    with patch("main.local_log"):
        w.request.disconnect()
        w.request.connect(lambda a: calls.append(a))
        for _ in range(12):
            w.refresh()
        assert calls == ["status"], calls
        w._on_result("status", True, SAMPLE)
        for _ in range(12):
            w.refresh()
        assert calls == ["status", "status"], calls
        w._on_result("status", True, SAMPLE)
        w._request("off")
        assert calls[-1] == "off"
        w._request("on")
        assert w.pending == "on"
        w._on_result("off", True, "ok")
        assert w.pending == "on"
        w._on_result("log", True, "log line")
        assert calls[-1] == "on"
    w.timer.stop()
    w.retry_timer.stop()
    w.theme_timer.stop()
    w.thread.quit()
    w.thread.wait(2000)
    print("PASS no duplicate in-flight refresh / pending action")


def test_switch_states() -> None:
    cfg = dict(DEFAULT_CONFIG)
    cfg["mock"] = True
    app = QApplication.instance() or QApplication(sys.argv)
    w = main.MainWindow(cfg)
    with patch("main.local_log"):
        w.request.disconnect()
        w.request.connect(lambda _a: None)
        w._request("on")
        assert w.switch_state == "busy" and not w.toggle.isEnabled()
        w._on_result("on", False, "simulated failure")
        assert w.switch_state == "failed" and w.toggle.isEnabled()
        w._on_result("status", False, "simulated disconnect")
        assert w.switch_state == "error" and not w.toggle.isEnabled()
        w._on_result("status", True, SAMPLE)
        assert w.switch_state == "normal" and w.toggle.isEnabled()
    w.busy_timer.stop()
    w.timer.stop()
    w.retry_timer.stop()
    w.stale_timer.stop()
    w.theme_timer.stop()
    w.thread.quit()
    w.thread.wait(2000)
    print("PASS switch busy/error/failed states")


def test_settings() -> None:
    cfg = dict(DEFAULT_CONFIG)
    cfg["mock"] = True
    app = QApplication.instance() or QApplication(sys.argv)

    dlg = main.SettingsDialog(cfg, "enabled")
    assert dlg.windowTitle() == "设置"
    assert dlg.tabs.count() == 4
    values = dlg.values()
    for key in ("server_name", "host_alias", "hostname", "port", "user", "key_path",
                "refresh_sec", "theme", "autostart", "hide_on_close",
                "auto_reconnect", "start_minimized", "mock"):
        assert key in values, key
    assert values["refresh_sec"] in (3, 5, 10, 30)
    # 恢复默认
    dlg.alias.setText("wrong")
    dlg._restore_defaults()
    assert dlg.alias.text() == DEFAULT_CONFIG["host_alias"]
    assert not dlg.autostart.isChecked()
    assert dlg.hide_on_close.isChecked() and dlg.auto_reconnect.isChecked()
    print("PASS settings dialog tabs / defaults / fields")

    ok, msg = test_connection(dict(DEFAULT_CONFIG, mock=True))
    assert ok and "只读" in msg
    print("PASS connection test is read-only")

    sig1 = connection_signature(cfg)
    cfg2 = dict(cfg, host_alias="other")
    assert connection_signature(cfg2) != sig1
    cfg3 = dict(cfg, theme="light")
    assert connection_signature(cfg3) == sig1
    print("PASS connection signature detects SSH changes only")


def test_gui() -> None:
    cfg = dict(DEFAULT_CONFIG)
    cfg["mock"] = True
    app = QApplication.instance() or QApplication(sys.argv)
    w = main.MainWindow(cfg)
    w.show()
    w.refresh()
    QTimer.singleShot(2200, app.quit)
    app.exec()
    assert w.status.on
    assert w.session_value.text() == "0"
    assert "开机自启" in w.auto_label.text()
    assert "运行中" in w.state_label.text()
    assert w.toggle.isChecked()
    assert "[错误]" not in w.log_text.toPlainText()
    assert "峰值" in w.chart_meta.text()
    assert not (w.windowFlags() & Qt.FramelessWindowHint)

    assert w.log_text.isHidden()
    w.log_header.clicked.emit()
    assert not w.log_text.isHidden()
    w.log_header.clicked.emit()

    w.cfg["theme"] = "light"
    w._apply_theme()
    assert "#FFFFFF" in QApplication.instance().styleSheet()
    w.cfg["theme"] = "dark"
    w._apply_theme()
    assert "#23252B" in QApplication.instance().styleSheet()

    w.timer.stop()
    w.retry_timer.stop()
    w.theme_timer.stop()
    w.thread.quit()
    w.thread.wait(2000)
    print("PASS GUI mock smoke / theme / log collapse")


if __name__ == "__main__":
    test_parse()
    test_mock_backend()
    test_silent_subprocess()
    test_no_refresh_pileup()
    test_switch_states()
    test_settings()
    test_gui()
    print("ALL MOCK TESTS PASSED")
