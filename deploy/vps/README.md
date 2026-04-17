# Деплой на VPS (Ubuntu 24.04, HOSTKEY / любой VPS)

## Что делает этот набор скриптов

Автоматизирует развёртывание **ai-booking-bot** на VPS: **Python venv**, **Redis**, **systemd**, опционально **Nginx + Let’s Encrypt** для публичного HTTPS (API, дашборд, демо-чат).

## Преимущества

- Повторяемый сценарий для нового сервера; отдельно описаны `.env`, загрузка кода с Windows, проверка health.

## Установка (обзор)

Следуйте разделам **0–4** ниже: DNS/SSH, `.env`, заливка кода (`upload-from-windows.ps1` или git), `install.sh`, проверка `systemctl` и `curl /health`.

## Траблшутинг

| Проблема | Что проверить |
|----------|----------------|
| `Permission denied` по SSH | Ключ в `authorized_keys`, пользователь `root` или тот, под кого настроено. |
| Бот не стартует | `journalctl -u ai-booking-bot`, `.env`, права `aiobot`, venv и `pip install`. |
| Нет HTTPS | Certbot, A-запись DNS, `nginx` конфиг; см. `patch_nginx_full_proxy.py` при наследии location-only. |
| Демо-чат снаружи 401 | `DEMO_CHAT_SECRET`, проксирование заголовков, один upstream на `/`. |

---

## 0. Перед началом

1. **DNS для своего поддомена** (например `api.zapiis.ru`) → **A** на IP VPS. Подождите пропагации.  
   **Альтернатива без DNS:** имя вида **`https://82-23-248-224.sslip.io`** (sslip.io) сразу указывает на IP `82.23.248.224` — для Let’s Encrypt и демо-чата достаточно; в `.env` тогда `DEMO_CHAT_API_BASE` с этим URL.
2. **SSH**: с вашего ПК должен работать вход:
   `ssh -i ~/.ssh/id_ed25519_hostkey root@82.23.248.224`  
   Если `Permission denied` — в панели HOSTKEY откройте **веб-консоль** и в `~/.ssh/authorized_keys` для root вставьте строку из `id_ed25519_hostkey.pub` (одна строка).
3. **Секреты**: подготовьте `.env` для продакшена (см. ниже).

## 1. Продакшен `.env` (важные поля)

Скопируйте с локальной машины `.env` и поправьте:

| Переменная | Пример |
|------------|--------|
| `BOT_PROXY_URL` | **пусто** (сервер в NL, прокси не нужен) |
| `TELEGRAM_HTTP_TIMEOUT` | `60` или `90` |
| `REDIS_URL` | `redis://127.0.0.1:6379/0` |
| `ADMIN_DASHBOARD_HOST` | `127.0.0.1` (bind только локально; наружу — через Nginx) |
| `ADMIN_DASHBOARD_TOKEN` | длинная случайная строка — **обязательно**, если нужен дашборд по HTTPS |
| `DEMO_CHAT_API_BASE` | `https://api.zapiis.ru` (ваш API-домен) |
| `DEMO_CHAT_CORS_ORIGIN` | `https://zapiis.ru` (домен лендинга) |
| `DEMO_CHAT_SECRET` | длинная случайная строка (как на лендинге) |

После деплоя на ПК с актуальным `.env`:  
`python tools/sync_landing_demo.py` → залить новый `landing/demo-chat.local.js` на REG.RU.

## 2. Залить код на сервер

**Вариант A — архив с Windows (PowerShell из корня репозитория):**

```powershell
.\deploy\vps\upload-from-windows.ps1 -ServerIP 82.23.248.224 -KeyPath "$env:USERPROFILE\.ssh\id_ed25519_hostkey"
```

Скрипт копирует проект в `/opt/ai-booking-bot` и **не** заливает `.env` автоматически.

**Вручную `.env`:**

```powershell
scp -i $env:USERPROFILE\.ssh\id_ed25519_hostkey .env root@82.23.248.224:/opt/ai-booking-bot/.env
```

**Вариант B — git clone** на сервере в `/opt/ai-booking-bot`, затем только `.env` через `scp`.

## 3. Установка на сервере

```bash
chmod +x /opt/ai-booking-bot/deploy/vps/install.sh
sudo bash /opt/ai-booking-bot/deploy/vps/install.sh api.zapiis.ru
```

Без аргумента домена скрипт поставит бота + Redis + UFW, **без** Nginx/Certbot:

```bash
sudo bash /opt/ai-booking-bot/deploy/vps/install.sh
```

Certbot запросит сертификат только если **A-запись** уже смотрит на VPS.

## 4. Проверка

```bash
systemctl status ai-booking-bot
journalctl -u ai-booking-bot -f
curl -sS http://127.0.0.1:8787/health
curl -sS https://api.ВАШ-ДОМЕН/health
```

### Дашборд по HTTPS (как публичный URL)

Nginx проксирует **весь** aiohttp на `127.0.0.1:8787` (дашборд `/`, редактор `/config`, демо-чат, health, self-booking — см. `bot/services/dashboard_service.py`). В `.env` на сервере должен быть **`ADMIN_DASHBOARD_TOKEN`** (и при необходимости остальные переменные из таблицы выше).

Открыть в браузере:

- `https://ВАШ-API-ДОМЕН/?token=ВАШ_ADMIN_DASHBOARD_TOKEN`
- Редактор YAML: `https://ВАШ-API-ДОМЕН/config?token=...`

**Новая установка** через `install.sh api.example.com`: в репозитории уже **`nginx-api.conf`** с одним **`location /`**. Certbot добавляет HTTPS — полный proxy сохраняется.

**Старый сервер** (в конфиге только `location /health` и `location /api/v1/demo-chat`):

```bash
sudo bash /opt/ai-booking-bot/deploy/vps/upgrade-nginx-full-proxy.sh ВАШ-API-ДОМЕН
```

Скрипт делает бэкап `ai-booking-api`, затем:

- если в файле есть **`listen 443`** — запускает **`patch_nginx_full_proxy.py`** (замена двух legacy-`location` на один `location /` без поломки Let’s Encrypt);
- если только **порт 80** — подставляет свежий **`nginx-api.conf`**.

Ручная правка или образец готового vhost с TLS: **`deploy/vps/nginx-api.letsencrypt.example.conf`** (замените `server_name` и пути к сертификатам).

## 5. Обновление кода

```bash
cd /opt/ai-booking-bot && sudo -u aiobot git pull   # если через git
sudo -u aiobot /opt/ai-booking-bot/venv/bin/pip install -r requirements.txt
sudo systemctl restart ai-booking-bot
```

## Безопасность

- Процесс бота по-прежнему слушает **только `127.0.0.1:8787`**; наружу идёт **Nginx** по HTTPS.
- Дашборд и `/config` доступны с интернета **только с верным `?token=`**. Используйте **длинный случайный токен**, не публикуйте ссылки с токеном в открытых чатах. При желании ограничьте доступ в Nginx (`allow` / VPN / Basic Auth поверх).
- `chmod 600` для `.env` выполняется установщиком.
