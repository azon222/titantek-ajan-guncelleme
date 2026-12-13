#!/usr/bin/env bash
# TITANTEK Ajan Merkezi - Ubuntu sunucu kurulumu (sudo ile calistirin)
set -e
KUL="${SUDO_USER:-titantek}"; EV=$(getent passwd "$KUL" | cut -d: -f6); HEDEF="$EV/titantek/ajan"
DEPO="https://raw.githubusercontent.com/azon222/titantek-ajan-guncelleme/main"
echo "== Kullanici: $KUL  Klasor: $HEDEF"
apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq python3 python3-venv python3-pip curl ca-certificates
mkdir -p "$HEDEF"; cd "$HEDEF"
for f in baslat.py ajan_merkezi.py arayuz.py; do curl -fsSL "$DEPO/$f?t=$(date +%s)" -o "$f"; done
python3 -m venv venv
venv/bin/pip install -q --upgrade pip playwright
venv/bin/python -m playwright install --with-deps chromium
if ! command -v ollama >/dev/null; then curl -fsSL https://ollama.com/install.sh | sh || echo "Ollama kurulamadi (sohbet sonra kurulabilir)"; fi
chown -R "$KUL:$KUL" "$HEDEF"
cat > /etc/systemd/system/titantek-ajan.service <<SVC
[Unit]
Description=TITANTEK Ajan Merkezi
After=network-online.target
Wants=network-online.target
[Service]
User=$KUL
WorkingDirectory=$HEDEF
Environment=PYTHONUNBUFFERED=1
ExecStart=$HEDEF/venv/bin/python $HEDEF/baslat.py --pencere-yok
Restart=always
RestartSec=5
[Install]
WantedBy=multi-user.target
SVC
systemctl daemon-reload
systemctl enable --now titantek-ajan
if command -v ufw >/dev/null && ufw status | grep -q active; then ufw allow 8765/tcp; fi
sleep 8
IP=$(hostname -I | awk '{print $1}')
SIFRE=$(python3 -c "import json;print(json.load(open('$HEDEF/ayarlar.json'))['uzak_sifre'])" 2>/dev/null || echo "ayarlar.json olusunca: grep uzak_sifre $HEDEF/ayarlar.json")
echo ""
echo "=============================================="
echo " KURULDU. Ekran: http://$IP:8765   Sifre: $SIFRE"
echo " Durum: systemctl status titantek-ajan   Log: journalctl -u titantek-ajan -f"
echo " WhatsApp/Facebook girisi: ekrandaki 📱 BAGLANTILAR"
echo "=============================================="
