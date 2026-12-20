#!/usr/bin/env bash
set -euo pipefail

REPO="imanlangaran/local-speach-to-text"
ASSET="openbot-voice-island-linux-x86_64.tar.gz"
DOWNLOAD_URL="https://github.com/$REPO/releases/latest/download/$ASSET"
INSTALL_ROOT="$HOME/.local/share/openbot-voice-island"
BIN_LINK="$HOME/.local/bin/voice-island"
SERVICE_FILE="$HOME/.config/systemd/user/openbot-voice-island.service"

echo "==> Checking system dependencies..."
for cmd in curl tar xclip; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "Missing required command: $cmd"
    echo "Install on Ubuntu/Debian: sudo apt update && sudo apt install -y curl tar xclip libportaudio2"
    exit 1
  fi
done

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

echo "==> Downloading latest release from GitHub ($REPO)..."
curl -fL "$DOWNLOAD_URL" -o "$TMP_DIR/$ASSET"

echo "==> Installing to $INSTALL_ROOT..."
mkdir -p "$INSTALL_ROOT"
rm -rf "$INSTALL_ROOT/voice-island"
tar -xzf "$TMP_DIR/$ASSET" -C "$INSTALL_ROOT"
chmod +x "$INSTALL_ROOT/voice-island/voice-island"

mkdir -p "$HOME/.local/bin"
ln -sf "$INSTALL_ROOT/voice-island/voice-island" "$BIN_LINK"

echo "==> Installing systemd user service..."
mkdir -p "$HOME/.config/systemd/user"
cat > "$SERVICE_FILE" <<EOF
[Unit]
Description=OpenBot Voice Island (Local Parakeet STT)
After=graphical-session.target
PartOf=graphical-session.target

[Service]
Type=simple
ExecStart=$BIN_LINK daemon
Restart=on-failure
RestartSec=3

[Install]
WantedBy=graphical-session.target
EOF

systemctl --user daemon-reload
systemctl --user enable --now openbot-voice-island.service || true

echo ""
echo "Installed OpenBot Voice Island!"
echo "  - Press Ctrl+Alt+Space to start/stop dictation"
echo "  - Press Ctrl+Alt+C to copy to clipboard only"
echo "  - Run 'voice-island settings' (or click the sliders icon) to customize"
