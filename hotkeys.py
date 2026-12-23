"""KDE KGlobalAccel global-shortcut backend (works on Wayland and X11)."""

import sys
from typing import Callable, Optional

from PyQt5.QtCore import QMetaType, QObject, Qt, pyqtSlot
from PyQt5.QtDBus import QDBusArgument, QDBusConnection, QDBusMessage

KGA_SERVICE = "org.kde.kglobalaccel"
KGA_PATH = "/kglobalaccel"
KGA_IFACE = "org.kde.KGlobalAccel"
COMPONENT_UNIQUE = "voice-island"
COMPONENT_FRIENDLY = "Voice Island"
COMPONENT_PATH = "/component/" + COMPONENT_UNIQUE.replace("-", "_").replace(".", "_")
COMPONENT_IFACE = "org.kde.kglobalaccel.Component"

# KGlobalAccelD::SetShortcutFlag values: mark the action as present/active and
# write the supplied keys instead of only syncing from the saved config.
_KGA_SET_PRESENT = 2
_KGA_NO_AUTOLOADING = 4
_KGA_SET_SHORTCUT_FLAGS = _KGA_SET_PRESENT | _KGA_NO_AUTOLOADING

_MODIFIERS = {
    "<ctrl>": 0x04000000,
    "<alt>": 0x08000000,
    "<shift>": 0x02000000,
    "<cmd>": 0x10000000,
}

_SPECIAL_KEYS = {
    "<space>": Qt.Key_Space,
    "<enter>": Qt.Key_Return,
    "<tab>": Qt.Key_Tab,
    "<backspace>": Qt.Key_Backspace,
    "<delete>": Qt.Key_Delete,
    "<esc>": Qt.Key_Escape,
    "<up>": Qt.Key_Up,
    "<down>": Qt.Key_Down,
    "<left>": Qt.Key_Left,
    "<right>": Qt.Key_Right,
    "<home>": Qt.Key_Home,
    "<end>": Qt.Key_End,
    "<page_up>": Qt.Key_PageUp,
    "<page_down>": Qt.Key_PageDown,
    "<insert>": Qt.Key_Insert,
}
for _fn in range(1, 13):
    _SPECIAL_KEYS[f"<f{_fn}>"] = getattr(Qt, f"Key_F{_fn}")


def kde_global_shortcuts_available() -> bool:
    bus = QDBusConnection.sessionBus()
    if not bus.isConnected():
        return False
    return bool(bus.interface().isServiceRegistered(KGA_SERVICE).value())


def parse_qt_shortcut(hotkey_str: Optional[str]) -> Optional[int]:
    """Convert a pynput-style hotkey string to a Qt QKeySequence integer."""
    if not hotkey_str:
        return None
    parts = [p.strip().lower() for p in hotkey_str.split("+") if p.strip()]
    if not parts:
        return None

    modifiers = 0
    key = None
    for part in parts:
        if part in _MODIFIERS:
            modifiers |= _MODIFIERS[part]
            continue
        if part in _SPECIAL_KEYS:
            key = int(_SPECIAL_KEYS[part])
        elif len(part) == 1 and 32 <= ord(part) <= 126:
            key = ord(part.upper())
        else:
            return None
    if key is None:
        return None
    return key | modifiers


def _arg_strings(values) -> QDBusArgument:
    arg = QDBusArgument()
    arg.beginArray(QMetaType.QString)
    for value in values:
        arg.add(value, QMetaType.QString)
    arg.endArray()
    return arg


def _arg_ints(values) -> QDBusArgument:
    arg = QDBusArgument()
    arg.beginArray(QMetaType.Int)
    for value in values:
        arg.add(int(value), QMetaType.Int)
    arg.endArray()
    return arg


def _arg_uint(value) -> QDBusArgument:
    arg = QDBusArgument()
    arg.add(int(value), QMetaType.UInt)
    return arg


def _kga_call(method: str, *args):
    msg = QDBusMessage.createMethodCall(KGA_SERVICE, KGA_PATH, KGA_IFACE, method)
    msg.setArguments(list(args))
    reply = QDBusConnection.sessionBus().call(msg)
    if reply.type() == QDBusMessage.ErrorMessage:
        print(f"[voice-island] KGlobalAccel {method} failed: {reply.errorMessage()}", file=sys.stderr)
        return None
    return list(reply.arguments())


def _action_id(action_unique: str, action_friendly: str) -> list[str]:
    return [COMPONENT_UNIQUE, action_unique, COMPONENT_FRIENDLY, action_friendly]


class _KdeShortcutBase(QObject):
    def __init__(self):
        super().__init__()
        self._bus = QDBusConnection.sessionBus()
        self._callbacks: dict[str, Callable[[], None]] = {}
        self._action_ids: list[list[str]] = []
        self._connected = False

    def _connect(self) -> None:
        if not self._connected:
            self._connected = self._bus.connect(
                KGA_SERVICE,
                COMPONENT_PATH,
                COMPONENT_IFACE,
                "globalShortcutPressed",
                self._on_pressed,
            )
            if not self._connected:
                print("[voice-island] Failed to connect KGlobalAccel signal", file=sys.stderr)

    def _disconnect(self) -> None:
        if self._connected:
            self._bus.disconnect(
                KGA_SERVICE,
                COMPONENT_PATH,
                COMPONENT_IFACE,
                "globalShortcutPressed",
                self._on_pressed,
            )
            self._connected = False

    def _register(
        self,
        action_unique: str,
        action_friendly: str,
        hotkey: Optional[str],
        callback: Callable[[], None],
    ) -> None:
        seq = parse_qt_shortcut(hotkey)
        if seq is None:
            print(f"[voice-island] Unsupported shortcut for KDE: {hotkey}", file=sys.stderr)
            return
        action_id = _action_id(action_unique, action_friendly)
        self._connect()
        _kga_call("unRegister", _arg_strings(action_id))
        _kga_call("doRegister", _arg_strings(action_id))
        result = _kga_call(
            "setShortcut",
            _arg_strings(action_id),
            _arg_ints([seq]),
            _arg_uint(_KGA_SET_SHORTCUT_FLAGS),
        )
        if result is not None and not result:
            print(
                f"[voice-island] KDE refused shortcut {hotkey} (possibly already in use)",
                file=sys.stderr,
            )
        self._callbacks[action_unique] = callback
        self._action_ids.append(action_id)

    def _unregister_all(self) -> None:
        for action_id in self._action_ids:
            _kga_call("unRegister", _arg_strings(action_id))
        self._action_ids.clear()
        self._callbacks.clear()
        self._disconnect()

    @pyqtSlot(str, str, "qlonglong")
    def _on_pressed(self, component: str, action: str, timestamp: int) -> None:
        if component != COMPONENT_UNIQUE:
            return
        callback = self._callbacks.get(action)
        if callback is not None:
            callback()


class KdeGlobalHotkeys(_KdeShortcutBase):
    """Replacement for pynput.GlobalHotKeys based on KDE's KGlobalAccel."""

    def __init__(self, bindings: list[tuple[str, str, str, Callable[[], None]]]):
        super().__init__()
        try:
            for action_unique, friendly, hotkey, callback in bindings:
                self._register(action_unique, friendly, hotkey, callback)
        except Exception:
            self.stop()
            raise

    def stop(self) -> None:
        self._unregister_all()


class KdeRecordingKeyGrabber(_KdeShortcutBase):
    """Wayland-friendly replacement for x11_io.RecordingKeyGrabber."""

    def __init__(
        self,
        grab_enter: bool = True,
        grab_escape: bool = True,
        copy_hotkey: Optional[str] = None,
        on_enter: Optional[Callable[[], None]] = None,
        on_escape: Optional[Callable[[], None]] = None,
        on_copy: Optional[Callable[[], None]] = None,
    ):
        super().__init__()
        self.grab_enter = grab_enter
        self.grab_escape = grab_escape
        self.copy_hotkey = copy_hotkey
        self.on_enter = on_enter
        self.on_escape = on_escape
        self.on_copy = on_copy
        # Remove stale temporary actions left behind by a previous crash.
        for action_unique, friendly in (
            ("insert_on_enter", "Insert transcription"),
            ("cancel_on_escape", "Cancel dictation"),
            ("copy_only", "Copy transcription"),
        ):
            _kga_call("unRegister", _arg_strings(_action_id(action_unique, friendly)))

    def start(self) -> None:
        if self._action_ids:
            return
        if self.grab_enter and self.on_enter is not None:
            self._register("insert_on_enter", "Insert transcription", "<enter>", self.on_enter)
        if self.grab_escape and self.on_escape is not None:
            self._register("cancel_on_escape", "Cancel dictation", "<esc>", self.on_escape)
        if self.copy_hotkey and self.on_copy is not None:
            self._register("copy_only", "Copy transcription", self.copy_hotkey, self.on_copy)

    def stop(self) -> None:
        self._unregister_all()
