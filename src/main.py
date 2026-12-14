"""Relay Manager V1.2.1 - Tailscale Peer Relay 管理端。"""
from __future__ import annotations

import ctypes
import math
import sys
import time
from pathlib import Path

from PySide6.QtCore import (
    QEvent, QObject, QPoint, QPointF, QRectF, QSignalBlocker, QThread, QTimer,
    Qt, Signal, Slot,
)
from PySide6.QtGui import (
    QColor, QGuiApplication, QIcon, QLinearGradient, QMouseEvent, QPainter,
    QPen, QPolygonF, QTextCursor,
)
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (
    QAbstractButton, QApplication, QCheckBox, QComboBox, QDialog, QFormLayout,
    QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMenu,
    QPushButton, QSpinBox, QSystemTrayIcon, QTabWidget, QTextEdit, QToolTip,
    QVBoxLayout, QWidget,
)

from relay_client import (
    APPDATA, CONFIG_PATH, DEFAULT_CONFIG, LOCAL_LOG_PATH, OFFICIAL_EXE,
    connection_signature, is_autostart, load_config, local_log, make_backend,
    parse_status, save_config, set_autostart, test_connection,
)

VERSION = "V1.2.2"
APP_ID = "RelayManager.App"  # AppUserModelID：任务栏/Alt+Tab 使用独立图标
SINGLETON_KEY = "RelayManager.SingleInstance"  # 跨版本固定，升级后仍保持单实例

DARK = {
    "bg": "#18191D", "card": "#23252B", "text": "#F5F5F7", "muted": "#B3BAC6",
    "green": "#35C77A", "blue": "#2563EB", "red": "#FF6B6B", "amber": "#FFB020",
    "divider": "#30333A", "grid": "#3C404A", "toggle_off": "#5A5F6B",
    "button": "#2C2F36", "input": "#2C2F36", "banner_bg": "#3A2A1A",
    "banner_text": "#FFB020", "white": "#FFFFFF",
}
LIGHT = {
    "bg": "#F2F3F5", "card": "#FFFFFF", "text": "#1C1C1E", "muted": "#5D6674",
    "green": "#16A34A", "blue": "#2563EB", "red": "#D70015", "amber": "#B45309",
    "divider": "#E5E7EB", "grid": "#DDE1E7", "toggle_off": "#C7CBD3",
    "button": "#E9EAEE", "input": "#F7F7F9", "banner_bg": "#FFF3D6",
    "banner_text": "#9A6700", "white": "#FFFFFF",
}


def resource_path(name: str) -> str:
    base = getattr(sys, "_MEIPASS", str(Path(__file__).resolve().parent))
    return str(Path(base) / name)


def human_bytes(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024:
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} PB"


def system_wants_light() -> bool:
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            ) as k:
                value, _ = winreg.QueryValueEx(k, "AppsUseLightTheme")
                return int(value) == 1
        except OSError:
            return False
    return False


def resolved_theme(cfg: dict) -> dict:
    mode = cfg.get("theme", "dark")
    if mode == "light":
        return LIGHT
    if mode == "system":
        return LIGHT if system_wants_light() else DARK
    return DARK


def apply_native_titlebar_theme(win: QMainWindow, dark: bool) -> None:
    """让 Windows 原生标题栏跟随应用主题（Win10 1903+ / Win11）。"""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        hwnd = int(win.winId())
        value = ctypes.c_int(1 if dark else 0)
        for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE, 旧版兼容值
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, attr, ctypes.byref(value), ctypes.sizeof(value)
            )
    except Exception:
        pass


def set_app_user_model_id() -> None:
    """设置 AppUserModelID，任务栏与 Alt+Tab 才能显示独立图标而非默认程序图标。"""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except Exception:
        pass


def app_icon() -> QIcon:
    icon = QIcon(resource_path("app.ico"))
    return icon


def build_qss(t: dict) -> str:
    return f"""
    QMainWindow {{ background: transparent; }}
    QDialog {{ background: {t['bg']}; color: {t['text']}; }}
    QWidget {{ background: transparent; color: {t['text']};
               font-family: 'Microsoft YaHei UI','Segoe UI'; font-size: 12px; }}
    QFrame#Card {{ background: {t['card']}; border: 0; border-radius: 12px; }}
    QFrame#Divider {{ background: {t['divider']}; border: 0; }}
    QLabel {{ background: transparent; color: {t['text']}; }}
    QLabel#AppTitle {{ font-size: 20px; font-weight: 600; }}
    QLabel#AppSub, QLabel#SectionLabel, QLabel#CardTitle, QLabel#CardSub,
    QLabel#ChartSub, QLabel#AxisLabel, QLabel#StatusLine {{
        color: {t['muted']}; font-size: 12px; font-weight: 500; }}
    QLabel#StateLabel, QLabel#CardValue, QLabel#ChartValue {{
        color: {t['text']}; font-size: 26px; font-weight: 600; }}
    QLabel#Banner {{ background: {t['banner_bg']}; color: {t['banner_text']};
                     border-radius: 8px; padding: 6px 10px; font-size: 12px; }}
    QPushButton {{ background: {t['button']}; border: 0; border-radius: 8px;
                   padding: 7px 14px; color: {t['text']}; font-size: 12px; }}
    QPushButton:hover {{ background: {t['input']}; }}
    QPushButton#PrimaryButton {{ background: {t['blue']}; color: {t['white']}; }}
    QPushButton#DangerButton {{ background: {t['red']}; color: {t['white']}; }}
    QPushButton#ViewAllButton {{ background: transparent; color: {t['muted']};
                                 padding: 0; font-size: 12px; }}
    QPushButton#ViewAllButton:hover {{ color: {t['text']}; }}
    QPushButton#SettingsButton {{ background: {t['button']}; color: {t['text']};
                                  border: 1px solid {t['divider']}; border-radius: 8px;
                                  padding: 4px 10px; font-size: 12px; min-width: 56px; }}
    QPushButton#SettingsButton:hover {{ background: {t['input']}; border-color: {t['blue']}; }}
    QPushButton#SettingsButton:pressed {{ background: {t['divider']}; }}
    QTextEdit {{ background: {t['card']}; color: {t['text']}; border: 0;
                 border-radius: 8px; font-family: Consolas,'Microsoft YaHei UI';
                 font-size: 11px; padding: 6px; }}
    QLineEdit, QSpinBox, QComboBox {{ background: {t['input']}; color: {t['text']};
                                      border: 1px solid {t['divider']};
                                      border-radius: 8px; padding: 5px 7px; }}
    QComboBox QAbstractItemView {{ background: {t['card']}; color: {t['text']};
                                   border: 1px solid {t['divider']};
                                   selection-background-color: {t['blue']}; }}
    QCheckBox {{ color: {t['text']}; background: transparent; }}
    QCheckBox::indicator {{ width: 14px; height: 14px; border-radius: 3px;
                            border: 1px solid {t['divider']}; background: {t['input']}; }}
    QCheckBox::indicator:checked {{ background: {t['blue']}; border: 0; }}
    QMenu {{ background: {t['card']}; color: {t['text']};
             border: 1px solid {t['divider']}; border-radius: 10px; }}
    QMenu::item:selected {{ background: {t['button']}; }}
    QScrollBar:vertical {{ background: transparent; width: 6px; margin: 0; }}
    QScrollBar::handle:vertical {{ background: {t['divider']}; border-radius: 3px;
                                   min-height: 24px; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
    QToolTip {{ background: {t['card']}; color: {t['text']};
                border: 1px solid {t['divider']}; padding: 4px; }}
    """


class RootWidget(QWidget):
    def __init__(self, theme: dict):
        super().__init__()
        self.theme = theme

    def set_theme(self, theme: dict) -> None:
        self.theme = theme
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self.theme["bg"]))
        p.drawRect(self.rect())


class VectorIcon(QWidget):
    """纯 QPainter 矢量图标，不使用字符或图片。"""
    def __init__(self, kind: str, theme: dict, color_key: str = "muted", size: int = 14):
        super().__init__()
        self.kind = kind
        self.theme = theme
        self.color_key = color_key
        self.angle = 0
        self.setFixedSize(size, size)

    def set_theme(self, theme: dict, color_key: str | None = None) -> None:
        self.theme = theme
        if color_key:
            self.color_key = color_key
        self.update()

    def set_kind(self, kind: str, color_key: str | None = None) -> None:
        self.kind = kind
        if color_key:
            self.color_key = color_key
        self.update()

    def set_angle(self, angle: int) -> None:
        self.angle = angle
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        color = QColor(self.theme.get(self.color_key, self.theme["muted"]))
        p.setPen(QPen(color, 1.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        w, h = self.width(), self.height()
        p.translate(w / 2, h / 2)
        if self.angle:
            p.rotate(self.angle)
        s = min(w, h) / 2 - 2

        if self.kind == "sessions":
            p.drawRoundedRect(QRectF(-s, -s * 0.7, s * 0.9, s * 0.9), 2, 2)
            p.drawRoundedRect(QRectF(s * 0.1, s * 0.1, s * 0.9, s * 0.9), 2, 2)
            p.drawLine(-s * 0.1, -s * 0.25, s * 0.1, s * 0.25)
        elif self.kind == "traffic":
            p.drawLine(-s, -s * 0.35, s * 0.55, -s * 0.35)
            p.drawLine(s * 0.2, -s * 0.7, s * 0.6, -s * 0.35)
            p.drawLine(s * 0.2, 0, s * 0.6, -s * 0.35)
            p.drawLine(s, s * 0.35, -s * 0.55, s * 0.35)
            p.drawLine(-s * 0.2, 0, -s * 0.6, s * 0.35)
            p.drawLine(-s * 0.2, s * 0.7, -s * 0.6, s * 0.35)
        elif self.kind == "cpu":
            p.drawRoundedRect(QRectF(-s * 0.65, -s * 0.65, s * 1.3, s * 1.3), 2, 2)
            p.drawRoundedRect(QRectF(-s * 0.3, -s * 0.3, s * 0.6, s * 0.6), 1, 1)
            for v in (-0.55, 0, 0.55):
                p.drawLine(v * s, -s, v * s, -s * 0.65)
                p.drawLine(v * s, s * 0.65, v * s, s)
                p.drawLine(-s, v * s, -s * 0.65, v * s)
                p.drawLine(s * 0.65, v * s, s, v * s)
        elif self.kind == "memory":
            p.drawRoundedRect(QRectF(-s * 0.7, -s * 0.45, s * 1.4, s * 0.9), 2, 2)
            for v in (-0.4, 0, 0.4):
                p.drawLine(v * s, -s * 0.45, v * s, -s * 0.8)
                p.drawLine(v * s, s * 0.45, v * s, s * 0.8)
            p.drawLine(-s * 0.25, 0, s * 0.25, 0)
        elif self.kind == "check":
            p.drawPolyline([QPointF(-s * 0.55, 0), QPointF(-s * 0.1, s * 0.45),
                            QPointF(s * 0.65, -s * 0.5)])
        elif self.kind == "clock":
            p.drawEllipse(QPointF(0, 0), s * 0.75, s * 0.75)
            p.drawLine(0, 0, 0, -s * 0.5)
            p.drawLine(0, 0, s * 0.4, s * 0.2)
        elif self.kind == "cross":
            p.drawLine(-s * 0.5, -s * 0.5, s * 0.5, s * 0.5)
            p.drawLine(s * 0.5, -s * 0.5, -s * 0.5, s * 0.5)
        elif self.kind == "doc":
            p.drawRoundedRect(QRectF(-s * 0.6, -s * 0.8, s * 1.2, s * 1.6), 2, 2)
            for y in (-0.35, 0, 0.35):
                p.drawLine(-s * 0.32, y * s, s * 0.32, y * s)
        elif self.kind == "chevron":
            p.drawPolyline([QPointF(-s * 0.45, -s * 0.15), QPointF(0, s * 0.35),
                            QPointF(s * 0.45, -s * 0.15)])
        elif self.kind == "gear":
            p.drawEllipse(QPointF(0, 0), s * 0.35, s * 0.35)
            for i in range(8):
                a = 2 * math.pi * i / 8
                p.drawLine(math.cos(a) * s * 0.5, math.sin(a) * s * 0.5,
                           math.cos(a) * s * 0.9, math.sin(a) * s * 0.9)
        p.end()


class IconButton(QAbstractButton):
    def __init__(self, kind: str, theme: dict, color_key: str = "muted", size: int = 22):
        super().__init__()
        self.icon = VectorIcon(kind, theme, color_key, size)
        self.setFixedSize(size + 4, size + 4)
        self.setCursor(Qt.PointingHandCursor)

    def set_theme(self, theme: dict, color_key: str | None = None) -> None:
        self.icon.set_theme(theme, color_key)
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(Qt.NoBrush)
        self.icon.render(
            p,
            QPoint(round((self.width() - self.icon.width()) / 2),
                   round((self.height() - self.icon.height()) / 2)),
        )


class AppIcon(QWidget):
    def __init__(self, theme: dict):
        super().__init__()
        self.setFixedSize(28, 28)
        self.theme = theme

    def set_theme(self, theme: dict) -> None:
        self.theme = theme
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self.theme["blue"]))
        p.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 8, 8)
        p.setPen(QPen(QColor(self.theme["white"]), 1.5, Qt.SolidLine, Qt.RoundCap))
        cx, cy = self.width() / 2, self.height() / 2
        nodes = [(cx, cy - 6), (cx - 6, cy + 4), (cx + 6, cy + 4), (cx, cy)]
        for a, b in ((0, 3), (1, 3), (2, 3)):
            p.drawLine(nodes[a][0], nodes[a][1], nodes[b][0], nodes[b][1])
        p.setBrush(QColor(self.theme["white"]))
        for x, y in nodes:
            p.drawEllipse(x - 2, y - 2, 4, 4)
        p.end()


class ToggleSwitch(QAbstractButton):
    def __init__(self, theme: dict):
        super().__init__()
        self.setCheckable(True)
        self.setFixedSize(46, 26)
        self.theme = theme
        self.state = "normal"  # normal / busy / error / failed
        self.phase = 0
        self.setCursor(Qt.PointingHandCursor)

    def set_theme(self, theme: dict) -> None:
        self.theme = theme
        self.update()

    def set_state(self, state: str) -> None:
        self.state = state
        self.setEnabled(state not in ("busy", "error"))
        self.update()

    def tick(self) -> None:
        if self.state != "busy":
            return
        self.phase = (self.phase + 18) % 360
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self.theme["green"] if self.isChecked() else self.theme["toggle_off"]))
        p.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 13, 13)
        x = self.width() - 24 if self.isChecked() else 3
        p.setBrush(QColor(self.theme["white"]))
        p.drawEllipse(x, 3, 20, 20)

        if self.state == "busy":
            p.setPen(QPen(QColor(self.theme["blue"]), 2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 12, 12)
            p.setPen(QPen(QColor(self.theme["white"]), 2, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(self.rect().adjusted(4, 4, -4, -4), self.phase * 16, 70 * 16)
        elif self.state == "error":
            p.setPen(QPen(QColor(self.theme["red"]), 2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 12, 12)
        elif self.state == "failed":
            p.setPen(QPen(QColor(self.theme["amber"]), 2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 12, 12)
        p.end()


class BandwidthChart(QWidget):
    AXIS_W = 40

    def __init__(self, theme: dict):
        super().__init__()
        self.theme = theme
        self.samples: list[tuple[float, int]] = []
        self.setMinimumHeight(58)
        self.setMouseTracking(True)

    @property
    def values(self) -> list[int]:
        return [v for _, v in self.samples]

    def set_theme(self, theme: dict) -> None:
        self.theme = theme
        self.update()

    def push(self, value: int) -> None:
        self.samples.append((time.time(), max(0, value)))
        self.samples = self.samples[-60:]
        self.update()

    def _plot_geometry(self) -> tuple[float, float, float]:
        left = float(self.AXIS_W)
        right = float(self.width() - 4)
        return left, right, max(1.0, right - left)

    def _value_at_x(self, x: float) -> tuple[int, int] | None:
        if len(self.samples) < 2:
            return None
        left, right, span = self._plot_geometry()
        if x < left or x > right:
            return None
        idx = round((x - left) / span * (len(self.samples) - 1))
        idx = max(0, min(len(self.samples) - 1, idx))
        ts, value = self.samples[idx]
        return int(time.time() - ts), value

    def mouseMoveEvent(self, event) -> None:
        found = self._value_at_x(event.position().x())
        if found is None:
            QToolTip.hideText()
            return
        ago, value = found
        QToolTip.showText(
            event.globalPosition().toPoint(),
            f"{ago} 秒前 · {human_bytes(value)}/s",
            self,
        )

    def leaveEvent(self, event) -> None:
        QToolTip.hideText()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(Qt.NoBrush)
        w, h = self.width(), self.height()
        left, right, span = self._plot_geometry()
        top_pad, bottom_pad = 6, 2
        plot_h = max(1.0, h - top_pad - bottom_pad)

        values = self.values
        top = max(values) if values and max(values) > 0 else 1024

        def axis_text(value: float) -> str:
            if value >= 1024:
                return f"{value / 1024:.1f}K"
            if value >= 1:
                return f"{int(value)}"
            return "0"

        p.setFont(self.font())
        for i in range(5):
            y = top_pad + plot_h * i / 4
            label = top * (4 - i) / 4
            p.setPen(QPen(QColor(self.theme["grid"]), 1, Qt.DashLine))
            p.drawLine(left, y, right, y)
            p.setPen(QPen(QColor(self.theme["muted"]), 1))
            p.drawText(
                QRectF(0, y - 8, left - 6, 16),
                Qt.AlignRight | Qt.AlignVCenter,
                axis_text(label),
            )
            p.drawLine(left - 3, y, left, y)

        if len(values) < 2:
            p.setPen(QPen(QColor(self.theme["blue"]), 2, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(left, h - bottom_pad - 1, right, h - bottom_pad - 1)
            p.end()
            return

        pts = [
            QPointF(left + i * span / (len(values) - 1),
                    top_pad + plot_h - (v / top) * plot_h)
            for i, v in enumerate(values)
        ]
        grad = QLinearGradient(0, top_pad, 0, h)
        grad.setColorAt(0, QColor("#5B8CF533"))
        grad.setColorAt(1, QColor("#2563EB05"))
        p.setPen(Qt.NoPen)
        p.setBrush(grad)
        p.drawPolygon(QPolygonF(pts + [QPointF(right, h), QPointF(left, h)]))
        p.setPen(QPen(QColor(self.theme["blue"]), 2, Qt.SolidLine, Qt.RoundCap))
        for a, b in zip(pts, pts[1:]):
            p.drawLine(a, b)
        p.end()


class Worker(QObject):
    result = Signal(str, bool, str)

    def __init__(self, backend):
        super().__init__()
        self.backend = backend

    def set_backend(self, backend) -> None:
        self.backend = backend

    @Slot(str)
    def execute(self, action: str) -> None:
        try:
            ok, out = self.backend.run(action)
            self.result.emit(action, ok, out)
        except Exception as exc:
            self.result.emit(action, False, f"内部错误: {exc}")


class TestWorker(QObject):
    finished = Signal(bool, str)

    def __init__(self, cfg: dict):
        super().__init__()
        self.cfg = cfg

    @Slot()
    def run(self) -> None:
        try:
            ok, out = test_connection(self.cfg)
            self.finished.emit(ok, out)
        except Exception as exc:
            self.finished.emit(False, f"测试异常：{exc}")


class ConfirmDialog(QDialog):
    def __init__(self, theme: dict, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setWindowTitle("关闭 Peer Relay")
        self.setWindowIcon(app_icon())
        self.setFixedSize(420, 220)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 18)
        title = QLabel("确认关闭中继？")
        title.setObjectName("CardValue")
        text = QLabel("关闭后远程桌面连接可能短暂中断，连接会自动回退至 DERP。\n"
                      "登录、ACL、标签及防火墙配置均保留，重新开启无需授权。")
        text.setWordWrap(True)
        lay.addWidget(title)
        lay.addSpacing(8)
        lay.addWidget(text)
        lay.addStretch(1)
        row = QHBoxLayout()
        cancel = QPushButton("取消")
        confirm = QPushButton("确认关闭")
        confirm.setObjectName("DangerButton")
        cancel.clicked.connect(self.reject)
        confirm.clicked.connect(self.accept)
        row.addStretch(1)
        row.addWidget(cancel)
        row.addWidget(confirm)
        lay.addLayout(row)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self.theme["bg"]))
        p.drawRect(self.rect())
        super().paintEvent(event)


class SettingsDialog(QDialog):
    """独立设置窗口：服务器连接 / 常规 / 外观 / 关于。"""

    def __init__(self, cfg: dict, server_autostart: str = "", parent=None):
        super().__init__(parent)
        self.setWindowTitle("设置")
        self.setWindowIcon(app_icon())
        self.setMinimumSize(520, 560)
        self.resize(540, 600)
        self.cfg = dict(cfg)
        self.theme = resolved_theme(cfg)
        self.server_autostart = server_autostart or ""
        self._test_thread: QThread | None = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 16)
        lay.setSpacing(12)
        self.tabs = QTabWidget()
        self.tabs.addTab(self._server_tab(), "服务器连接")
        self.tabs.addTab(self._general_tab(), "常规设置")
        self.tabs.addTab(self._appearance_tab(), "外观设置")
        self.tabs.addTab(self._about_tab(), "关于软件")
        lay.addWidget(self.tabs, 1)

        row = QHBoxLayout()
        restore = QPushButton("恢复默认")
        self.test_top = QPushButton("连接测试")
        cancel = QPushButton("取消")
        save = QPushButton("保存")
        save.setObjectName("PrimaryButton")
        restore.clicked.connect(self._restore_defaults)
        self.test_top.clicked.connect(self._test_now)
        cancel.clicked.connect(self.reject)
        save.clicked.connect(self.accept)
        row.addWidget(restore)
        row.addWidget(self.test_top)
        row.addStretch(1)
        row.addWidget(cancel)
        row.addWidget(save)
        lay.addLayout(row)

    # ---------- tabs ----------
    def _server_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setSpacing(10)
        self.server_name = QLineEdit(self.cfg.get("server_name", ""))
        self.alias = QLineEdit(self.cfg.get("host_alias", ""))
        self.host = QLineEdit(self.cfg.get("hostname", ""))
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setValue(int(self.cfg.get("port", 22)))
        self.user = QLineEdit(self.cfg.get("user", ""))
        self.key = QLineEdit(self.cfg.get("key_path", ""))
        self.mock = QCheckBox("模拟模式（离线测试，不连接服务器）")
        self.mock.setChecked(bool(self.cfg.get("mock")))
        form.addRow("服务器名称", self.server_name)
        form.addRow("SSH 别名（优先）", self.alias)
        form.addRow("服务器地址", self.host)
        form.addRow("SSH 端口", self.port)
        form.addRow("用户名", self.user)
        form.addRow("SSH 私钥路径", self.key)
        form.addRow("", self.mock)
        self.test_result = QLabel("尚未测试")
        self.test_result.setObjectName("CardSub")
        self.test_result.setWordWrap(True)
        form.addRow("连接测试", self.test_result)
        self.test_btn = QPushButton("测试连接（只读）")
        self.test_btn.clicked.connect(self._test_now)
        form.addRow("", self.test_btn)
        tip = QLabel("连接测试仅执行只读命令 relayctl status，不会开关中继、不修改服务器配置。\n"
                     "不保存密码；私钥文件保留在原位置。")
        tip.setObjectName("CardSub")
        tip.setWordWrap(True)
        form.addRow("", tip)
        return w

    def _general_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setSpacing(12)
        self.interval = QComboBox()
        for sec in (3, 5, 10, 30):
            self.interval.addItem(f"{sec} 秒", sec)
        idx = self.interval.findData(int(self.cfg.get("refresh_sec", 3)))
        self.interval.setCurrentIndex(max(0, idx))
        self.autostart = QCheckBox("Windows 开机自动启动客户端（默认关闭）")
        self.autostart.setChecked(bool(self.cfg.get("autostart")) or is_autostart())
        self.hide_on_close = QCheckBox("关闭窗口时隐藏至系统托盘")
        self.hide_on_close.setChecked(bool(self.cfg.get("hide_on_close", True)))
        self.auto_reconnect = QCheckBox("连接异常时自动重连")
        self.auto_reconnect.setChecked(bool(self.cfg.get("auto_reconnect", True)))
        self.start_minimized = QCheckBox("启动时最小化至系统托盘")
        self.start_minimized.setChecked(bool(self.cfg.get("start_minimized", False)))
        form.addRow("自动刷新间隔", self.interval)
        form.addRow("", self.autostart)
        form.addRow("", self.hide_on_close)
        form.addRow("", self.auto_reconnect)
        form.addRow("", self.start_minimized)
        client_tip = QLabel(
            "【客户端开机自启】仅控制本机 Relay Manager 是否随 Windows 启动。\n"
            f"【服务器中继开机自启】由服务器 tailscaled 控制，当前状态：{self.server_autostart or '未知'}。\n"
            "两者互相独立；退出客户端不会影响服务器中继运行。"
        )
        client_tip.setObjectName("CardSub")
        client_tip.setWordWrap(True)
        form.addRow("", client_tip)
        return w

    def _appearance_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setSpacing(10)
        self.theme_combo = QComboBox()
        for label, value in (("深色模式", "dark"), ("浅色模式", "light"), ("跟随系统", "system")):
            self.theme_combo.addItem(label, value)
        idx = self.theme_combo.findData(self.cfg.get("theme", "dark"))
        self.theme_combo.setCurrentIndex(max(0, idx))
        form.addRow("界面主题", self.theme_combo)
        tip = QLabel("主题修改保存后立即生效；跟随系统会随 Windows 主题自动切换。")
        tip.setObjectName("CardSub")
        tip.setWordWrap(True)
        form.addRow("", tip)
        return w

    def _about_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setSpacing(10)
        rows = (
            ("版本号", VERSION),
            ("配置文件目录", str(CONFIG_PATH.parent)),
            ("日志目录", str(LOCAL_LOG_PATH.parent)),
            ("正式版路径", OFFICIAL_EXE),
        )
        for label, value in rows:
            lbl = QLabel(value)
            lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
            lbl.setObjectName("CardSub")
            form.addRow(label, lbl)
        tip = QLabel("Tailscale Peer Relay 可视化管理端。退出客户端不会关闭服务器中继。")
        tip.setObjectName("CardSub")
        tip.setWordWrap(True)
        form.addRow("", tip)
        return w

    # ---------- actions ----------
    def _test_now(self) -> None:
        if self._test_thread is not None:
            return
        self.test_result.setText("测试中…")
        cfg = self.values()
        self._test_thread = QThread(self)
        worker = TestWorker(cfg)
        worker.moveToThread(self._test_thread)

        def done(ok: bool, msg: str) -> None:
            self.test_result.setText(msg)
            self.test_result.setStyleSheet(
                f"color:{'#35C77A' if ok else '#FF6B6B'};" if msg else ""
            )
            self._cleanup_test()

        self._test_thread.started.connect(worker.run)
        worker.finished.connect(done)
        self._test_thread.start()

    def _cleanup_test(self) -> None:
        if self._test_thread is not None:
            self._test_thread.quit()
            self._test_thread.wait(1500)
            self._test_thread = None

    def _restore_defaults(self) -> None:
        d = dict(DEFAULT_CONFIG)
        self.server_name.setText(d.get("server_name", ""))
        self.alias.setText(d.get("host_alias", ""))
        self.host.setText(d.get("hostname", ""))
        self.port.setValue(int(d.get("port", 22)))
        self.user.setText(d.get("user", ""))
        self.key.setText(d.get("key_path", ""))
        self.mock.setChecked(bool(d.get("mock")))
        self.interval.setCurrentIndex(max(0, self.interval.findData(int(d.get("refresh_sec", 3)))))
        self.theme_combo.setCurrentIndex(max(0, self.theme_combo.findData(d.get("theme", "dark"))))
        self.autostart.setChecked(False)
        self.hide_on_close.setChecked(bool(d.get("hide_on_close", True)))
        self.auto_reconnect.setChecked(bool(d.get("auto_reconnect", True)))
        self.start_minimized.setChecked(bool(d.get("start_minimized", False)))
        self.test_result.setText("尚未测试")

    def showEvent(self, event) -> None:
        super().showEvent(event)
        apply_native_titlebar_theme(self, self.theme is DARK)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self.theme["bg"]))
        p.drawRect(self.rect())
        super().paintEvent(event)

    def closeEvent(self, event) -> None:
        self._cleanup_test()
        super().closeEvent(event)

    def values(self) -> dict:
        self.cfg.update({
            "server_name": self.server_name.text().strip(),
            "host_alias": self.alias.text().strip(),
            "hostname": self.host.text().strip(),
            "user": self.user.text().strip(),
            "port": self.port.value(),
            "key_path": self.key.text().strip(),
            "mock": self.mock.isChecked(),
            "refresh_sec": int(self.interval.currentData() or 3),
            "theme": self.theme_combo.currentData() or "dark",
            "autostart": self.autostart.isChecked(),
            "hide_on_close": self.hide_on_close.isChecked(),
            "auto_reconnect": self.auto_reconnect.isChecked(),
            "start_minimized": self.start_minimized.isChecked(),
        })
        return self.cfg


class LogDialog(QDialog):
    def __init__(self, text: str, theme: dict, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.setWindowTitle("操作日志")
        self.setWindowIcon(app_icon())
        self.resize(760, 520)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 14)
        view = QTextEdit()
        view.setReadOnly(True)
        view.setPlainText(text or "暂无日志")
        lay.addWidget(view)
        row = QHBoxLayout()
        close = QPushButton("关闭")
        close.clicked.connect(self.accept)
        row.addStretch(1)
        row.addWidget(close)
        lay.addLayout(row)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self.theme["bg"]))
        p.drawRect(self.rect())
        super().paintEvent(event)


class ClickableRow(QWidget):
    clicked = Signal()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class MainWindow(QMainWindow):
    request = Signal(str)

    def __init__(self, cfg: dict):
        super().__init__()
        self.cfg = cfg
        self.status = parse_status("")
        self.failures = 0
        self.connected: bool | None = None
        self.quitting = False
        self.inflight: set[str] = set()
        self.pending: str | None = None
        self.local_entries: list[str] = []
        self.server_log = ""
        self.drag_pos: QPoint | None = None
        self.last_refresh = 0.0
        self.last_refresh_text = "--:--:--"
        self.endpoint_text = "— · UDP —"
        self.stale = False
        self.failed_until = 0.0
        self.switch_state = "normal"
        self.theme = resolved_theme(cfg)
        self.theme_name = cfg.get("theme", "dark")

        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setWindowFlags(
            Qt.Window | Qt.WindowSystemMenuHint | Qt.WindowMinimizeButtonHint
            | Qt.WindowMaximizeButtonHint | Qt.WindowCloseButtonHint
        )
        self.setWindowTitle(f"Relay Manager {VERSION}")
        self.setWindowIcon(app_icon())
        self.resize(460, 640)
        self.setMinimumSize(460, 640)
        self.conn_signature = connection_signature(cfg)

        self._build_ui()
        self._build_tray()
        self.busy_timer = QTimer(self)
        self.busy_timer.timeout.connect(lambda: self.toggle.tick())
        self.stale_timer = QTimer(self)
        self.stale_timer.timeout.connect(self._check_stale)
        self.stale_timer.start(1000)
        self._apply_theme()

        self.thread = QThread(self)
        self.worker = Worker(make_backend(cfg))
        self.worker.moveToThread(self.thread)
        self.thread.start()
        self.request.connect(self.worker.execute)
        self.worker.result.connect(self._on_result)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(max(1, int(cfg.get("refresh_sec", 3))) * 1000)
        self.retry_timer = QTimer(self)
        self.retry_timer.setSingleShot(True)
        self.retry_timer.timeout.connect(self.refresh)
        self.theme_timer = QTimer(self)
        self.theme_timer.timeout.connect(self._check_system_theme)
        self.theme_timer.start(15000)
        QTimer.singleShot(150, self.refresh)
        QTimer.singleShot(400, self._load_log)

    # ---------- UI ----------
    def _card(self, title: str, icon_kind: str) -> tuple[QFrame, QLabel, QLabel, VectorIcon]:
        frame = QFrame()
        frame.setObjectName("Card")
        frame.setFixedHeight(100)
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(13, 10, 13, 9)
        lay.setSpacing(3)
        head = QHBoxLayout()
        head.setSpacing(6)
        head.setAlignment(Qt.AlignVCenter)
        icon = VectorIcon(icon_kind, self.theme, "muted", 14)
        t = QLabel(title)
        t.setObjectName("CardTitle")
        head.addWidget(icon)
        head.addWidget(t)
        head.addStretch(1)
        lay.addLayout(head)
        value = QLabel("—")
        value.setObjectName("CardValue")
        value.setAlignment(Qt.AlignVCenter)
        lay.addWidget(value)
        sub = QLabel("")
        sub.setObjectName("CardSub")
        sub.setAlignment(Qt.AlignVCenter)
        lay.addWidget(sub)
        return frame, value, sub, icon

    def _build_ui(self) -> None:
        root = RootWidget(self.theme)
        self.setCentralWidget(root)
        v = QVBoxLayout(root)
        v.setContentsMargins(16, 16, 16, 16)
        v.setSpacing(8)

        # Header
        header = QWidget()
        header.setFixedHeight(44)
        h = QHBoxLayout(header)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(9)
        self.app_icon = AppIcon(self.theme)
        h.addWidget(self.app_icon)
        col = QVBoxLayout()
        col.setSpacing(0)
        self.app_title = QLabel("Relay Manager")
        self.app_title.setObjectName("AppTitle")
        self.app_sub = QLabel(f"{self.cfg.get('server_name', 'My Relay Server') or 'Relay Server'} · {VERSION}")
        self.app_sub.setObjectName("AppSub")
        col.addWidget(self.app_title)
        col.addWidget(self.app_sub)
        h.addLayout(col)
        h.addStretch(1)
        self.gear = QPushButton("⚙ 设置")
        self.gear.setObjectName("SettingsButton")
        self.gear.setFixedHeight(30)
        self.gear.setCursor(Qt.PointingHandCursor)
        self.gear.setToolTip("打开设置")
        self.gear.clicked.connect(self._open_settings)
        h.addWidget(self.gear)
        v.addWidget(header)
        self.header = header

        self.banner = QLabel("")
        self.banner.setObjectName("Banner")
        self.banner.hide()
        v.addWidget(self.banner)

        divider = QFrame()
        divider.setObjectName("Divider")
        divider.setFixedHeight(1)
        v.addWidget(divider)

        # Status + switch
        status = QWidget()
        status.setFixedHeight(72)
        sv = QVBoxLayout(status)
        sv.setContentsMargins(0, 0, 0, 0)
        sv.setSpacing(2)
        section = QLabel("Peer Relay 服务")
        section.setObjectName("SectionLabel")
        sv.addWidget(section)
        row = QHBoxLayout()
        self.state_check = VectorIcon("check", self.theme, "green", 14)
        self.state_label = QLabel("连接中…")
        self.state_label.setObjectName("StateLabel")
        row.addWidget(self.state_check)
        row.addSpacing(3)
        row.addWidget(self.state_label)
        row.addStretch(1)
        self.toggle = ToggleSwitch(self.theme)
        self.toggle.toggled.connect(self._on_toggle)
        row.addWidget(self.toggle)
        sv.addLayout(row)
        self.state_sub = QLabel("—")
        self.state_sub.setObjectName("CardSub")
        sv.addWidget(self.state_sub)
        v.addWidget(status)

        # 2x2 cards
        grid = QGridLayout()
        grid.setSpacing(8)
        c1, self.session_value, self.session_sub, self.icon_sessions = self._card("活跃会话", "sessions")
        c2, self.traffic_value, self.traffic_sub, self.icon_traffic = self._card("累计流量", "traffic")
        c3, self.cpu_value, self.cpu_sub, self.icon_cpu = self._card("CPU 占用", "cpu")
        c4, self.mem_value, self.mem_sub, self.icon_mem = self._card("内存占用", "memory")
        grid.addWidget(c1, 0, 0)
        grid.addWidget(c2, 0, 1)
        grid.addWidget(c3, 1, 0)
        grid.addWidget(c4, 1, 1)
        v.addLayout(grid)

        # Bandwidth
        chart_card = QFrame()
        chart_card.setObjectName("Card")
        chart_card.setMinimumHeight(132)
        cv = QVBoxLayout(chart_card)
        cv.setContentsMargins(14, 10, 14, 8)
        cv.setSpacing(2)
        crow = QHBoxLayout()
        ct = QLabel("实时带宽")
        ct.setObjectName("SectionLabel")
        self.chart_meta = QLabel("峰值 0 B/s · --:--:--")
        self.chart_meta.setObjectName("ChartSub")
        crow.addWidget(ct)
        crow.addStretch(1)
        crow.addWidget(self.chart_meta)
        cv.addLayout(crow)
        self.bw_value = QLabel("0 B/s")
        self.bw_value.setObjectName("ChartValue")
        cv.addWidget(self.bw_value)
        self.chart = BandwidthChart(self.theme)
        cv.addWidget(self.chart, 1)
        axis = QHBoxLayout()
        axis.setContentsMargins(0, 0, 0, 0)
        for text, align in (("60秒前", Qt.AlignLeft), ("30秒前", Qt.AlignHCenter),
                            ("现在", Qt.AlignRight)):
            lbl = QLabel(text)
            lbl.setObjectName("AxisLabel")
            lbl.setAlignment(align | Qt.AlignVCenter)
            axis.addWidget(lbl)
        cv.addLayout(axis)
        v.addWidget(chart_card, 1)

        # SSH / autostart
        info = QWidget()
        info.setFixedHeight(20)
        ir = QHBoxLayout(info)
        ir.setContentsMargins(0, 0, 0, 0)
        ir.setSpacing(5)
        self.icon_ssh = VectorIcon("clock", self.theme, "amber", 14)
        self.ssh_label = QLabel("SSH 连接中…")
        self.ssh_label.setObjectName("StatusLine")
        ir.addWidget(self.icon_ssh)
        ir.addWidget(self.ssh_label)
        ir.addStretch(1)
        self.icon_auto = VectorIcon("check", self.theme, "green", 14)
        self.auto_label = QLabel("开机自启")
        self.auto_label.setObjectName("StatusLine")
        ir.addWidget(self.icon_auto)
        ir.addWidget(self.auto_label)
        v.addWidget(info)

        # Log
        self.log_card = QFrame()
        self.log_card.setObjectName("Card")
        lv = QVBoxLayout(self.log_card)
        lv.setContentsMargins(13, 8, 13, 8)
        lv.setSpacing(6)
        self.log_header = ClickableRow()
        self.log_header.setCursor(Qt.PointingHandCursor)
        self.log_header.clicked.connect(self._toggle_log)
        lh = QHBoxLayout(self.log_header)
        lh.setContentsMargins(0, 0, 0, 0)
        lh.setSpacing(7)
        self.icon_log = VectorIcon("doc", self.theme, "muted", 14)
        lt = QLabel("操作日志")
        lt.setObjectName("SectionLabel")
        lh.addWidget(self.icon_log)
        lh.addWidget(lt)
        lh.addStretch(1)
        view_all = QPushButton("查看全部")
        view_all.setObjectName("ViewAllButton")
        view_all.setCursor(Qt.PointingHandCursor)
        view_all.clicked.connect(self._show_all_log)
        lh.addWidget(view_all)
        self.icon_chevron = VectorIcon("chevron", self.theme, "muted", 14)
        lh.addWidget(self.icon_chevron)
        lv.addWidget(self.log_header)
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setFixedHeight(120)
        self.log_text.hide()
        lv.addWidget(self.log_text)
        self.log_card.setFixedHeight(38)
        v.addWidget(self.log_card)

    def _build_tray(self) -> None:
        icon = QIcon(resource_path("app.ico"))
        if icon.isNull():
            icon = self.style().standardIcon(QSystemTrayIcon.Information)
        self.tray = QSystemTrayIcon(icon, self)
        self.tray.setToolTip("Relay Manager")
        menu = QMenu()
        menu.addAction("显示 / 隐藏", self._toggle_window)
        menu.addSeparator()
        menu.addAction("开启中继", lambda: self._action("on"))
        menu.addAction("关闭中继", self._confirm_off)
        menu.addSeparator()
        menu.addAction("退出", self._quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(
            lambda reason: self._toggle_window() if reason == QSystemTrayIcon.DoubleClick else None
        )
        self.tray.show()

    # ---------- theme ----------
    def _apply_theme(self) -> None:
        self.theme = resolved_theme(self.cfg)
        self.theme_name = self.cfg.get("theme", "dark")
        QApplication.instance().setStyleSheet(build_qss(self.theme))
        apply_native_titlebar_theme(self, self.theme is DARK)
        self.centralWidget().set_theme(self.theme)
        self.app_icon.set_theme(self.theme)
        self.toggle.set_theme(self.theme)
        self.chart.set_theme(self.theme)
        for icon in (self.icon_sessions, self.icon_traffic, self.icon_cpu,
                     self.icon_mem, self.icon_log, self.icon_chevron):
            icon.set_theme(self.theme, "muted")
        self._render(self.status)
        self._update_status_lines()

    def _check_system_theme(self) -> None:
        if self.cfg.get("theme", "dark") != "system":
            return
        theme = resolved_theme(self.cfg)
        if theme is not self.theme:
            self._apply_theme()

    # ---------- drag ----------
    def eventFilter(self, obj, event) -> bool:
        if obj is self.header:
            if isinstance(event, QMouseEvent) and event.type() == QEvent.MouseButtonPress \
                    and event.button() == Qt.LeftButton:
                self.drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                return True
            if event.type() == QEvent.MouseMove and self.drag_pos is not None:
                self.move(event.globalPosition().toPoint() - self.drag_pos)
                return True
            if event.type() == QEvent.MouseButtonRelease and self.drag_pos is not None:
                self.drag_pos = None
                return True
        return super().eventFilter(obj, event)

    # ---------- state / freshness ----------
    def _set_switch_state(self, state: str) -> None:
        self.switch_state = state
        self.toggle.set_state(state)
        if state == "busy":
            self.busy_timer.start(80)
        else:
            self.busy_timer.stop()
        self._update_state_sub()
        self._update_status_lines()

    def _update_state_sub(self) -> None:
        base = self.endpoint_text
        if self.switch_state == "busy":
            self.state_sub.setText(f"{base} · 切换中…")
        elif self.switch_state == "error":
            self.state_sub.setText("连接异常 · 自动重连中…")
        elif self.switch_state == "failed":
            self.state_sub.setText(f"{base} · 操作失败，请重试")
        else:
            self.state_sub.setText(base)

    def _update_chart_meta(self) -> None:
        peak = max(self.chart.values) if self.chart.values else 0
        suffix = "（数据可能过期）" if self.stale else ""
        self.chart_meta.setText(
            f"峰值 {human_bytes(peak)}/s · 最后刷新 {self.last_refresh_text}{suffix}"
        )
        self.chart_meta.setStyleSheet(
            f"color:{self.theme['amber']};" if self.stale else ""
        )

    def _check_stale(self) -> None:
        if self.failed_until and time.time() >= self.failed_until:
            self.failed_until = 0.0
            if self.switch_state == "failed" and not self.inflight:
                self._set_switch_state("normal")
        age = time.time() - self.last_refresh if self.last_refresh else 1e9
        stale = age > 15
        if stale != self.stale:
            self.stale = stale
            self._update_chart_meta()
            self._update_state_sub()
        elif self.switch_state == "failed":
            self._update_state_sub()

    # ---------- logic ----------
    def _request(self, action: str) -> None:
        if self.quitting or not self.thread.isRunning():
            return
        if action in self.inflight:
            return
        if self.inflight:
            if action in ("on", "off"):
                self.pending = action
            return
        self.inflight.add(action)
        if action in ("on", "off"):
            self._set_switch_state("busy")
        self.request.emit(action)

    def refresh(self) -> None:
        self._request("status")

    def _action(self, action: str) -> None:
        local_log(f"GUI 请求 {action}")
        self._append_local(f"[{action}] 已发送指令")
        self._request(action)

    def _confirm_off(self) -> None:
        if ConfirmDialog(self.theme, self).exec() == QDialog.Accepted:
            self._action("off")
        else:
            with QSignalBlocker(self.toggle):
                self.toggle.setChecked(self.status.on)

    def _on_toggle(self, checked: bool) -> None:
        if self.quitting:
            return
        if checked:
            self._action("on")
        else:
            self._confirm_off()

    def _open_settings(self) -> None:
        dlg = SettingsDialog(self.cfg, self.status.enabled, self)
        if dlg.exec() == QDialog.Accepted:
            old_sig = self.conn_signature
            self.cfg = dlg.values()
            save_config(self.cfg)
            ok, msg = set_autostart(bool(self.cfg.get("autostart")))
            local_log(f"GUI 保存设置；客户端开机自启={msg if ok else '失败:' + msg}")

            # SSH 连接参数变更时安全重连：丢弃在途请求，重建后端后重新拉取
            connection_changed = connection_signature(self.cfg) != old_sig
            if connection_changed:
                self.conn_signature = connection_signature(self.cfg)
                self.inflight.clear()
                self.pending = None
                self.connected = None
                self.worker.set_backend(make_backend(self.cfg))
                self.retry_timer.stop()
                self.timer.setInterval(max(1, int(self.cfg.get("refresh_sec", 3))) * 1000)
                self.app_sub.setText(
                    f"{self.cfg.get('server_name', 'My Relay Server') or 'Relay Server'} · {VERSION}"
                )
                local_log("GUI SSH 连接参数变更，已安全重连")
            else:
                self.worker.set_backend(make_backend(self.cfg))
                self.timer.setInterval(max(1, int(self.cfg.get("refresh_sec", 3))) * 1000)
                self.app_sub.setText(
                    f"{self.cfg.get('server_name', 'My Relay Server') or 'Relay Server'} · {VERSION}"
                )

            self._apply_theme()
            if not ok:
                self.banner.setText(f"客户端开机自启设置失败：{msg}")
                self.banner.show()
            self.refresh()

    def _on_result(self, action: str, ok: bool, out: str) -> None:
        self.inflight.discard(action)
        if not ok:
            self.failures += 1
            self.connected = False
            if action in ("on", "off"):
                self.failed_until = time.time() + 5
                self._set_switch_state("failed")
                self.banner.setText(f"操作失败：{out[:120]}；请确认连接后重试")
            else:
                self._set_switch_state("error")
                self.banner.setText(
                    f"连接异常：{out[:120]}；第 {self.failures} 次自动重连中…"
                )
                if self.cfg.get("auto_reconnect", True) and not self.retry_timer.isActive():
                    self.retry_timer.start(5000)
            self.banner.show()
            self._append_local(f"[错误] {out[:200]}")
            with QSignalBlocker(self.toggle):
                self.toggle.setChecked(self.status.on)
        else:
            self.failures = 0
            self.connected = True
            self.banner.hide()
            self.retry_timer.stop()
            if action in ("on", "off"):
                self._set_switch_state("normal")
            if action == "status":
                self.last_refresh = time.time()
                self.last_refresh_text = time.strftime("%H:%M:%S")
                self.stale = False
                self._render(parse_status(out))
                if self.switch_state == "error" and not self.inflight:
                    self._set_switch_state("normal")
            elif action == "log":
                self.server_log = out
                self._refresh_log_view()
            else:
                self._append_local(f"[{action}] {out[:200]}")
                local_log(f"GUI 结果 {action}: {out[:120]}")
                self._request("log")
        self._update_status_lines()
        self._update_chart_meta()
        pending = self.pending
        self.pending = None
        if pending:
            self._request(pending)

    def _render(self, s) -> None:
        self.status = s
        t = self.theme
        if s.on:
            self.state_label.setText("运行中")
            self.state_label.setStyleSheet(f"color:{t['green']};")
            self.state_check.show()
            self.state_check.set_theme(t, "green")
            with QSignalBlocker(self.toggle):
                self.toggle.setChecked(True)
        else:
            self.state_label.setText("已关闭")
            self.state_label.setStyleSheet(f"color:{t['muted']};")
            self.state_check.hide()
            with QSignalBlocker(self.toggle):
                self.toggle.setChecked(False)
        endpoint = s.endpoint or self.cfg.get("hostname", "—")
        host = endpoint.rsplit(":", 1)[0] if ":" in endpoint else endpoint
        port = f"UDP {s.port}" if s.port else "UDP —"
        self.endpoint_text = f"{host} · {port}"
        self._update_state_sub()

        self.session_value.setText(str(s.sessions))
        self.session_sub.setText("当前空闲" if s.sessions == 0 else f"{s.sessions} 个会话在用")
        self.traffic_value.setText(human_bytes(s.bytes_total))
        self.traffic_sub.setText(f"{s.packets_total:,} 个数据包")
        self.cpu_value.setText(f"{s.cpu:.1f}%")
        self.cpu_sub.setText("中继进程")
        self.mem_value.setText(f"{s.mem_mb} MB")
        self.mem_sub.setText("tailscaled")
        self.bw_value.setText(f"{human_bytes(s.bandwidth_bps)}/s")
        self.bw_value.setToolTip(f"{s.packet_rate} pkt/s")
        self.chart.push(s.bandwidth_bps)
        self._update_chart_meta()
        self._update_status_lines()

    def _update_status_lines(self) -> None:
        t = self.theme
        if self.switch_state == "busy":
            self.state_check.show()
            self.state_check.set_kind("clock", "blue")
        elif self.switch_state == "error":
            self.state_check.show()
            self.state_check.set_kind("cross", "red")
        elif self.switch_state == "failed":
            self.state_check.show()
            self.state_check.set_kind("cross", "amber")
        elif self.status.on:
            self.state_check.show()
            self.state_check.set_kind("check", "green")
        else:
            self.state_check.show()
            self.state_check.set_kind("clock", "muted")
        if self.connected is None:
            self.ssh_label.setText("SSH 连接中…")
            self.icon_ssh.set_kind("clock", "amber")
        elif self.connected:
            self.ssh_label.setText("SSH 已连接")
            self.icon_ssh.set_kind("check", "green")
        else:
            self.ssh_label.setText("SSH 未连接")
            self.icon_ssh.set_kind("cross", "red")
        self.auto_label.setText("开机自启")
        if self.status.enabled == "enabled":
            self.icon_auto.set_kind("check", "green")
        else:
            self.icon_auto.set_kind("clock", "muted")

    def _append_local(self, line: str) -> None:
        self.local_entries.append(line)
        self.local_entries = self.local_entries[-200:]
        self._refresh_log_view()

    def _refresh_log_view(self) -> None:
        parts = list(self.local_entries)
        if self.server_log:
            parts.append(self.server_log)
        text = "\n".join(parts)
        self.log_text.setPlainText(text)
        self.log_text.moveCursor(QTextCursor.End)

    def _toggle_log(self) -> None:
        expanded = self.log_text.isHidden()
        self.log_text.setVisible(expanded)
        self.log_card.setFixedHeight(164 if expanded else 38)
        self.icon_chevron.set_angle(180 if expanded else 0)
        self.resize(self.width(), 766 if expanded else 640)

    def _show_all_log(self) -> None:
        LogDialog(self.log_text.toPlainText(), self.theme, self).exec()

    def _load_log(self) -> None:
        self._request("log")

    def _toggle_window(self) -> None:
        if self.isVisible():
            self.hide()
        else:
            self.show()
            self.raise_()
            self.activateWindow()

    def _quit(self) -> None:
        self.quitting = True
        self.timer.stop()
        self.retry_timer.stop()
        self.theme_timer.stop()
        self.tray.hide()
        self.thread.quit()
        self.thread.wait(2000)
        QApplication.quit()

    def closeEvent(self, event) -> None:
        if self.quitting or not self.cfg.get("hide_on_close", True):
            event.accept()
            if not self.quitting:
                self._quit()
            return
        event.ignore()
        self.hide()
        self.tray.showMessage("Relay Manager", "已隐藏至系统托盘，双击托盘图标恢复。",
                              QSystemTrayIcon.Information, 3000)


def main() -> int:
    cfg = load_config()
    if "--mock" in sys.argv:
        cfg["mock"] = True
    if hasattr(QGuiApplication, "setHighDpiScaleFactorRoundingPolicy"):
        QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
        )
    app = QApplication(sys.argv)
    app.setApplicationName("Relay Manager")
    app.setApplicationVersion(VERSION)
    app.setQuitOnLastWindowClosed(False)
    set_app_user_model_id()
    app.setWindowIcon(app_icon())

    # 单实例：已有实例时激活其窗口并退出，避免重复启动
    probe = QLocalSocket()
    probe.connectToServer(SINGLETON_KEY)
    if probe.waitForConnected(300):
        probe.write(b"activate")
        probe.flush()
        probe.waitForBytesWritten(300)
        probe.disconnectFromServer()
        return 0
    probe.close()
    QLocalServer.removeServer(SINGLETON_KEY)  # 清理崩溃残留
    server = QLocalServer()

    def _on_new_connection() -> None:
        conn = server.nextPendingConnection()
        if conn is None:
            return
        if conn.waitForReadyRead(300):
            conn.readAll()
        conn.disconnectFromServer()
        if hasattr(app, "_rm_window"):
            w = app._rm_window
            w.show()
            w.raise_()
            w.activateWindow()

    server.newConnection.connect(_on_new_connection)
    server.listen(SINGLETON_KEY)

    window = MainWindow(cfg)
    app._rm_window = window
    app._rm_server = server
    if not cfg.get("start_minimized", False):
        window.show()
    else:
        local_log("GUI 启动即最小化至托盘")
    QTimer.singleShot(0, lambda: apply_native_titlebar_theme(
        window, resolved_theme(cfg) is DARK
    ))
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
