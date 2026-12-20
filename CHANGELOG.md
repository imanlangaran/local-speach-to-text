# Changelog

All notable changes to this project will be documented in this file.

## [0.1.0] - 2026-12-20

### Added
- Top-center Dynamic Island widget with real-time bouncing voice-level bars.
- Local offline speech-to-text powered by `sherpa-onnx` and NVIDIA Parakeet TDT 0.6B (`int8`).
- Smart cursor insertion (`Ctrl+Shift+V` in terminals, `Ctrl+V` in browsers/editors) and clipboard-only mode.
- Built-in global hotkeys (`Ctrl+Alt+Space`, `Ctrl+Alt+C`) plus X11 `Enter`/`Esc` capture during recording.
- Settings UI with interactive shortcut recorder + confirmation, model folder picker, and blurred screen position picker (`X`, `Y`).
- Portable `install.sh`, `pyproject.toml`, systemd user service, and GitHub Actions CI workflow.
