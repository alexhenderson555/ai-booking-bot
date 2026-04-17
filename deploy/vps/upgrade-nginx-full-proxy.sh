#!/usr/bin/env bash
# Включить полный proxy на Nginx (дашборд /, /config, self-book, …), а не только /health + demo-chat.
#
# • Если уже есть listen 443 (Certbot) — правит файл на месте: deploy/vps/patch_nginx_full_proxy.py
# • Иначе — копирует nginx-api.conf (только :80; затем certbot --nginx сам добавит TLS при необходимости)
#
# Использование:
#   sudo bash /opt/ai-booking-bot/deploy/vps/upgrade-nginx-full-proxy.sh api.example.com
#
set -euo pipefail
DOMAIN="${1:?usage: sudo bash upgrade-nginx-full-proxy.sh api.example.com}"
INSTALL_DIR="${INSTALL_DIR:-/opt/ai-booking-bot}"
TARGET="/etc/nginx/sites-available/ai-booking-api"
PATCH="$INSTALL_DIR/deploy/vps/patch_nginx_full_proxy.py"
CONF_SRC="$INSTALL_DIR/deploy/vps/nginx-api.conf"

if [[ ! -f "$PATCH" ]]; then
  echo "ERROR: $PATCH not found — git pull / scp свежий deploy/vps/"
  exit 1
fi

if [[ -f "$TARGET" ]]; then
  cp -a "$TARGET" "${TARGET}.bak.$(date +%Y%m%d%H%M%S)"
  if grep -q "listen 443 ssl\|listen \[::\]:443" "$TARGET" 2>/dev/null; then
    echo "==> TLS уже настроен — патч legacy location в $TARGET"
    python3 "$PATCH" "$TARGET"
  else
    echo "==> Только HTTP (:80) — подстановка шаблона $CONF_SRC"
    install -m 0644 "$CONF_SRC" "$TARGET"
    sed -i "s/__API_DOMAIN__/${DOMAIN}/g" "$TARGET"
  fi
else
  echo "==> Создание $TARGET из шаблона"
  install -m 0644 "$CONF_SRC" "$TARGET"
  sed -i "s/__API_DOMAIN__/${DOMAIN}/g" "$TARGET"
fi

ln -sf "$TARGET" /etc/nginx/sites-enabled/ai-booking-api
nginx -t
systemctl reload nginx
echo ""
echo "OK: полный proxy → http://127.0.0.1:8787"
echo "    Проверка: curl -sS https://${DOMAIN}/health"
echo "    Дашборд (нужен ADMIN_DASHBOARD_TOKEN в .env): https://${DOMAIN}/?token=..."
echo "    Образец vhost с Let’s Encrypt: $INSTALL_DIR/deploy/vps/nginx-api.letsencrypt.example.conf"
