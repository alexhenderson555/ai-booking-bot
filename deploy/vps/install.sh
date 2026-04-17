#!/usr/bin/env bash
# Run on Ubuntu 24.04 as root after the project is in INSTALL_DIR (default /opt/ai-booking-bot).
# Usage: sudo bash install.sh [api.example.com]
# If domain is omitted, only systemd + redis + deps + ufw are configured (no nginx/certbot).

set -euo pipefail

INSTALL_DIR="${INSTALL_DIR:-/opt/ai-booking-bot}"
API_DOMAIN="${1:-}"

export DEBIAN_FRONTEND=noninteractive

echo "==> APT: base packages"
apt-get update -qq
apt-get install -y -qq \
  python3 python3-venv python3-pip \
  redis-server \
  nginx \
  ufw \
  certbot python3-certbot-nginx

echo "==> Redis"
systemctl enable redis-server
systemctl restart redis-server

if [[ ! -d "$INSTALL_DIR" ]]; then
  echo "ERROR: $INSTALL_DIR not found. Copy the project here first (scp/rsync/git clone)."
  exit 1
fi

if [[ ! -f "$INSTALL_DIR/.env" ]]; then
  echo "ERROR: $INSTALL_DIR/.env missing. Copy from your machine: scp .env root@SERVER:$INSTALL_DIR/.env"
  exit 1
fi

echo "==> User aiobot"
if ! id -u aiobot &>/dev/null; then
  useradd --system --home-dir "$INSTALL_DIR" --no-create-home --shell /bin/bash aiobot
fi

chown -R aiobot:aiobot "$INSTALL_DIR"
chmod 600 "$INSTALL_DIR/.env"

echo "==> Python venv + deps"
sudo -u aiobot python3 -m venv --clear "$INSTALL_DIR/venv"
sudo -u aiobot "$INSTALL_DIR/venv/bin/pip" install --upgrade pip -q
sudo -u aiobot "$INSTALL_DIR/venv/bin/pip" install -r "$INSTALL_DIR/requirements.txt" -q

mkdir -p "$INSTALL_DIR/data"
chown -R aiobot:aiobot "$INSTALL_DIR/data"

echo "==> systemd"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
install -m 0644 "$SCRIPT_DIR/ai-booking-bot.service" /etc/systemd/system/ai-booking-bot.service
sed -i "s|^WorkingDirectory=.*|WorkingDirectory=$INSTALL_DIR|" /etc/systemd/system/ai-booking-bot.service
sed -i "s|^EnvironmentFile=.*|EnvironmentFile=$INSTALL_DIR/.env|" /etc/systemd/system/ai-booking-bot.service
sed -i "s|^ExecStart=.*|ExecStart=$INSTALL_DIR/venv/bin/python -m bot.main|" /etc/systemd/system/ai-booking-bot.service
systemctl daemon-reload
systemctl enable ai-booking-bot
systemctl restart ai-booking-bot

echo "==> UFW (SSH + HTTP + HTTPS)"
ufw allow OpenSSH
ufw allow 'Nginx Full'
ufw --force enable

if [[ -n "$API_DOMAIN" ]]; then
  echo "==> Nginx + TLS for $API_DOMAIN"
  install -m 0644 "$SCRIPT_DIR/nginx-api.conf" "/etc/nginx/sites-available/ai-booking-api"
  sed -i "s/__API_DOMAIN__/${API_DOMAIN}/g" "/etc/nginx/sites-available/ai-booking-api"
  ln -sf "/etc/nginx/sites-available/ai-booking-api" "/etc/nginx/sites-enabled/ai-booking-api"
  rm -f /etc/nginx/sites-enabled/default
  nginx -t
  systemctl reload nginx
  echo "==> Certbot (Let's Encrypt)"
  certbot --nginx -d "$API_DOMAIN" --non-interactive --agree-tos --register-unsafely-without-email --redirect
  echo "==> Nginx: один location / → aiohttp (дашборд + демо + health). Старый vhost: deploy/vps/upgrade-nginx-full-proxy.sh"
else
  echo "==> Skipping nginx/certbot (pass domain as first arg, e.g. sudo bash install.sh api.zapiis.ru)"
fi

echo "==> Done. Check: systemctl status ai-booking-bot"
echo "    Logs: journalctl -u ai-booking-bot -f"
