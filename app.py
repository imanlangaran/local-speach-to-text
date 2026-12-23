import argparse
import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

from PyQt5.QtCore import QObject, Qt, pyqtSignal, pyqtSlot
from PyQt5.QtWidgets import QApplication
from pynput import keyboard

from hotkeys import KdeGlobalHotkeys, KdeRecordingKeyGrabber, kde_global_shortcuts_available
from island_ui import DynamicIslandWindow
from settings_ui import SettingsDialog
from stt_engine import ParakeetSTT
from version import __version__
from x11_io import RecordingKeyGrabber, copy_to_clipboard, paste_into_active_window

APP_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR))
CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "voice-island"
CONFIG_PATH = APP_DIR / "config.json" if (APP_DIR / "config.json").exists() else (CONFIG_DIR / "config.json")
EXAMPLE_CONFIG_PATH = BUNDLE_DIR / "config.example.json"
SOCKET_PATH = "/tmp/voice-island.sock"


def load_config() -> dict:
    if not CONFIG_PATH.exists() and EXAMPLE_CONFIG_PATH.exists():
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(EXAMPLE_CONFIG_PATH.read_text(encoding="utf-8"), encoding="utf-8")
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    if "model_dir" in cfg:
        cfg["model_dir"] = os.path.expanduser(cfg["model_dir"])
    return cfg


class VoiceIslandController(QObject):
    cmd_toggle = pyqtSignal()
    cmd_insert = pyqtSignal()
    cmd_copy = pyqtSignal()
    cmd_cancel = pyqtSignal()
    cmd_settings = pyqtSignal()
    transcription_done = pyqtSignal(str, str)  # (text, action: "insert" | "copy")
    transcription_failed = pyqtSignal(str)

    def __init__(self, cfg: dict):
        super().__init__()
        self.cfg = cfg
        ui_cfg = cfg.get("ui", {})
        self.window = DynamicIslandWindow(
            width_px=int(ui_cfg.get("width_px", 340)),
            height_px=int(ui_cfg.get("height_px", 46)),
            pos_x=ui_cfg.get("pos_x"),
            pos_y=ui_cfg.get("pos_y"),
        )
        self.stt = ParakeetSTT(
            model_dir=os.path.expanduser(cfg["model_dir"]),
            num_threads=int(cfg.get("num_threads", 4)),
            sample_rate=int(cfg.get("sample_rate", 16000)),
        )
        rec_keys = cfg.get("recording_keys", {})
        hk_cfg = cfg.get("hotkeys", {})
        grabber_cls = KdeRecordingKeyGrabber if kde_global_shortcuts_available() else RecordingKeyGrabber
        self.grabber = grabber_cls(
            grab_enter=bool(rec_keys.get("insert_on_enter", True)),
            grab_escape=bool(rec_keys.get("cancel_on_escape", True)),
            copy_hotkey=hk_cfg.get("copy_only"),
            on_enter=self.cmd_insert.emit,
            on_escape=self.cmd_cancel.emit,
            on_copy=self.cmd_copy.emit,
        )

        self._busy_transcribing = False
        self._hotkey_listener = None
        self._settings_dlg = None

        self.window.insert_clicked.connect(self.stop_and_insert)
        self.window.copy_clicked.connect(self.stop_and_copy)
        self.window.cancel_clicked.connect(self.cancel_recording)
        self.window.settings_clicked.connect(self.open_settings)
        self.window.position_changed.connect(self._on_position_changed)

        self.cmd_toggle.connect(self.toggle_recording)
        self.cmd_insert.connect(self.stop_and_insert)
        self.cmd_copy.connect(self.stop_and_copy)
        self.cmd_cancel.connect(self.cancel_recording)
        self.cmd_settings.connect(self.open_settings)
        self.transcription_done.connect(self._on_transcription_done)
        self.transcription_failed.connect(self._on_transcription_failed)

        # Preload Parakeet model in the background so dictation is instant
        threading.Thread(target=self._preload_model, daemon=True).start()

    def _preload_model(self) -> None:
        try:
            self.stt.load()
        except Exception as exc:
            print(f"[voice-island] Failed to preload model: {exc}", file=sys.stderr)

    @pyqtSlot()
    def toggle_recording(self) -> None:
        if self._busy_transcribing:
            return
        if self.stt.is_recording:
            self.stop_and_insert()
        else:
            self.start_recording()

    def start_recording(self) -> None:
        if self.stt.is_recording or self._busy_transcribing:
            return
        self.window.show_listening()
        try:
            self.stt.start_recording(level_callback=self.window.level_received.emit)
        except Exception as exc:
            print(f"[voice-island] Failed to start recording: {exc}", file=sys.stderr)
            self.window.show_toast("Mic error", color="#EF4444", duration_ms=1400)
            return
        self.grabber.start()

    @pyqtSlot()
    def stop_and_insert(self) -> None:
        self._finish_recording("insert")

    @pyqtSlot()
    def stop_and_copy(self) -> None:
        self._finish_recording("copy")

    @pyqtSlot()
    def cancel_recording(self) -> None:
        self.grabber.stop()
        if self.stt.is_recording:
            self.stt.stop_recording()
        self._busy_transcribing = False
        self.window.show_toast("Cancelled", color="#94A3B8", duration_ms=700)

    @pyqtSlot()
    def open_settings(self) -> None:
        if self._settings_dlg is not None and self._settings_dlg.isVisible():
            self._settings_dlg.raise_()
            self._settings_dlg.activateWindow()
            return
        self._settings_dlg = SettingsDialog(CONFIG_PATH, on_saved=self.apply_config)
        self._settings_dlg.setAttribute(Qt.WA_DeleteOnClose, True)
        self._settings_dlg.destroyed.connect(lambda: setattr(self, "_settings_dlg", None))
        self._settings_dlg.show()
        self._settings_dlg.raise_()
        self._settings_dlg.activateWindow()

    @pyqtSlot(int, int)
    def _on_position_changed(self, x: int, y: int) -> None:
        ui_cfg = self.cfg.setdefault("ui", {})
        ui_cfg["pos_x"] = x
        ui_cfg["pos_y"] = y
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(self.cfg, f, indent=2)
            f.write("\n")

    def apply_config(self, new_cfg: dict) -> None:
        old_model = self.cfg.get("model_dir")
        old_threads = self.cfg.get("num_threads")
        self.cfg = new_cfg
        rec_keys = new_cfg.get("recording_keys", {})
        self.grabber.grab_enter = bool(rec_keys.get("insert_on_enter", True))
        self.grabber.grab_escape = bool(rec_keys.get("cancel_on_escape", True))
        self.grabber.copy_hotkey = new_cfg.get("hotkeys", {}).get("copy_only")
        ui_cfg = new_cfg.get("ui", {})
        self.window.set_saved_layout(
            ui_cfg.get("pos_x"),
            ui_cfg.get("pos_y"),
            int(ui_cfg.get("width_px", 340)),
            int(ui_cfg.get("height_px", 46)),
        )
        start_hotkeys(self, new_cfg)
        if new_cfg.get("model_dir") != old_model or new_cfg.get("num_threads") != old_threads:
            if self.stt.is_recording:
                self.grabber.stop()
                self.stt.stop_recording()
                self.window.show_toast("Reloading…", color="#F59E0B", duration_ms=1000)
            self.stt = ParakeetSTT(
                model_dir=os.path.expanduser(new_cfg["model_dir"]),
                num_threads=int(new_cfg.get("num_threads", 4)),
                sample_rate=int(new_cfg.get("sample_rate", 16000)),
            )
            threading.Thread(target=self._preload_model, daemon=True).start()

    def _finish_recording(self, action: str) -> None:
        if not self.stt.is_recording or self._busy_transcribing:
            return
        self.grabber.stop()
        audio = self.stt.stop_recording()
        self._busy_transcribing = True
        self.window.show_transcribing()

        def _worker() -> None:
            try:
                text = self.stt.transcribe(audio)
                self.transcription_done.emit(text, action)
            except Exception as exc:
                self.transcription_failed.emit(str(exc))

        threading.Thread(target=_worker, daemon=True).start()

    @pyqtSlot(str, str)
    def _on_transcription_done(self, text: str, action: str) -> None:
        self._busy_transcribing = False
        if not text:
            self.window.show_toast("No speech", color="#94A3B8", duration_ms=900)
            return

        try:
            if action == "copy":
                copy_to_clipboard(text)
                self.window.show_toast("Copied ✓", color="#38BDF8", duration_ms=1100)
            else:
                paste_cfg = self.cfg.get("paste", {})
                paste_into_active_window(
                    text,
                    mode=paste_cfg.get("mode", "auto"),
                    terminal_classes=paste_cfg.get("terminal_classes", []),
                )
                self.window.show_toast("Inserted ✓", color="#22C55E", duration_ms=1000)
        except Exception as exc:
            print(f"[voice-island] Clipboard/paste error: {exc}", file=sys.stderr)
            self.window.show_toast("Paste failed", color="#EF4444", duration_ms=1400)

    @pyqtSlot(str)
    def _on_transcription_failed(self, err: str) -> None:
        self._busy_transcribing = False
        print(f"[voice-island] Transcription error: {err}", file=sys.stderr)
        self.window.show_toast("Error", color="#EF4444", duration_ms=1400)


def start_ipc_server(controller: VoiceIslandController) -> None:
    if os.path.exists(SOCKET_PATH):
        try:
            os.unlink(SOCKET_PATH)
        except OSError:
            pass

    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(SOCKET_PATH)
    srv.listen(8)

    def _serve() -> None:
        while True:
            try:
                conn, _ = srv.accept()
                with conn:
                    cmd = conn.recv(128).decode("utf-8", errors="ignore").strip()
                    if cmd == "toggle":
                        controller.cmd_toggle.emit()
                        conn.sendall(b"ok\n")
                    elif cmd == "insert":
                        controller.cmd_insert.emit()
                        conn.sendall(b"ok\n")
                    elif cmd == "copy":
                        controller.cmd_copy.emit()
                        conn.sendall(b"ok\n")
                    elif cmd == "cancel":
                        controller.cmd_cancel.emit()
                        conn.sendall(b"ok\n")
                    elif cmd == "settings":
                        controller.cmd_settings.emit()
                        conn.sendall(b"ok\n")
                    elif cmd == "status":
                        state = "recording" if controller.stt.is_recording else (
                            "ready" if controller.stt.is_loaded else "loading"
                        )
                        conn.sendall(f"{state}\n".encode("utf-8"))
                    else:
                        conn.sendall(b"unknown\n")
            except Exception:
                time.sleep(0.05)

    threading.Thread(target=_serve, daemon=True).start()


def start_hotkeys(controller: VoiceIslandController, cfg: dict) -> None:
    old_listener = controller._hotkey_listener
    controller._hotkey_listener = None
    if old_listener is not None:
        if isinstance(old_listener, KdeGlobalHotkeys):
            old_listener.stop()
        else:
            threading.Thread(target=old_listener.stop, daemon=True).start()
    hk_cfg = cfg.get("hotkeys", {})
    toggle_hk = hk_cfg.get("toggle_record")
    if not toggle_hk:
        return
    try:
        if kde_global_shortcuts_available():
            controller._hotkey_listener = KdeGlobalHotkeys(
                [("toggle_record", "Start / stop dictation", toggle_hk, controller.cmd_toggle.emit)]
            )
        else:
            listener = keyboard.GlobalHotKeys({toggle_hk: controller.cmd_toggle.emit})
            listener.daemon = True
            listener.start()
            controller._hotkey_listener = listener
    except Exception as exc:
        print(f"[voice-island] GlobalHotKeys warning: {exc}", file=sys.stderr)


def daemon_is_running() -> bool:
    if not os.path.exists(SOCKET_PATH):
        return False
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(1.0)
            s.connect(SOCKET_PATH)
            s.sendall(b"status")
            return bool(s.recv(128))
    except Exception:
        return False


def send_ipc(cmd: str) -> bool:
    if not os.path.exists(SOCKET_PATH):
        return False
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(2.0)
            s.connect(SOCKET_PATH)
            s.sendall(cmd.encode("utf-8"))
            resp = s.recv(128).decode("utf-8", errors="ignore").strip()
            if cmd == "status":
                print(resp)
            return True
    except Exception:
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Voice Island for Linux")
    parser.add_argument("-v", "--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "action",
        nargs="?",
        default="daemon",
        choices=["daemon", "toggle", "insert", "copy", "cancel", "settings", "status"],
    )
    args = parser.parse_args()

    if args.action != "daemon":
        if send_ipc(args.action):
            return 0
        if args.action == "status":
            print("stopped")
            return 1
        if args.action in ("toggle", "settings"):
            # Auto-start daemon in background if not running, then forward the action
            cmd = [sys.executable, "daemon"] if getattr(sys, "frozen", False) else [
                sys.executable, str(Path(__file__).resolve()), "daemon"
            ]
            subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            for _ in range(30):
                time.sleep(0.2)
                if send_ipc(args.action):
                    return 0
            print("[voice-island] Failed to start daemon", file=sys.stderr)
        return 1

    if daemon_is_running():
        return 0

    signal.signal(signal.SIGINT, signal.SIG_DFL)
    cfg = load_config()
    if (
        os.environ.get("WAYLAND_DISPLAY")
        and os.environ.get("DISPLAY")
        and "QT_QPA_PLATFORM" not in os.environ
    ):
        # XWayland lets the island and dialogs be positioned; native Wayland ignores move().
        os.environ["QT_QPA_PLATFORM"] = "xcb"
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    controller = VoiceIslandController(cfg)
    start_ipc_server(controller)
    start_hotkeys(controller, cfg)

    return app.exec_()


if __name__ == "__main__":
    raise SystemExit(main())
