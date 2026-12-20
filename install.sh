#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd -P "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)"
cd "$APP_DIR"

echo "==> Checking system dependencies..."
for cmd in python3 xclip; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "Missing required command: $cmd"
    echo "Install on Ubuntu/Debian: sudo apt install -y python3 python3-venv xclip libportaudio2"
    exit 1
  fi
done

echo "==> Setting up Python virtual environment..."
if command -v uv >/dev/null 2>&1; then
  uv venv .venv
  uv pip install --python .venv/bin/python -e .
else
  python3 -m venv .venv
  .venv/bin/pip install --upgrade pip
  .venv/bin/pip install -e .
fi

if [ ! -f "$APP_DIR/config.json" ]; then
  echo "==> Creating config.json from config.example.json..."
  cp "$APP_DIR/config.example.json" "$APP_DIR/config.json"
fi

echo "==> Installing CLI launcher to ~/.local/bin/voice-island..."
chmod +x "$APP_DIR/voice-island"
mkdir -p "$HOME/.local/bin"
ln -sf "$APP_DIR/voice-island" "$HOME/.local/bin/voice-island"

echo "==> Installing systemd user service..."
mkdir -p "$HOME/.config/systemd/user"
cat > "$HOME/.config/systemd/user/openbot-voice-island.service" <<EOF
[Unit]
Description=OpenBot Voice Island (Local Parakeet STT)
After=graphical-session.target
PartOf=graphical-session.target

[Service]
Type=simple
ExecStart=$HOME/.local/bin/voice-island daemon
Restart=on-failure
RestartSec=3

[Install]
WantedBy=graphical-session.target
EOF

systemctl --user daemon-reload
systemctl --user enable --now openbot-voice-island.service

echo ""
echo "Installed OpenBot Voice Island!"
echo "  - Press Ctrl+Alt+Space to start/stop dictation"
echo "  - Press Ctrl+Alt+C to copy to clipboard only"
echo "  - Run 'voice-island settings' (or click the gear icon) to customize"
