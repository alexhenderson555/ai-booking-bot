# запИИсь — полная памятка после сброса контекста

Документ для **тебя и для ИИ-ассистента** в Cursor: что это за проект, где что лежит, как деплоить и что не перепутать. Держи файл в репозитории и при новом чате пиши: *«см. `docs/CONTEXT_RESET_GUIDE.md`»*.

---

## 1. Что это за продукт (в одном абзаце)

**запИИсь** — Python-бот онлайн-записи для бизнеса услуг: сценарий **услуга → мастер → дата/слот → телефон → подтверждение** в **Telegram** (основной UX), опционально **VK** и **Messenger MAX**. Есть **ИИ** по OpenAI-совместимому API (часто **OpenRouter** (в т.ч. `openrouter/free`), **Groq**, **Gemini**, также OpenAI, Ollama… или **без ключа** — заглушки/keyword). По умолчанию **мы хостим** бота на своём сервере — клиент получает готового бота без технических забот; при желании клиент может хостить сам (VPS/Docker). Данные бизнеса — **YAML** (`config/salon.yaml`), БД — **SQLite** (путь из `DATABASE_URL`). Есть **напоминания**, **перенос/отмена**, **дашборд** и **редактор конфига** в браузере (aiohttp), опционально **Google Calendar**.

---

## 2. Бренд и публичные точки (как сейчас заведено)

| Что | Где |
|-----|-----|
| Маркетинговый сайт | **https://zapiis.ru/** — статика из репозитория `landing/`, выкладка на **REG.RU** по FTP (см. ниже). |
| API бота / демо-чат / дашборд | Обычно отдельный поддомен, например **`https://api.zapiis.ru`** — VPS, Nginx → `127.0.0.1:8787`. Точный URL в `.env`: **`DEMO_CHAT_API_BASE`**, **`DEMO_CHAT_CORS_ORIGIN`** (домен лендинга). |
| Контакты в вёрстке | В `landing/index.html`: Telegram **`https://t.me/alexhenderson`**, почта **`hello@zapiis.ru`** (при смене — правь везде + KB лендинга). |

Инфраструктура в документации: **`deploy/vps/README.md`**, **`deploy/REG_RU_UPLOAD.txt`**.

---

## 3. Три разных «демо» — не смешивать

| Роль | Где | Смысл | Источник правды |
|------|-----|--------|-----------------|
| **B2B, демо на сайте** | Блок «Демо ИИ» на лендинге | Ответы **покупателю продукта**. **Записей в БД нет.** | `docs/knowledge_bases/LANDING_B2B_DEMO.md` → **`LANDING_DEMO_KNOWLEDGE_FILE`**, код: `bot/services/landing_demo_chat.py` |
| **Демо «как клиент салона»** | Telegram-бот с тестовым конфигом | Имитация конечного клиента, **отдельная БД** | `config/salon.demo.yaml`, `tools/setup_demo.py`, см. `docs/DEMO_SETUP.md` |
| **Прод у клиента** | TG / VK / MAX | Реальный бизнес | `config/salon.yaml` (или свой путь в `.env`) |

В демо-чате лендинга **не** отправляй людей «попробовать запись» в отдельный демо-бот — в KB это явно запрещено.

---

## 4. Карта репозитория (куда смотреть)

```
ai-booking-bot/
├── bot/
│   ├── main.py                 # Точка входа: polling, планировщик, aiohttp-дашборд
│   ├── settings.py             # Pydantic-настройки из .env
│   ├── handlers/               # Команды, FSM записи, админ, FAQ
│   └── services/               # Бронирование, ИИ, GCal, напоминания, бэкапы, landing_demo_chat, dashboard_service
├── config/                     # salon.yaml, salon.demo.yaml, credentials.json (GCal), промпты
├── docs/                       # Playbook, handbook, эта памятка, KB
├── docs/knowledge_bases/       # LANDING_B2B_DEMO.md и README
├── landing/                    # Статический лендинг (HTML/CSS/JS)
├── deploy/vps/                 # install.sh, nginx, upload-from-windows.ps1, systemd unit
├── tools/                      # sync_landing_demo.py, upload_landing_ftp.py, check_landing_links.py, …
├── tests/                      # pytest
├── requirements.txt
└── .env                        # Секреты, не в git
```

**Важные сервисы:**

- **`bot/services/dashboard_service.py`** — маршруты `/health`, `/`, `/config`, **`/api/v1/demo-chat`**, при необходимости self-booking.
- **`bot/services/landing_demo_chat.py`** — читает markdown-KB, собирает промпт, зовёт LLM.

---

## 5. Переменные окружения — группы смысла

Полный список и комментарии: **`.env.example`**. Критичные группы:

| Группа | Примеры | Зачем |
|--------|---------|--------|
| Telegram | `TELEGRAM_BOT_TOKEN`, `ADMIN_CHAT_ID` | Бот и админ |
| Опционально прокси / таймауты | `BOT_PROXY_URL`, `TELEGRAM_HTTP_TIMEOUT` | РФ / нестабильная сеть |
| VK / MAX | `VK_GROUP_TOKEN`, `MAX_BOT_TOKEN` | Доп. каналы |
| ИИ | `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL` | Демо-чат и свободный диалог в мессенджерах |
| Данные | `DATABASE_URL`, `CONFIG_PATH`, `REDIS_URL`, `TIMEZONE` | БД, конфиг, FSM при нескольких воркерах |
| Дашборд | `ADMIN_DASHBOARD_HOST`, `ADMIN_DASHBOARD_PORT`, **`ADMIN_DASHBOARD_TOKEN`** | Веб-интерфейс только с токеном |
| Демо на лендинге | **`DEMO_CHAT_SECRET`**, **`DEMO_CHAT_API_BASE`**, **`DEMO_CHAT_CORS_ORIGIN`** | POST `/api/v1/demo-chat`, CORS |
| KB лендинга | **`LANDING_DEMO_KNOWLEDGE_FILE`** (по умолчанию путь к `LANDING_B2B_DEMO.md`) | Тексты для B2B-чата |
| Контакт TG в демо | **`LANDING_DEMO_TELEGRAM_URL`** (по умолчанию `https://t.me/alexhenderson`) | Постобработка ответа API: «**Telegram** на странице» → `[Telegram](url)`; же URL в `sync_landing_demo.py` → `dataset.demoTelegramHref` |

После смены KB или кода на сервере — **`systemctl restart ai-booking-bot`** (или локальный перезапуск процесса).

---

## 6. Лендинг (`landing/`)

### Файлы

- **`index.html`** — разметка, `data-demo-chat-api` / `data-demo-chat-token` задаются скриптом **`demo-chat.local.js`** (генерируется, не хранить секрет в git).
- **`app.js`** — навигация, анимации, **форматирование ответа демо-бота**: мини-Markdown `**жирный**`, переносы, **`[подпись](url)`** (короткий текст + кликабельный `https://` или `mailto:`), авто-linkify голых URL / почты / `t.me` / `@username`.
- **`styles.css`** — в т.ч. **`.demo-msg__link`** — ссылки в баббле бота (синие).
- **`demo-chat.local.js`** — **не в git** (`.gitignore`), создаётся **`python tools/sync_landing_demo.py`** из `.env`: `DEMO_CHAT_SECRET`, `DEMO_CHAT_API_BASE`.

### Кэш браузера

В `index.html` у `styles.css`, `app.js`, `demo-chat.local.js` стоят query **`?v=…`** — при правках фронта **подними версию**, иначе CDN/браузер покажут старое.

### Локальная проверка ссылок

```bash
python tools/check_landing_links.py
```

### Прод: REG.RU FTP

Скрипт: **`python tools/upload_landing_ftp.py`**  
Переменные в **`.env`** (не коммитить): `REG_RU_FTP_HOST`, `REG_RU_FTP_USER`, `REG_RU_FTP_PASSWORD`, **`REG_RU_FTP_REMOTE_DIR`** — каталог, где лежит `index.html` для домена (часто вида `www/zapiis.ru`). См. **`tools/upload_landing_ftp.py`** (docstring) и **`deploy/REG_RU_UPLOAD.txt`**.

Порядок после правок лендинга:

1. `python tools/sync_landing_demo.py` (если меняли секрет/API base).
2. При необходимости поднять `?v=` в `index.html`.
3. `python tools/check_landing_links.py`
4. `python tools/upload_landing_ftp.py`

### Контакты в ответах ИИ на сайте

Модель должна выдавать контакты в виде **`[Telegram](https://t.me/alexhenderson)`** и **`[e-mail](mailto:hello@zapiis.ru)`** — короткая подпись на экране, клик ведёт куда нужно. Правила — в **`docs/knowledge_bases/LANDING_B2B_DEMO.md`**.

---

## 7. VPS (типовой сценарий)

Документация: **`deploy/vps/README.md`**.

- Код на сервере часто лежит в **`/opt/ai-booking-bot`**.
- Пользователь **`aiobot`**, systemd-юнит **`ai-booking-bot`**.
- Скрипт заливки с Windows: **`deploy/vps/upload-from-windows.ps1`** (scp папок `bot`, `config`, `docs`, `landing`, …).
- После заливки: `chown -R aiobot:aiobot /opt/ai-booking-bot`, `pip install -r requirements.txt`, **`systemctl restart ai-booking-bot`**.
- Проверка: **`curl -sS http://127.0.0.1:8787/health`** → `{"ok": true}` (порт из `.env`, по умолчанию 8787).
- **`.env` на сервер скриптом не копируется** — обновляй вручную при необходимости (`scp`).

Nginx проксирует HTTPS на localhost; старые инструкции по «только /health и /demo-chat» см. **`upgrade-nginx-full-proxy.sh`**.

---

## 8. Как меняются ответы демо-чата на лендинге

1. Правишь **`docs/knowledge_bases/LANDING_B2B_DEMO.md`** (или файл из **`LANDING_DEMO_KNOWLEDGE_FILE`**).
2. Деплой этого файла на машину, где крутится бот (git pull / scp из **`upload-from-windows.ps1`**).
3. **`systemctl restart ai-booking-bot`** на VPS.

Лендинг на REG.RU **не** содержит тексты ответов ИИ — только вызывает API.

---

## 9. Тесты и ручные проверки

```bash
pip install -r requirements-dev.txt
pytest
```

Чеклист вручную: **`docs/MANUAL_TEST_CHECKLIST.md`**.

---

## 10. Документы «для продаж и смысла»

| Файл | Назначение |
|------|------------|
| `docs/PRODUCT_MASTER_PLAYBOOK.md` | Продукт, ICP, питч, честные ограничения |
| `docs/PROJECT_HANDBOOK.md` | Короткий handbook (дублирует часть этой памятки) |
| `docs/CLIENT_OUTREACH.md` | Лиды, каналы |
| `docs/SALES_LAUNCH_CHECKLIST.md` | Запуск лендинга |
| `docs/GOOGLE_CALENDAR_SETUP.md` | Календарь |
| `docs/DEPLOY_CLOUDFLARE_PAGES.md` | Альтернатива хостингу статики |

---

## 11. Что нельзя закоммитить по ошибке

- **`.env`**
- **`landing/demo-chat.local.js`** (содержит секрет демо-чата)
- Ключи, токены, пароли FTP

---

## 12. Чеклист «обновить всё» (типичный полный цикл)

1. Локально: правки кода / `docs/knowledge_bases/LANDING_B2B_DEMO.md` / `landing/*`.
2. `python tools/sync_landing_demo.py` → свежий `demo-chat.local.js`.
3. `pytest` — зелёный.
4. `python tools/check_landing_links.py`.
5. `python tools/upload_landing_ftp.py` — сайт **zapiis.ru**.
6. На VPS: **`deploy/vps/upload-from-windows.ps1`** (или `git pull`), `pip install -r requirements.txt`, **`systemctl restart ai-booking-bot`**, проверка **`/health`**.

---

## 13. Если что-то сломалось — куда смотреть

| Симптом | Куда смотреть |
|---------|----------------|
| Демо-чат на сайте «выключен» / ошибка токена | Есть ли **`demo-chat.local.js`** после sync; совпадает ли **`DEMO_CHAT_SECRET`** с тем, что ушло в скрипт; **`DEMO_CHAT_API_BASE`** указывает на публичный HTTPS API. |
| CORS | **`DEMO_CHAT_CORS_ORIGIN`** = origin лендинга (`https://zapiis.ru`) или временно `*`. |
| ИИ молчит в демо | **`OPENAI_API_KEY`**, лимиты провайдера, логи **`journalctl -u ai-booking-bot`**. |
| Ссылки в баббле не кликабельны | Фронт: **`app.js`** `formatDemoBotReply`; бэкенд должен отдавать `[текст](url)` или голые URL/почту — см. KB. |
| FSM сбрасывается | Включи **`REDIS_URL`** при нескольких процессах или рестартах. |

---

## 14. Версия документа

Пишется под репозиторий **ai-booking-bot** (Python 3.11+, aiogram 3). При крупных изменениях архитектуры — обнови этот файл вместе с **`docs/PROJECT_HANDBOOK.md`**.
