# Changelog

All notable changes to this project will be documented in this file.

## [0.1.8] - 2026-12-23

### Fixed
- Mark KGlobalAccel actions as present when registering shortcuts (`SetPresent | NoAutoloading`). Without this flag KDE kept the component inactive, so pressing the configured recording hotkey or the recording keys (Enter/Esc/Copy) never triggered the daemon.
- Exit early if a Voice Island daemon is already listening, preventing a second instance from stealing the IPC socket and conflicting over global shortcuts.

## [0.1.7] - 2026-12-23

### Fixed
- Remove the bundled `libxkbcommon.so.0` from the release bundle so it always matches the host's `libxkbcommon-x11`. Mixing the older bundled library with the host X11 library caused a SIGSEGV in `QXcbKeyboard` on key release, crashing the daemon when opening Settings, changing shortcuts, or pressing a hotkey.

## [0.1.6] - 2026-12-23

### Fixed
- Fall back to the input device's default sample rate (resampling to 16 kHz) when 16 kHz capture is unsupported, and handle microphone/paste errors gracefully instead of aborting the daemon.

## [0.1.5] - 2026-12-23

### Fixed
- Pin `PyQt5==5.15.11` and `PyQt5-Qt5==5.15.2` to avoid the `PyQt5-Qt5 5.15.19` segfault that crashed both source runs and headless CI, and prevented PyInstaller from collecting Qt platform plugins.
- Auto-start the daemon when running `voice-island settings` if it is not already running, instead of silently exiting.
- Use KDE's `KGlobalAccel` D-Bus API for global shortcuts and recording keys on KDE (Wayland and X11), with `pynput` as fallback on other desktops.
- Prefer XWayland (`QT_QPA_PLATFORM=xcb`) on Wayland sessions with XWayland available so the Dynamic Island and settings dialog can be positioned; native Wayland ignores `move()`.
- Restart the systemd user service after `install.sh` updates the binary.

### Changed
- Release workflow now verifies the frozen binary runs and that Qt platform plugins (`libqxcb.so`) are bundled.

## [0.1.4] - 2026-12-23

### Fixed
- Explicitly include `pynput`'s Linux X11 backend modules via `--hidden-import`, since `--collect-submodules pynput` fails in the headless release runner (`Bad display name ""`). Verified module presence in the built bundle during release.

## [0.1.3] - 2026-12-23

### Fixed
- Bundle `pynput` platform backends (`--collect-submodules pynput`) in the PyInstaller release build, fixing `ImportError: No module named 'pynput.keyboard._xorg'` on launch.

## [0.1.2] - 2026-12-21

### Fixed
- Cleanly stop active recording and X11 key grabber when `model_dir` or `num_threads` changes in Settings (`Save & Apply`), preventing stuck Dynamic Island buttons.
- Ensure `Cancel` always stops key grabbing, resets transcribing state, and dismisses the Dynamic Island.
- Stop previous `pynput` hotkey listener in a background thread so applying settings never blocks the UI.

## [0.1.1] - 2026-12-20

### Fixed
- Active X11 `XGrabKey` handling for the copy-to-clipboard shortcut (e.g. `Ctrl+Shift+C`) while recording, preventing underlying apps from intercepting it.
- Redirected `xclip` stdout/stderr to `DEVNULL` so clipboard writes never hang on inherited pipes.

### Added
- Persian documentation in `README-fa.md` with language switcher links.
- Direct Hugging Face and GitHub Release links for all compatible local `sherpa-onnx` STT models.

### Changed
- Standardized package naming, config paths (`~/.config/voice-island`), systemd unit (`voice-island.service`), and release asset (`voice-island-linux-x86_64.tar.gz`).

## [0.1.0] - 2026-12-20

### Added
- Top-center Dynamic Island widget with real-time bouncing voice-level bars.
- Local offline speech-to-text powered by `sherpa-onnx` and NVIDIA Parakeet TDT 0.6B (`int8`).
- Smart cursor insertion (`Ctrl+Shift+V` in terminals, `Ctrl+V` in browsers/editors) and clipboard-only mode.
- Built-in global hotkeys (`Ctrl+Alt+Space`, `Ctrl+Alt+C`) plus X11 `Enter`/`Esc` capture during recording.
- Settings UI with interactive shortcut recorder + confirmation, model folder picker, and blurred screen position picker (`X`, `Y`).
- Portable `install.sh`, `pyproject.toml`, systemd user service, and GitHub Actions CI workflow.
