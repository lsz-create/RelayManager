"""生成文档截图：全程 mock 模式，不连接任何服务器，不写真实 APPDATA。"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
# 沙箱化配置与日志目录，避免触碰本机真实 RelayManager 数据
os.environ["APPDATA"] = str(ROOT / ".sandbox-appdata")
sys.path.insert(0, str(SRC))
os.environ.setdefault("QT_QPA_PLATFORM", "windows")

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import main  # noqa: E402
import relay_client  # noqa: E402
from relay_client import DEFAULT_CONFIG  # noqa: E402

# 实际读写仍留在发布目录沙箱内；“关于”页只显示中性演示路径。
# 这样截图不会暴露本机用户名、姓名或安装路径。
DEMO_DIR = Path(r"C:\RelayManagerDemo")
relay_client.CONFIG_PATH = DEMO_DIR / "config.json"
relay_client.LOCAL_LOG_PATH = DEMO_DIR / "relay-manager.log"
relay_client.OFFICIAL_EXE = str(DEMO_DIR / "RelayManager.exe")
main.CONFIG_PATH = relay_client.CONFIG_PATH
main.LOCAL_LOG_PATH = relay_client.LOCAL_LOG_PATH
main.OFFICIAL_EXE = relay_client.OFFICIAL_EXE
assert str(main.CONFIG_PATH.parent) == str(DEMO_DIR)
assert str(main.LOCAL_LOG_PATH.parent) == str(DEMO_DIR)
assert main.OFFICIAL_EXE == str(DEMO_DIR / "RelayManager.exe")

OUT = ROOT / "docs" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)


def _stop(window, app) -> None:
    for timer in (window.timer, window.retry_timer, window.stale_timer,
                  window.theme_timer, window.busy_timer):
        timer.stop()
    window.thread.quit()
    window.thread.wait(2000)
    app.quit()


def capture() -> None:
    app = QApplication(sys.argv)
    app.setWindowIcon(main.app_icon())
    cfg = dict(DEFAULT_CONFIG, mock=True, theme="dark")
    window = main.MainWindow(cfg)
    window.show()

    def shot_main() -> None:
        window.grab().save(str(OUT / "main-dark.png"))
        window.cfg["theme"] = "light"
        window._apply_theme()
        QTimer.singleShot(300, shot_light)

    def shot_light() -> None:
        window.grab().save(str(OUT / "main-light.png"))
        window.cfg["theme"] = "dark"
        window._apply_theme()
        dlg = main.SettingsDialog(cfg, "enabled", window)
        dlg.show()
        dlg.tabs.setCurrentIndex(0)
        QTimer.singleShot(300, lambda: shot_tab(dlg, 0, "server"))

    def shot_tab(dlg, idx: int, name: str) -> None:
        dlg.grab().save(str(OUT / f"settings-{name}.png"))
        nxt = idx + 1
        if nxt < dlg.tabs.count():
            dlg.tabs.setCurrentIndex(nxt)
            names = ["general", "appearance", "about"]
            QTimer.singleShot(250, lambda: shot_tab(dlg, nxt, names[nxt - 1]))
        else:
            dlg.reject()
            _stop(window, app)

    QTimer.singleShot(2000, shot_main)
    app.exec()
    print(f"screenshots -> {OUT}")


if __name__ == "__main__":
    capture()
