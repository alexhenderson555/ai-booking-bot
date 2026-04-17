#!/usr/bin/env bash
# Когда A-запись api.zapiis.ru -> IP VPS видна в публичном DNS:
#   sudo bash add-api-domain.sh api.zapiis.ru
set -euo pipefail
DOMAIN="${1:?usage: sudo bash add-api-domain.sh api.zapiis.ru}"
INSTALL_DIR="${INSTALL_DIR:-/opt/ai-booking-bot}"
ENV="$INSTALL_DIR/.env"

certbot --nginx -d "$DOMAIN" --non-interactive --agree-tos --register-unsafely-without-email --redirect

sed -i "s|^DEMO_CHAT_API_BASE=.*|DEMO_CHAT_API_BASE=https://$DOMAIN|" "$ENV"
chown aiobot:aiobot "$ENV"
chmod 600 "$ENV"
systemctl restart ai-booking-bot
echo "OK: https://$DOMAIN/health"
echo "    Дашборд (если задан ADMIN_DASHBOARD_TOKEN): https://$DOMAIN/?token=..."
echo "    На ПК: python tools/sync_landing_demo.py → залей landing/demo-chat.local.js на REG.RU"
