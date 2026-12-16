#!/usr/bin/env bash
# Installs the habitat as a systemd service that starts on boot.
# Run from inside the project folder:   sudo bash install.sh
# Safe to run again after changing files: it keeps your config.json and
# state.json (monster ages and event log) in /opt/habitat.
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
  echo "Please run with sudo:  sudo bash install.sh"
  exit 1
fi

SRC="$(cd "$(dirname "$0")" && pwd)"
DEST=/opt/habitat
RUN_USER="${SUDO_USER:-root}"

if ! command -v python3 >/dev/null; then
  echo "python3 is missing. Install it with:  sudo apt install python3"
  exit 1
fi

echo "==> Copying files to $DEST"
install -d "$DEST"
install -m 0644 "$SRC/server.py" "$SRC/index.html" "$DEST/"
if [ -f "$DEST/config.json" ]; then
  echo "    Keeping your existing $DEST/config.json"
else
  install -m 0644 "$SRC/config.json" "$DEST/"
fi
chown -R "$RUN_USER":"$RUN_USER" "$DEST"

if getent group docker >/dev/null; then
  GROUP_LINE="SupplementaryGroups=docker"
else
  GROUP_LINE=""
  echo "    Note: no 'docker' group found, so the Docker monsters may show as unknown."
fi

echo "==> Writing /etc/systemd/system/habitat.service (runs as $RUN_USER)"
cat > /etc/systemd/system/habitat.service <<EOF
[Unit]
Description=server1 habitat (virtual pets for your services)
After=network-online.target docker.service
Wants=network-online.target

[Service]
User=$RUN_USER
$GROUP_LINE
WorkingDirectory=$DEST
ExecStart=/usr/bin/env python3 $DEST/server.py
Restart=on-failure
RestartSec=5
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=full
ProtectHome=true

[Install]
WantedBy=multi-user.target
EOF

echo "==> Starting the service"
systemctl daemon-reload
systemctl enable habitat.service >/dev/null
systemctl restart habitat.service
sleep 2

if systemctl is-active --quiet habitat.service; then
  echo
  echo "The habitat is running on http://127.0.0.1:8099"
  echo "Next: share it on your tailnet with Tailscale serve (see README, step 6)."
else
  echo
  echo "The service didn't start. Here are its last log lines:"
  journalctl -u habitat.service -n 20 --no-pager
  exit 1
fi
