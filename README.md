# Voice Island (`v0.1.6`)

[English](README.md) · [فارسی](README-fa.md)

A lightweight Linux Dynamic Island for **offline speech-to-text** powered by `sherpa-onnx` and local NeMo Parakeet ONNX models. Press a global shortcut anywhere (browser, terminal, chat, or editor), speak with real-time bouncing voice bars, and insert the text at your cursor or copy it to your clipboard.

![Voice Island Dynamic Island listening overlay](assets/preview.png)

```mermaid
flowchart LR
    A["Ctrl+Alt+Space (or voice-island toggle)"] --> B["Dynamic Island + bouncing voice bars"]
    B -->|"Enter or ✓"| C["Transcribe & paste at cursor (Ctrl+V / Ctrl+Shift+V)"]
    B -->|"Ctrl+Alt+C or 📋"| D["Transcribe & copy to clipboard"]
    B -->|"Esc or ✕"| E["Cancel"]
    B -->|"Sliders icon or voice-island settings"| F["Settings (shortcuts, model, screen picker)"]
```

## Features

- **100% Local & Private**: Uses `sherpa-onnx` with quantized `int8` ONNX models—no cloud calls required.
- **Dynamic Island Pill**: Translucent pill with live bouncing voice-level bars that never steals focus from your active window, with customizable width, height, and free screen positioning.
- **Smart Cursor Paste**: Automatically sends `Ctrl+Shift+V` in terminals (Konsole, Kitty, Alacritty, GNOME Terminal, etc.) and `Ctrl+V` in browsers, chats, and editors.
- **Clipboard-Only Mode**: Dedicated shortcut (`Ctrl+Alt+C`) or copy button to store your sentence in the clipboard without pasting.
- **Interactive Settings UI**:
  - **Record…** button that captures your key combination and asks for confirmation before saving.
  - **Pick on Screen…** button that blurs your desktop so you can drag the Dynamic Island anywhere and save its exact `X` and `Y` coordinates.
  - **Width & Height** sliders with a live preview.

## 1. Download a Local Speech-to-Text Model

Download any of these compatible `sherpa-onnx` (`nemo_transducer`) local models directly from Hugging Face or GitHub Releases:

| Model | Languages | Hugging Face | Direct Archive |
| :--- | :--- | :--- | :--- |
| **NVIDIA Parakeet TDT 0.6B v3 (int8)** | Multilingual (25 languages) | [csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8](https://huggingface.co/csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8) | [tar.bz2](https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8.tar.bz2) |
| **NVIDIA Parakeet Unified EN 0.6B (int8)** | English | [csukuangfj2/sherpa-onnx-nemo-parakeet-unified-en-0.6b-int8-non-streaming](https://huggingface.co/csukuangfj2/sherpa-onnx-nemo-parakeet-unified-en-0.6b-int8-non-streaming) | — |
| **NVIDIA Parakeet TDT 0.6B v2 (int8)** | English | [csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8](https://huggingface.co/csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8) | [tar.bz2](https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8.tar.bz2) |
| **Underdog Bark 3.0 Plus (Parakeet)** | English | [velddev/Underdog-Bark-3.0-Plus-sherpa-onnx](https://huggingface.co/velddev/Underdog-Bark-3.0-Plus-sherpa-onnx) | — |

Other `sherpa-onnx` local ASR models (different architecture, not `nemo_transducer`):
- **Cohere Transcribe 14-Lang (int8)**: [csukuangfj2/sherpa-onnx-cohere-transcribe-14-lang-int8-2026-04-01](https://huggingface.co/csukuangfj2/sherpa-onnx-cohere-transcribe-14-lang-int8-2026-04-01)

Example download & extract (Parakeet TDT 0.6B v3 int8):

```bash
mkdir -p ~/.local/share/voice-island/models
cd ~/.local/share/voice-island/models
curl -L -O https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8.tar.bz2
tar xf sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8.tar.bz2
```

Each model folder must contain `encoder.int8.onnx`, `decoder.int8.onnx`, `joiner.int8.onnx`, and `tokens.txt`.

## 2. Quick Install (Linux X11)

### System Requirements

Install `curl`, `xclip`, and PortAudio (Ubuntu/Debian example):

```bash
sudo apt update && sudo apt install -y curl xclip libportaudio2
```

### One-Line Install (No `git clone` needed)

```bash
curl -fsSL https://raw.githubusercontent.com/imanlangaran/local-speach-to-text/main/install.sh | bash
```

`install.sh` automatically:
1. Downloads the pre-built Linux binary from the latest [GitHub Release](https://github.com/imanlangaran/local-speach-to-text/releases/latest).
2. Installs it to `~/.local/share/voice-island` and links `voice-island` into `~/.local/bin/`.
3. Installs and starts the `voice-island.service` systemd user daemon so the model stays pre-loaded in memory.
4. Creates `~/.config/voice-island/config.json` automatically on first run.

If you stored your model in a custom folder, open Settings (`voice-island settings`) and click **Browse…** to select it.

## 3. Usage & Shortcuts

| Action | Default Shortcut | Island Button / CLI |
| :--- | :--- | :--- |
| **Start / Stop listening** | `Ctrl+Alt+Space` | `voice-island toggle` |
| **Stop & Insert at cursor** | `Enter` (while listening) | Checkmark / `voice-island insert` |
| **Stop & Copy to clipboard** | `Ctrl+Alt+C` | Copy / `voice-island copy` |
| **Cancel** | `Esc` (while listening) | Close / `voice-island cancel` |
| **Open Settings** | — | Sliders / `voice-island settings` |
| **Check daemon status** | — | `voice-island status` |

## 4. Configuration (`config.json`)

Settings are stored in `~/.config/voice-island/config.json` (copied from [config.example.json](config.example.json)):

- `model_dir`: Path to the folder containing `encoder.int8.onnx`, `decoder.int8.onnx`, `joiner.int8.onnx`, and `tokens.txt` (`~` is expanded automatically).
- `hotkeys.toggle_record` / `hotkeys.copy_only`: Global keybindings (e.g. `<ctrl>+<alt>+<space>`, `<ctrl>+<alt>+c`).
- `paste.mode`: `auto` (detects terminal windows for `Ctrl+Shift+V` vs `Ctrl+V`), `ctrl_v`, `ctrl_shift_v`, or `type`.
- `ui.pos_x` / `ui.pos_y`: Custom screen coordinates (`null` for centered at the top edge).
- `ui.width_px` / `ui.height_px`: Dynamic Island dimensions (`260–640` px width, `38–90` px height).

## 5. Versioning

Version is tracked in `version.py` (`__version__`) and `pyproject.toml`, and displayed via:

```bash
voice-island --version
```

See [CHANGELOG.md](CHANGELOG.md) for release history.
