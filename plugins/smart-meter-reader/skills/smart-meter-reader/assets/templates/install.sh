#!/bin/bash
# install.sh — Einmaliger Setup für den Stromzähler-Service
# Ausführen als normaler User (pi), nicht als root.

set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SERVICE_NAME="stromzaehler"

echo "=== Stromzähler Setup ==="

# 1. Python venv anlegen
echo "[1/5] Erstelle Python-Umgebung..."
python3 -m venv "$SCRIPT_DIR/venv"
"$SCRIPT_DIR/venv/bin/pip" install --upgrade pip --quiet
"$SCRIPT_DIR/venv/bin/pip" install fastapi uvicorn pyserial --quiet
echo "      OK"

# 2. Datenverzeichnis anlegen
echo "[2/5] Erstelle Datenverzeichnis..."
mkdir -p "$SCRIPT_DIR/data"
echo "      OK"

# 3. dialout-Gruppe (Zugriff auf /dev/ttyUSB0)
echo "[3/5] Prüfe dialout-Gruppe..."
if groups | grep -q dialout; then
    echo "      OK (bereits in dialout)"
else
    sudo usermod -a -G dialout "$USER"
    echo "      Gruppe hinzugefügt — REBOOT erforderlich nach dem Setup!"
fi

# 4. systemd Service einrichten
echo "[4/5] Installiere systemd Service..."
SERVICE_FILE="/etc/systemd/system/${SERVICE_NAME}.service"
sudo tee "$SERVICE_FILE" > /dev/null << EOF
[Unit]
Description=Stromzähler Ausleseservice (D0 Reader + Web-API)
After=network.target

[Service]
Type=simple
User=$USER
WorkingDirectory=$SCRIPT_DIR
ExecStart=$SCRIPT_DIR/venv/bin/python3 $SCRIPT_DIR/api.py
Restart=on-failure
RestartSec=10
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable "$SERVICE_NAME"
sudo systemctl start "$SERVICE_NAME"
echo "      OK"

# 5. Status prüfen
echo "[5/5] Prüfe Status..."
sleep 2
if systemctl is-active --quiet "$SERVICE_NAME"; then
    echo "      Service läuft ✓"
else
    echo "      FEHLER: Service nicht gestartet — prüfe: sudo journalctl -u $SERVICE_NAME -n 20"
    exit 1
fi

echo ""
echo "=== Setup abgeschlossen ==="
echo "Dashboard: http://$(hostname).local:8080"
echo "Logs:      sudo journalctl -u $SERVICE_NAME -f"
echo "Status:    sudo systemctl status $SERVICE_NAME"
