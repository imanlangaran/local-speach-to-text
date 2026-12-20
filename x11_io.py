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
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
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


_X11_SPECIAL_KEYSYMS = {
    "<space>": XK.XK_space,
    "<enter>": XK.XK_Return,
    "<tab>": XK.XK_Tab,
    "<backspace>": XK.XK_BackSpace,
    "<delete>": XK.XK_Delete,
    "<esc>": XK.XK_Escape,
    "<up>": XK.XK_Up,
    "<down>": XK.XK_Down,
    "<left>": XK.XK_Left,
    "<right>": XK.XK_Right,
    "<home>": XK.XK_Home,
    "<end>": XK.XK_End,
    "<page_up>": XK.XK_Page_Up,
    "<page_down>": XK.XK_Page_Down,
    "<insert>": XK.XK_Insert,
}
for _fn in range(1, 13):
    _X11_SPECIAL_KEYSYMS[f"<f{_fn}>"] = getattr(XK, f"XK_F{_fn}")


def parse_x11_hotkey(hotkey_str: Optional[str], d: display.Display) -> Optional[tuple[int, int]]:
    """Parse a pynput-style hotkey string into (keycode, modifier_mask) for X11 grab_key."""
    if not hotkey_str:
        return None
    parts = [p.strip().lower() for p in hotkey_str.split("+") if p.strip()]
    if not parts:
        return None

    mod_mask = 0
    key_token = None
    for part in parts:
        if part == "<ctrl>":
            mod_mask |= X.ControlMask
        elif part == "<shift>":
            mod_mask |= X.ShiftMask
        elif part == "<alt>":
            mod_mask |= X.Mod1Mask
        elif part == "<cmd>":
            mod_mask |= X.Mod4Mask
        else:
            key_token = part

    if not key_token:
        return None
    keysym = _X11_SPECIAL_KEYSYMS.get(key_token)
    if keysym is None and len(key_token) == 1:
        keysym = XK.string_to_keysym(key_token)
    if not keysym:
        return None
    keycode = d.keysym_to_keycode(keysym)
    if not keycode:
        return None
    return (keycode, mod_mask)


class RecordingKeyGrabber:
    """Temporarily grabs Enter, Escape, and Copy hotkey on X11 root window during recording."""

    def __init__(
        self,
        grab_enter: bool = True,
        grab_escape: bool = True,
        copy_hotkey: Optional[str] = None,
        on_enter: Optional[Callable[[], None]] = None,
        on_escape: Optional[Callable[[], None]] = None,
        on_copy: Optional[Callable[[], None]] = None,
    ):
        self.grab_enter = grab_enter
        self.grab_escape = grab_escape
        self.copy_hotkey = copy_hotkey
        self.on_enter = on_enter
        self.on_escape = on_escape
        self.on_copy = on_copy
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        if not self.grab_enter and not self.grab_escape and not self.copy_hotkey:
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
            lock_variants = [0, X.LockMask, X.Mod2Mask, X.LockMask | X.Mod2Mask]
            ignored_mask = X.LockMask | X.Mod2Mask

            enter_code = d.keysym_to_keycode(XK.XK_Return) if self.grab_enter else 0
            esc_code = d.keysym_to_keycode(XK.XK_Escape) if self.grab_escape else 0
            copy_spec = parse_x11_hotkey(self.copy_hotkey, d)

            for code in (enter_code, esc_code):
                if code:
                    for extra in lock_variants:
                        root.grab_key(code, extra, True, X.GrabModeAsync, X.GrabModeAsync)
                        grabbed.append((code, extra))

            if copy_spec is not None:
                copy_code, copy_mod = copy_spec
                for extra in lock_variants:
                    mask = copy_mod | extra
                    root.grab_key(copy_code, mask, True, X.GrabModeAsync, X.GrabModeAsync)
                    grabbed.append((copy_code, mask))
            else:
                copy_code, copy_mod = 0, 0

            d.sync()

            while not self._stop_event.is_set():
                if d.pending_events() > 0:
                    ev = d.next_event()
                    if ev.type == X.KeyPress:
                        clean_state = ev.state & ~ignored_mask
                        if copy_code and ev.detail == copy_code and clean_state == copy_mod and self.on_copy:
                            self.on_copy()
                            break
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
