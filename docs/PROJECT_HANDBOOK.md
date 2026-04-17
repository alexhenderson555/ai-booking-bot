# запИИсь — справочник проекта (единая точка входа)

Документ для **разработчика, владельца продукта и внедренца**: карта репозитория, роли демо, документация, где править знания для ИИ.

---

## 1. Зачем этот handbook

- **Один источник правды** — репозиторий Git: код + `docs/`. Его можно версионировать, ревьюить, отдавать клиенту как часть поставки.
- **Confluence / Notion** имеют смысл, если команда **уже** живёт там: дублировать всё не обязательно; достаточно **ссылки на репозиторий** или экспорта PDF из `docs/`. Для соло-продукта и типичного внедрения **достаточно Markdown в Git**.

---

## 2. Три «роли» демо (не путать)

| Роль | Где | Что отвечает | Конфиг / источник знаний |
|------|-----|----------------|-------------------------|
| **Продажи (B2B)** | Лендинг, блок «Демо ИИ» | Продукт для **покупателя**: функции, внедрение, ограничения. **Записей не создаёт.** | `docs/knowledge_bases/LANDING_B2B_DEMO.md` + правила в коде |
| **Демо бизнеса** | Telegram (тестовый бот) | Как **владелец салона/компании**: услуги, слоты, FAQ из YAML. | `config/salon.demo.yaml`, `CONFIG_PATH` в `.env` |
| **Прод у клиента** | Telegram / VK / MAX | Реальный бизнес клиента. | `config/salon.yaml` (или свой путь) |

Подробнее о продажах и честном списке функций: **`docs/PRODUCT_MASTER_PLAYBOOK.md`**.

---

## 3. Карта документации

| Документ | Содержание |
|----------|------------|
| `README.md` | Быстрый старт, структура каталогов, фичи |
| `docs/PRODUCT_MASTER_PLAYBOOK.md` | Продукт, ICP, питч, демо для клиента, развёртывание |
| `docs/PROJECT_HANDBOOK.md` | **Этот файл** — навигация и глоссарий |
| `docs/CONTEXT_RESET_GUIDE.md` | **Полная памятка** после сброса контекста: продукт, деплой, лендинг, VPS, переменные, чеклисты |
| `docs/DEMO_SETUP.md` | Демо «Локон», отдельная БД |
| `docs/CLIENT_OUTREACH.md` | Лиды, каналы, прайс-идеи |
| `docs/SALES_LAUNCH_CHECKLIST.md` | Чеклист перед запуском лендинга |
| `docs/PRODUCTION_GO_LIVE.md` | **Единый чеклист выхода в прод**: что уже в коде, что делает владелец, порядок шагов |
| `docs/GOOGLE_CALENDAR_SETUP.md` | Календарь |
| `docs/DEPLOY_CLOUDFLARE_PAGES.md` | Статический хостинг (альтернатива REG.RU) |
| `docs/knowledge_bases/README.md` | Какие KB для чего |
| `docs/knowledge_bases/LANDING_B2B_DEMO.md` | База знаний **только для демо-чата на сайте** |
| `deploy/vps/README.md` | VPS, systemd, Nginx (полный proxy, дашборд по HTTPS), sslip / свой домен |
| `deploy/REG_RU_UPLOAD.txt` | Выкладка лендинга на REG.RU |
| `landing/README.md` | Демо-чат на фронте, `sync_landing_demo.py` |

---

## 4. Архитектура (кратко)

```
bot/main.py          # Точка входа: polling, планировщик, дашборд aiohttp
bot/handlers/        # Команды, FSM записи, FAQ, админ
bot/services/        # Бронирование, расписание, ИИ, GCal, напоминания, бэкапы, landing_demo_chat
bot/models/          # SQLite (SQLAlchemy/async)
config/              # salon.yaml, salon.demo.yaml, промпты
landing/             # Статический маркетинг (HTML/CSS/JS)
deploy/vps/          # install.sh, nginx, скрипты домена
```

- **Дашборд и демо API** — `bot/services/dashboard_service.py` (маршруты `/`, `/config`, `/api/v1/demo-chat`, `/health`). Публичный URL: `https://API-ДОМЕН/?token=ADMIN_DASHBOARD_TOKEN` при проксировании через Nginx (`deploy/vps/nginx-api.conf`, `upgrade-nginx-full-proxy.sh`).
- **ИИ для лендинга** — `bot/services/landing_demo_chat.py` читает файл базы знаний и шлёт в LLM.

---

## 5. Переменные окружения (смысл)

Полный список — в **`.env.example`**. Критичные группы:

- **Telegram:** `TELEGRAM_BOT_TOKEN`, `ADMIN_CHAT_ID`, опционально `BOT_PROXY_URL`, таймауты.
- **ИИ:** `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL`.
- **Данные:** `DATABASE_URL`, `CONFIG_PATH`, `REDIS_URL`, `TIMEZONE`.
- **Дашборд / демо сайта:** `ADMIN_DASHBOARD_*`, `DEMO_CHAT_*`, **`LANDING_DEMO_KNOWLEDGE_FILE`** (путь к KB лендинга).
- **VK / MAX:** `VK_GROUP_TOKEN`, `MAX_BOT_TOKEN`.

---

## 6. Как менять ответы демо на лендинге

1. Отредактируй **`docs/knowledge_bases/LANDING_B2B_DEMO.md`** (структура Markdown, заголовки удобны людям и модели).
2. Перезапусти процесс бота на сервере (или локально), чтобы подтянуть файл.
3. Лендинг **не** хранит тексты ИИ — только вызывает API; правки **только на бэкенде**.

Опционально: свой путь к файлу через **`LANDING_DEMO_KNOWLEDGE_FILE=my_kb.md`** в `.env`.

---

## 7. Тесты и CI

- `pytest`, порог покрытия в CI — см. `README.md` и `docs/PRODUCT_MASTER_PLAYBOOK.md`.
- Ручные проверки (Telegram, календарь, лендинг): **`docs/MANUAL_TEST_CHECKLIST.md`**.

---

## 8. Лицензия и юридическое

- Лицензия проекта — см. корень репозитория (`LICENSE` при наличии).
- Тексты `landing/privacy.html`, `terms.html` — заготовки; подставить реквизиты перед публичным использованием.

---

## 9. Глоссарий

| Термин | Значение |
|--------|----------|
| **FSM** | Конечный автомат шагов записи в мессенджере |
| **Конфиг / salon.yaml** | Описание бизнеса: услуги, мастера, FAQ |
| **Демо-чат лендинга** | HTTP API, без записи в БД; B2B-консультация о продукте |
| **Демо Telegram** | Бот с `salon.demo.yaml`, имитация конечного клиента |
| **Дашборд** | Веб-интерфейс операционки на aiohttp, часто только localhost + токен |
