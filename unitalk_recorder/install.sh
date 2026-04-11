#!/usr/bin/env bash
set -euo pipefail

# Usage: bash install.sh <telegram_id>
# Example: bash install.sh 123456789

if [ $# -lt 1 ]; then
    echo "Usage: bash install.sh <telegram_id>"
    exit 1
fi

TELEGRAM_ID="$1"

echo "=== Unitalk Call Recorder — Install (telegram_id=${TELEGRAM_ID}) ==="

# Write .env
cat > .env <<EOF
SERVER_URL=https://bots-prod.duckdns.org
SSE_SECRET=Mm7S_dZ6haFkgPBJ36fF9P9TaBEoZe9duvH4NJdakjA
TELEGRAM_ID=${TELEGRAM_ID}
ELEVENLABS_API_KEY=sk_d6983781f6e46ef6597bbd20b058aa9e1094b2fd98c2ef65
RECORDINGS_DIR=~/recordings
EOF
echo "Wrote .env"

# Check parecord
if ! command -v parecord &>/dev/null; then
    echo "Installing pulseaudio-utils..."
    sudo apt-get update && sudo apt-get install -y pulseaudio-utils
fi

# Install Python dependencies
echo "Installing Python dependencies..."
pip3 install --user -r requirements.txt

# Create recordings dir
mkdir -p ~/recordings

# Install systemd service
USERNAME=$(whoami)
UNIT="call-recorder@${USERNAME}.service"

sudo cp call-recorder.service /etc/systemd/system/call-recorder@.service
sudo systemctl daemon-reload
sudo systemctl enable "${UNIT}"
sudo systemctl start "${UNIT}"

echo ""
echo "=== Done! ==="
echo "Check status: systemctl status ${UNIT}"
echo "View logs:    journalctl -u ${UNIT} -f"
