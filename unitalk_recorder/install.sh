#!/usr/bin/env bash
set -euo pipefail

echo "=== Unitalk Call Recorder — Install ==="

# Check parecord
if ! command -v parecord &>/dev/null; then
    echo "Installing pulseaudio-utils..."
    sudo apt-get update && sudo apt-get install -y pulseaudio-utils
fi

# Install Python dependencies
echo "Installing Python dependencies..."
pip3 install --user -r requirements.txt

# Configure
read -rp "Enter trainee TELEGRAM_ID: " TID
read -rp "Enter server URL (e.g. https://bots-prod.duckdns.org): " SURL
read -rp "Enter SSE secret token: " SSECRET
read -rp "Enter ElevenLabs API key: " EKEY

# Update config.py
sed -i "s|TELEGRAM_ID = 0|TELEGRAM_ID = ${TID}|" config.py
sed -i "s|SERVER_URL = \".*\"|SERVER_URL = \"${SURL}\"|" config.py
sed -i "s|SSE_SECRET = \".*\"|SSE_SECRET = \"${SSECRET}\"|" config.py
sed -i "s|ELEVENLABS_API_KEY = \".*\"|ELEVENLABS_API_KEY = \"${EKEY}\"|" config.py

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
