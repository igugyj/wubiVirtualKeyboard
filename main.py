# -*- coding: UTF-8 -*-
"""五笔 86 字根键盘悬浮窗。

字根数据保存在 assets/roots-table.tsv 中，使用私用区（PUA）码位编码；
assets/WubiUnits.ttf 负责把这些码位渲染成字根字形。
"""

from __future__ import annotations

import getpass
import json
import os
import re
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt, QThread, Signal
from PySide6.QtGui import (
    QAction,
    QColor,
    QFont,
    QFontDatabase,
    QFontMetricsF,
    QIcon,
    QPainter,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QApplication,
    QMenu,
    QMessageBox,
    QSystemTrayIcon,
    QWidget,
)
from pynput import keyboard

# ---------------------------------------------------------------------------
# 用户可调参数
# ---------------------------------------------------------------------------
KEYBOARD_SCALE = 0.6  # 整体缩放比例，1.0 为默认大小
BACKGROUND_OPACITY = 0.4  # 面板与键帽背景透明度，0.0 全透明，1.0 不透明
FONT_OPACITY = 1.0  # 文字透明度，通常保持 1.0
TOGGLE_HOTKEY = "<alt>+f"  # 显示/隐藏快捷键（pynput 语法，如 "<ctrl>+<alt>+k"）

# M 位于下排右侧，Z 为万能键。
KEYBOARD_ROWS = ("QWERTYUIOP", "ASDFGHJKL", "ZXCVBNM")
ROW_OFFSETS = (0, 0, 1)  # 下排向右错开一个键位

LEVEL1_CODES = {
    "Q": "我",
    "W": "人",
    "E": "有",
    "R": "的",
    "T": "和",
    "Y": "主",
    "U": "产",
    "I": "不",
    "O": "为",
    "P": "这",
    "A": "工",
    "S": "要",
    "D": "在",
    "F": "地",
    "G": "一",
    "H": "上",
    "J": "是",
    "K": "中",
    "L": "国",
    "X": "经",
    "C": "以",
    "V": "发",
    "B": "了",
    "N": "民",
    "M": "同",
}

# 浅色区分五个区；Z 使用中性色。
ZONE_STYLES = {
    "1": (QColor("#dcebf8"), QColor("#9cc2e5"), QColor("#2f5d8a")),
    "2": (QColor("#f8dede"), QColor("#dfa7a7"), QColor("#8a3a3a")),
    "3": (QColor("#fbf5cf"), QColor("#decc7d"), QColor("#7a5a00")),
    "4": (QColor("#d9f0e3"), QColor("#8fceb0"), QColor("#2f6b4f")),
    "5": (QColor("#e2def5"), QColor("#aaa0d8"), QColor("#4a3f7a")),
}
Z_STYLE = (QColor("#f1f3f5"), QColor("#c8cdd3"), QColor("#6c757d"))

_HOTKEY_NAMES = {
    "<alt>": "Alt",
    "<alt_l>": "Alt",
    "<alt_r>": "Alt",
    "<ctrl>": "Ctrl",
    "<ctrl_l>": "Ctrl",
    "<ctrl_r>": "Ctrl",
    "<shift>": "Shift",
    "<shift_l>": "Shift",
    "<shift_r>": "Shift",
    "<cmd>": "Win",
    "<cmd_l>": "Win",
    "<cmd_r>": "Win",
}


def format_hotkey(spec: str) -> str:
    parts = []
    for token in spec.split("+"):
        token = token.strip()
        if not token:
            continue
        display = _HOTKEY_NAMES.get(token.lower())
        if display is None:
            display = token.upper() if len(token) == 1 else token
        parts.append(display)
    return "+".join(parts)


HOTKEY_LABEL = format_hotkey(TOGGLE_HOTKEY)


# ---------------------------------------------------------------------------
# 外部配置
# ---------------------------------------------------------------------------
CONFIG_NAME = "config.json"
_CONFIG_RANGES = {
    "KEYBOARD_SCALE": (0.2, 2.0),
    "BACKGROUND_OPACITY": (0.0, 1.0),
    "FONT_OPACITY": (0.0, 1.0),
}


def config_path() -> Path:
    """配置文件放在程序旁边：打包后是 main.exe 所在目录，不是 _MEIPASS。"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / CONFIG_NAME
    return Path(__file__).resolve().parent / CONFIG_NAME


def _config_number(data: dict, name: str, errors: list[str]) -> float | None:
    if name not in data:
        return None
    value = data[name]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        errors.append(f"{name} 必须是数字")
        return None
    low, high = _CONFIG_RANGES[name]
    result = float(value)
    if not low <= result <= high:
        errors.append(f"{name} 必须在 {low} ~ {high} 之间")
        return None
    return result


def load_user_config() -> str | None:
    """读取程序目录下的 config.json 覆盖可调参数；返回需要提示的错误。"""
    global KEYBOARD_SCALE, BACKGROUND_OPACITY, FONT_OPACITY, TOGGLE_HOTKEY, HOTKEY_LABEL

    path = config_path()
    if not path.exists():
        defaults = {
            "KEYBOARD_SCALE": KEYBOARD_SCALE,
            "BACKGROUND_OPACITY": BACKGROUND_OPACITY,
            "FONT_OPACITY": FONT_OPACITY,
            "TOGGLE_HOTKEY": TOGGLE_HOTKEY,
        }
        try:
            path.write_text(
                json.dumps(defaults, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
        except OSError:
            pass  # 目录不可写时静默使用内置默认值
        return None

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return f"无法读取 {path.name}：{exc}"
    if not isinstance(data, dict):
        return f"{path.name} 的顶层必须是 JSON 对象"

    errors: list[str] = []
    for name in _CONFIG_RANGES:
        value = _config_number(data, name, errors)
        if value is None:
            continue
        if name == "KEYBOARD_SCALE":
            KEYBOARD_SCALE = value
        elif name == "BACKGROUND_OPACITY":
            BACKGROUND_OPACITY = value
        else:
            FONT_OPACITY = value

    if "TOGGLE_HOTKEY" in data:
        hotkey = data["TOGGLE_HOTKEY"]
        if not isinstance(hotkey, str):
            errors.append("TOGGLE_HOTKEY 必须是字符串")
        else:
            try:
                keyboard.HotKey.parse(hotkey)
            except Exception as exc:
                errors.append(f"TOGGLE_HOTKEY 无效：{exc}")
            else:
                TOGGLE_HOTKEY = hotkey
                HOTKEY_LABEL = format_hotkey(hotkey)

    return "；".join(errors) if errors else None


def background_color(color: QColor | str) -> QColor:
    result = QColor(color)
    result.setAlphaF(max(0.0, min(1.0, BACKGROUND_OPACITY)))
    return result


def text_color(color: QColor | str) -> QColor:
    result = QColor(color)
    result.setAlphaF(max(0.0, min(1.0, FONT_OPACITY)))
    return result


def app_dir() -> Path:
    if hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent


def resource_path(*parts: str) -> str:
    return str(app_dir().joinpath(*parts))


@dataclass(frozen=True)
class KeySpec:
    letter: str
    zone: str
    name: str
    roots: tuple[tuple[str, ...], ...]


def _cell_lines(cell: str) -> list[list[str]]:
    """把 "`字根`<br>`字根`" 形式的单元格拆成逐行字根列表。"""
    lines: list[list[str]] = []
    for chunk in cell.replace("`", "").split("<br>"):
        glyphs = [char for char in chunk if not char.isspace()]
        if glyphs:
            lines.append(glyphs)
    return lines


def load_key_data(tsv_path: str) -> dict[str, KeySpec]:
    data: dict[str, KeySpec] = {}
    text = Path(tsv_path).read_text(encoding="utf-8")

    for line in text.splitlines():
        match = re.match(r"^([A-Z])〈(\d{2})〉\t(.*)$", line)
        if not match:
            continue
        letter, zone, rest = match.groups()
        cells = rest.split("\t")

        name_lines = _cell_lines(cells[1]) if len(cells) > 1 else []
        root_lines = _cell_lines(cells[2]) if len(cells) > 2 else []
        if not name_lines:
            continue

        name = name_lines[0][0]
        extra_name_roots = name_lines[0][1:]
        if extra_name_roots:
            if root_lines:
                root_lines[0] = extra_name_roots + root_lines[0]
            else:
                root_lines = [extra_name_roots]

        data[letter] = KeySpec(
            letter=letter,
            zone=zone,
            name=name,
            roots=tuple(tuple(line) for line in root_lines),
        )

    data["Z"] = KeySpec(letter="Z", zone="", name="", roots=())
    return data


def load_wubi_font() -> tuple[str, bool]:
    font_id = QFontDatabase.addApplicationFont(resource_path("assets", "WubiUnits.ttf"))
    if font_id == -1:
        return "", False
    families = QFontDatabase.applicationFontFamilies(font_id)
    return (families[0], True) if families else ("", False)


class WubiWindow(QWidget):
    visibility_changed = Signal(bool)

    def __init__(self, keys: dict[str, KeySpec], wubi_family: str):
        super().__init__()
        self.keys = keys
        self.wubi_family = wubi_family
        self.ui_family = QFontDatabase.systemFont(
            QFontDatabase.SystemFont.GeneralFont
        ).family()
        self.mono_family = QFontDatabase.systemFont(
            QFontDatabase.SystemFont.FixedFont
        ).family()
        self.pressed: set[str] = set()

        base_w, base_h = 104, 130
        base_gap, base_pad = 6, 10
        screen = QApplication.primaryScreen().availableGeometry()
        full_w = 10 * base_w + 9 * base_gap + 2 * base_pad
        full_h = 3 * base_h + 2 * base_gap + 2 * base_pad
        fit_scale = min(
            1.0,
            (screen.width() - 24) / full_w,
            (screen.height() * 0.60) / full_h,
        )
        scale = fit_scale * KEYBOARD_SCALE
        self.key_w = max(48, int(base_w * scale))
        self.key_h = max(64, int(base_h * scale))
        self.gap = max(3, int(base_gap * scale))
        self.pad = max(4, int(base_pad * scale))

        width = 10 * self.key_w + 9 * self.gap + 2 * self.pad
        height = 3 * self.key_h + 2 * self.gap + 2 * self.pad
        self.setFixedSize(width, height)
        self.move(
            screen.left() + (screen.width() - width) // 2,
            screen.bottom() - height - 12,
        )

        self.setWindowTitle("五笔字根键盘")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

    def set_key_pressed(self, letter: str) -> None:
        if letter in self.keys and letter not in self.pressed:
            self.pressed.add(letter)
            self.update()

    def set_key_released(self, letter: str) -> None:
        if letter in self.pressed:
            self.pressed.discard(letter)
            self.update()

    def toggle_visibility(self) -> None:
        if self.isVisible():
            self.pressed.clear()
            self.hide()
        else:
            self.show()
            self.raise_()
        self.visibility_changed.emit(self.isVisible())

    def _key_rect(self, row: int, col: int) -> QRectF:
        x = self.pad + (ROW_OFFSETS[row] + col) * (self.key_w + self.gap)
        y = self.pad + row * (self.key_h + self.gap)
        return QRectF(x, y, self.key_w, self.key_h)

    def _fit_root_font(self, lines: tuple[tuple[str, ...], ...], rect: QRectF) -> int:
        for size in range(max(12, int(self.key_h * 0.20)), 8, -1):
            font = QFont(self.wubi_family)
            font.setPixelSize(size)
            metrics = QFontMetricsF(font)
            spacing = max(0.0, size * 0.06)
            total_h = metrics.height() * 1.04 * len(lines)
            max_w = max(
                sum(metrics.horizontalAdvance(char) for char in line)
                + spacing * (len(line) - 1)
                for line in lines
            )
            if total_h <= rect.height() and max_w <= rect.width():
                return size
        return 8

    def _draw_key(self, painter: QPainter, rect: QRectF, letter: str) -> None:
        spec = self.keys.get(letter)
        if spec is None:
            return

        fill, border, accent = Z_STYLE if letter == "Z" else ZONE_STYLES[spec.zone[0]]
        pressed = letter in self.pressed
        if pressed:
            border = QColor("#e0a800")

        border_paint = background_color(border)
        if pressed:
            border_paint.setAlphaF(min(1.0, BACKGROUND_OPACITY + 0.30))
        painter.setPen(QPen(border_paint, 2.4 if pressed else 1.0))
        painter.setBrush(background_color(fill))
        painter.drawRoundedRect(rect, 10, 10)

        if pressed:
            highlight = background_color(QColor("#ffd666"))
            highlight.setAlphaF(min(1.0, BACKGROUND_OPACITY + 0.20))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(highlight)
            painter.drawRoundedRect(rect.adjusted(1.5, 1.5, -1.5, -1.5), 9, 9)

        # 左上：键名字根（连敲四下出现的字）
        name_size = max(18, int(self.key_w * 0.28))
        name_font = QFont(self.wubi_family if letter != "Z" else self.ui_family)
        name_font.setPixelSize(name_size)
        painter.setFont(name_font)
        painter.setPen(text_color("#2f3542"))
        name_text = spec.name if letter != "Z" else "Z"
        name_rect = QRectF(
            rect.left() + 8,
            rect.top() + 3,
            rect.width() * 0.55,
            rect.height() * 0.30,
        )
        painter.drawText(
            name_rect,
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            name_text,
        )

        # 右上角提示：键名需要连敲四下
        hint_font = QFont(self.ui_family)
        hint_font.setPixelSize(max(8, int(self.key_w * 0.085)))
        painter.setFont(hint_font)
        painter.setPen(text_color("#9aa0a6"))
        painter.drawText(
            QRectF(
                rect.right() - self.key_w * 0.25,
                rect.top() + 5,
                self.key_w * 0.25 - 7,
                rect.height() * 0.22,
            ),
            int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop),
            "×4",
        )

        # 中部：基本字根，保留 assets/roots-table.tsv 中的换行顺序
        root_rect = QRectF(
            rect.left() + 5,
            rect.top() + rect.height() * 0.30,
            rect.width() - 10,
            rect.height() * 0.47,
        )
        if spec.roots:
            size = self._fit_root_font(spec.roots, root_rect)
            root_font = QFont(self.wubi_family)
            root_font.setPixelSize(size)
            metrics = QFontMetricsF(root_font)
            spacing = max(0.0, size * 0.06)
            line_h = metrics.height() * 1.04
            total_h = line_h * len(spec.roots)
            baseline = root_rect.center().y() - total_h / 2 + metrics.ascent()
            painter.save()
            painter.setClipRect(root_rect)
            painter.setFont(root_font)
            painter.setPen(text_color("#343a40"))
            for line in spec.roots:
                widths = [metrics.horizontalAdvance(char) for char in line]
                line_w = sum(widths) + spacing * (len(line) - 1)
                x = root_rect.center().x() - line_w / 2
                for char, char_w in zip(line, widths):
                    painter.drawText(QPointF(x, baseline), char)
                    x += char_w + spacing
                baseline += line_h
            painter.restore()
        elif letter == "Z":
            center_font = QFont(self.ui_family)
            center_font.setPixelSize(max(10, int(self.key_w * 0.12)))
            painter.setFont(center_font)
            painter.setPen(text_color("#8a9099"))
            painter.drawText(
                root_rect,
                int(Qt.AlignmentFlag.AlignCenter),
                "万能键",
            )

        # 左下：区号 + 字母
        bottom_baseline = rect.bottom() - max(7, int(self.key_h * 0.055))
        meta_size = max(11, int(self.key_w * 0.145))
        zone_font = QFont(self.mono_family)
        zone_font.setPixelSize(meta_size)
        letter_font = QFont(self.mono_family)
        letter_font.setPixelSize(meta_size)
        letter_font.setBold(True)
        zone_text = spec.zone
        painter.setFont(zone_font)
        painter.setPen(text_color("#7a8088"))
        painter.drawText(QPointF(rect.left() + 8, bottom_baseline), zone_text)
        zone_w = QFontMetricsF(zone_font).horizontalAdvance(zone_text)
        painter.setFont(letter_font)
        painter.setPen(text_color("#2f3542"))
        painter.drawText(
            QPointF(rect.left() + 8 + zone_w + 4, bottom_baseline),
            letter,
        )

        # 右下：一级简码
        code = LEVEL1_CODES.get(letter, "")
        if code:
            code_font = QFont(self.ui_family)
            code_font.setPixelSize(max(16, int(self.key_w * 0.22)))
            code_font.setBold(True)
            painter.setFont(code_font)
            painter.setPen(text_color(accent))
            code_w = QFontMetricsF(code_font).horizontalAdvance(code)
            painter.drawText(
                QPointF(rect.right() - 8 - code_w, bottom_baseline),
                code,
            )

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt API)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        panel_border = background_color("#ffffff")
        panel_border.setAlphaF(min(1.0, BACKGROUND_OPACITY + 0.20))
        painter.setPen(QPen(panel_border, 1))
        painter.setBrush(background_color("#ffffff"))
        painter.drawRoundedRect(
            QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 16, 16
        )

        for row, letters in enumerate(KEYBOARD_ROWS):
            for col, letter in enumerate(letters):
                self._draw_key(painter, self._key_rect(row, col), letter)

        # 下排右侧留白处放操作提示
        hint_rect = QRectF(
            self.pad + 8 * (self.key_w + self.gap),
            self.pad + 2 * (self.key_h + self.gap),
            2 * self.key_w + self.gap,
            self.key_h,
        )
        hint_font = QFont(self.ui_family)
        hint_font.setPixelSize(max(10, int(self.key_w * 0.11)))
        painter.setFont(hint_font)
        painter.setPen(text_color("#8a9099"))
        painter.drawText(
            hint_rect,
            int(Qt.AlignmentFlag.AlignCenter),
            f"{HOTKEY_LABEL}\n显示 / 隐藏",
        )


class KeyboardListener(QThread):
    key_pressed = Signal(str)
    key_released = Signal(str)
    toggle_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._listener: keyboard.Listener | None = None
        try:
            hotkey_keys = keyboard.HotKey.parse(TOGGLE_HOTKEY)
        except Exception as exc:
            raise ValueError(f"无效的 TOGGLE_HOTKEY {TOGGLE_HOTKEY!r}: {exc}") from exc
        self._hotkey = keyboard.HotKey(hotkey_keys, self._on_hotkey)

    def run(self) -> None:
        self._listener = keyboard.Listener(
            on_press=self._on_press,
            on_release=self._on_release,
        )
        self._listener.start()
        self._listener.join()

    def stop(self) -> None:
        if self._listener is not None:
            self._listener.stop()

    @staticmethod
    def _letter_from_key(key) -> str | None:
        char = getattr(key, "char", None)
        if char and len(char) == 1 and char.isalpha():
            return char.upper()
        vk = getattr(key, "vk", None)
        if isinstance(vk, int) and 65 <= vk <= 90:
            return chr(vk)
        return None

    def _on_hotkey(self) -> None:
        self.toggle_requested.emit()

    def _on_press(self, key) -> None:
        try:
            if self._listener is not None:
                self._hotkey.press(self._listener.canonical(key))
            letter = self._letter_from_key(key)
            if letter is not None:
                self.key_pressed.emit(letter)
        except Exception as exc:
            print(f"Press error: {exc}")

    def _on_release(self, key) -> None:
        try:
            if self._listener is not None:
                self._hotkey.release(self._listener.canonical(key))
            letter = self._letter_from_key(key)
            if letter is not None:
                self.key_released.emit(letter)
        except Exception as exc:
            print(f"Release error: {exc}")


def make_icon() -> QIcon:
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#9cc2e5"))
    painter.drawRoundedRect(QRectF(2, 2, 60, 60), 14, 14)
    font = QFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont))
    font.setPixelSize(38)
    font.setBold(True)
    painter.setFont(font)
    painter.setPen(QColor("#ffffff"))
    painter.drawText(QRectF(0, 0, 64, 64), int(Qt.AlignmentFlag.AlignCenter), "五")
    painter.end()
    return QIcon(pixmap)


def create_tray(app: QApplication, window: WubiWindow) -> QSystemTrayIcon:
    tray = QSystemTrayIcon(make_icon(), app)
    menu = QMenu()
    toggle_action = QAction(f"隐藏键盘（{HOTKEY_LABEL}）", menu)
    toggle_action.triggered.connect(window.toggle_visibility)
    quit_action = QAction("退出", menu)
    quit_action.triggered.connect(app.quit)
    menu.addAction(toggle_action)
    menu.addSeparator()
    menu.addAction(quit_action)
    tray.setContextMenu(menu)
    tray.setToolTip(f"五笔字根键盘 · {HOTKEY_LABEL} 显示/隐藏")

    def on_visibility_changed(visible: bool) -> None:
        state = "隐藏" if visible else "显示"
        toggle_action.setText(f"{state}键盘（{HOTKEY_LABEL}）")

    window.visibility_changed.connect(on_visibility_changed)

    def on_activated(reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            window.toggle_visibility()

    tray.activated.connect(on_activated)
    tray.show()
    return tray


LOCK_PATH = (
    Path(tempfile.gettempdir()) / f"wubi-virtual-keyboard-{getpass.getuser()}.lock"
)


def _pid_alive(pid: int) -> bool:
    """Return True if *pid* is a currently running process."""
    if pid <= 0:
        return False
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.windll.kernel32
        kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.GetExitCodeProcess.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(wintypes.DWORD),
        ]
        kernel32.GetExitCodeProcess.restype = wintypes.BOOL
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = kernel32.OpenProcess(
            0x1000, False, pid
        )  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        try:
            code = wintypes.DWORD()
            if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
                return False
            return code.value == 259  # STILL_ACTIVE
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def acquire_lock() -> bool:
    """Create the lock file exclusively; False means another live instance owns it."""
    for _ in range(2):
        try:
            fd = os.open(LOCK_PATH, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            try:
                owner = int(LOCK_PATH.read_text(encoding="ascii").strip())
            except (OSError, ValueError):
                owner = 0
            if _pid_alive(owner):
                return False
            try:  # stale lock left behind by a crashed instance
                LOCK_PATH.unlink()
            except OSError:
                return False
            continue
        try:
            os.write(fd, str(os.getpid()).encode("ascii"))
        finally:
            os.close(fd)
        return True
    return False


def release_lock() -> None:
    """Remove the lock file only if it still belongs to this process."""
    try:
        if LOCK_PATH.read_text(encoding="ascii").strip() == str(os.getpid()):
            LOCK_PATH.unlink()
    except (OSError, ValueError):
        pass


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("五笔字根键盘")
    app.setQuitOnLastWindowClosed(False)

    config_error = load_user_config()
    if config_error:
        QMessageBox.warning(
            None,
            "五笔字根键盘",
            f"配置文件有误，已使用默认值：\n{config_error}",
        )

    if not acquire_lock():
        QMessageBox.information(
            None,
            "五笔字根键盘",
            f"程序已经在运行。\n按 {HOTKEY_LABEL} 显示或隐藏键盘。",
        )
        return 1
    app.aboutToQuit.connect(release_lock)

    wubi_family, font_loaded = load_wubi_font()
    if not font_loaded:
        QMessageBox.critical(
            None,
            "五笔字根键盘",
            "找不到字根字体 assets/WubiUnits.ttf，无法显示字根。",
        )
        release_lock()
        return 1

    keys = load_key_data(resource_path("assets/roots-table.tsv"))
    window = WubiWindow(keys, wubi_family)
    tray = create_tray(app, window)
    app.setWindowIcon(make_icon())

    listener = KeyboardListener()
    listener.key_pressed.connect(window.set_key_pressed)
    listener.key_released.connect(window.set_key_released)
    listener.toggle_requested.connect(window.toggle_visibility)
    listener.start()

    window.show()
    app.aboutToQuit.connect(tray.hide)
    exit_code = app.exec()

    listener.stop()
    listener.wait(2000)
    release_lock()
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
