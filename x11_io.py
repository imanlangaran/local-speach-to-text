import subprocess
import threading
import time
from typing import Callable, Optional

from pynput.keyboard import Controller as KeyController, Key
from Xlib import X, XK, display


def copy_to_clipboard(text: str) -> None:
    """Store text in the X11 clipboard using xclip."""
    proc = subprocess.Popen(
        ["xclip", "-selection", "clipboard"],
        stdin=subprocess.PIPE,
        close_fds=True,
    )
    proc.communicate(input=text.encode("utf-8"))


def get_active_window_class() -> str:
    """Return lowercase WM_CLASS of the currently focused X11 window, or ''."""
    d = None
    try:
        d = display.Display()
        win = d.get_input_focus().focus
        while win and not isinstance(win, int):
            wm_class = win.get_wm_class()
            if wm_class:
                return " ".join(wm_class).lower()
            tree = win.query_tree()
            win = tree.parent
            if win == d.screen().root:
                break
    except Exception:
        return ""
    finally:
        if d is not None:
            try:
                d.close()
            except Exception:
                pass
    return ""


def paste_into_active_window(
    text: str,
    mode: str = "auto",
    terminal_classes: Optional[list[str]] = None,
) -> None:
    """Copy text to clipboard and paste/type it at the current cursor."""
    copy_to_clipboard(text)
    time.sleep(0.06)

    kb = KeyController()
    if mode == "type":
        kb.type(text)
        return

    use_shift = False
    if mode == "ctrl_shift_v":
        use_shift = True
    elif mode == "auto":
        wm_class = get_active_window_class()
        terms = [t.lower() for t in (terminal_classes or [])]
        use_shift = any(t in wm_class for t in terms)

    if use_shift:
        with kb.pressed(Key.ctrl):
            with kb.pressed(Key.shift):
                kb.tap("v")
    else:
        with kb.pressed(Key.ctrl):
            kb.tap("v")


class RecordingKeyGrabber:
    """Temporarily grabs Enter and Escape on X11 root window during recording."""

    def __init__(
        self,
        grab_enter: bool = True,
        grab_escape: bool = True,
        on_enter: Optional[Callable[[], None]] = None,
        on_escape: Optional[Callable[[], None]] = None,
    ):
        self.grab_enter = grab_enter
        self.grab_escape = grab_escape
        self.on_enter = on_enter
        self.on_escape = on_escape
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        if not self.grab_enter and not self.grab_escape:
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()

    def _run(self) -> None:
        d = None
        root = None
        grabbed: list[tuple[int, int]] = []
        try:
            d = display.Display()
            root = d.screen().root
            mod_masks = [0, X.LockMask, X.Mod2Mask, X.LockMask | X.Mod2Mask]

            enter_code = d.keysym_to_keycode(XK.XK_Return) if self.grab_enter else 0
            esc_code = d.keysym_to_keycode(XK.XK_Escape) if self.grab_escape else 0

            for code in (enter_code, esc_code):
                if code:
                    for mask in mod_masks:
                        root.grab_key(code, mask, True, X.GrabModeAsync, X.GrabModeAsync)
                        grabbed.append((code, mask))
            d.sync()

            while not self._stop_event.is_set():
                if d.pending_events() > 0:
                    ev = d.next_event()
                    if ev.type == X.KeyPress:
                        if enter_code and ev.detail == enter_code and self.on_enter:
                            self.on_enter()
                            break
                        if esc_code and ev.detail == esc_code and self.on_escape:
                            self.on_escape()
                            break
                else:
                    time.sleep(0.02)
        except Exception:
            pass
        finally:
            if d is not None and root is not None:
                for code, mask in grabbed:
                    try:
                        root.ungrab_key(code, mask)
                    except Exception:
                        pass
                try:
                    d.sync()
                    d.close()
                except Exception:
                    pass
