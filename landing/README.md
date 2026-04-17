# Лендинг «запИИсь»

## Что делает продукт

Статическая **продающая страница** продукта онлайн-записи (Telegram / VK / MAX): боль → решение, возможности, сравнение с конкурентами, тарифы, доверие, **демо-чат B2B** (без записи в БД), FAQ, политика и условия. Коммерческий контекст и скрипты — в **`../docs/PRODUCT_MASTER_PLAYBOOK.md`**.

## Преимущества

- Чистая статика: быстрый хостинг (REG.RU, Cloudflare Pages, nginx).
- Демо-ИИ подключается к API бота по секрету; секрет не коммитится (`demo-chat.local.js` из `sync_landing_demo.py`).

## Установка

- **Только лендинг локально:** `cd landing` → `python -m http.server 8080`.
- **С демо-чатом:** в корне репозитория бота задать `.env` (`OPENAI_API_KEY`, `DEMO_CHAT_SECRET`, при необходимости `DEMO_CHAT_API_BASE`, `DEMO_CHAT_CORS_ORIGIN`), выполнить `python tools/sync_landing_demo.py`, поднять бота (`python -m bot.main`) и лендинг; либо одним скриптом `python tools/start_landing_demo.py`.
- **Прод:** после смены API/секрета снова сгенерировать `demo-chat.local.js` и выложить `landing/` на хостинг; в `index.html` бампнуть `?v=` у `demo-chat.local.js` при кэше.

## Траблшутинг

| Проблема | Что проверить |
|----------|----------------|
| «Неверный токен» в демо-чате | Совпадение `DEMO_CHAT_SECRET` на сервере и в сгенерированном `demo-chat.local.js`; кэш браузера (`?v=`). |
| CORS | `DEMO_CHAT_CORS_ORIGIN` на API (домен лендинга или `*` для отладки). |
| Демо выключено | Нет `demo-chat.local.js` или не запускали `sync_landing_demo.py`. |
| Битые ссылки | `python tools/check_landing_links.py` из корня репозитория. |
| Метрика / SEO | `analytics.js`, `YOUR_DOMAIN` в `robots.txt` и `sitemap.xml`. |

---
Коммерческий контекст, скрипты и честное описание продукта для клиентов — в **`../docs/PRODUCT_MASTER_PLAYBOOK.md`**.

Продающая одностраничка: **боль → решение**, блок **«Что получаете»** (слоты, напоминания, календарь, white-label, **филиалы**, **депозит YooKassa**, **панель и аналитика**), **таблица сравнения**, **тарифы (ориентиры)**, блок доверия и «первая неделя», **демо-чат B2B**, **анимированные цифры**, **FAQ** (в т.ч. про филиалы и оплату), адаптивное меню. Юридические заготовки: `privacy.html`, `terms.html`. Статика: `index.html`, `styles.css`, `app.js` (кэш-бастер `?v=` в `index.html` при правках).

Дополнительно:

- **`favicon.svg`** — иконка вкладки; в `index.html` подключены `og:*`, `twitter:*`, JSON-LD (`SoftwareApplication`).
- **`404.html`** — страница «не найдено» (настройте `error_page` в nginx, см. ниже).
- **`analytics.js`** — **Яндекс.Метрика**: в файле **`YM_COUNTER_ID`**, загрузка `tag.js?id=…`, опции как в коде из Метрики (webvisor, clickmap, `ecommerce: "dataLayer"` и т.д.). **`0`** = отключено. Тот же номер в **noscript**-картинке на **`index.html`**, **`privacy.html`**, **`terms.html`**, **`404.html`** — при смене счётчика правьте **все** места. Имеет смысл дописать в **`privacy.html`** про аналитику и вебвизор.
- **`robots.txt`**, **`sitemap.xml`** — перед продом замените **`YOUR_DOMAIN`** на ваш HTTPS-домен.
- **`.well-known/security.txt`** — контакт для security-researchers (замените `mailto:`).
- **`nginx.static.example.conf`** — пример виртуального хоста для статики.
- Проверка локальных ссылок из корня репозитория: **`python tools/check_landing_links.py`**. Для демо-чата из `.env` генерируется **`demo-chat.local.js`** (не в git): `python tools/sync_landing_demo.py`.

Только лендинг без бота:

```bash
cd landing
python -m http.server 8080
```

В блоке **CTA** (`#lead`): **Telegram** — `https://t.me/alexhenderson`, **e-mail** — заглушка `mailto:hello@example.com` (замените на рабочий ящик для КП и счетов). Тарифы в секции `#pricing` — **ориентиры**; правьте суммы под свою модель. Таблица сравнения: `#compare`. Название **«запИИсь»** (игра слов «запись» + **ИИ**) — в шапке, футере и блоке «Знакомо?»; при желании правьте разметку и класс `.brand-ii` для акцента на буквах **ИИ**.

## Демо-чат с ИИ (без реальной записи)

Блок **«Демо-диалог»** (`#demo-chat`) шлёт текст на API бота — **записи в БД не создаются**. Ответы для **покупателя B2B** задаются базой знаний **`docs/knowledge_bases/LANDING_B2B_DEMO.md`** (настройка **`LANDING_DEMO_KNOWLEDGE_FILE`**). Это **не** тот же сценарий, что демо Telegram-бот с `salon.demo.yaml` (там — роль конкретного бизнеса).

1. В **`.env`**: **`OPENAI_API_KEY`** (часто **OpenRouter** / **Groq** / **Gemini** — `OPENAI_BASE_URL` / `OPENAI_MODEL`, см. `.env.example`), **`DEMO_CHAT_SECRET`**, опционально **`DEMO_CHAT_API_BASE`** (по умолчанию `http://127.0.0.1:8787`), для лендинга на другом домене — **`DEMO_CHAT_CORS_ORIGIN`**.
2. Из **корня репозитория**: **`python tools/sync_landing_demo.py`** — генерирует **`landing/demo-chat.local.js`** (файл в **`.gitignore`**, секрет не попадает в git). В **`index.html`** подключается сразу после `<body>`.
3. **Один запуск бота + лендинга:** **`python tools/start_landing_demo.py`** — синк, подъём бота, ожидание `/health`, затем **`http://127.0.0.1:8080`**. Остановка: **Ctrl+C** (бот тоже гасится).

Вручную: терминал 1 — `python -m bot.main`, терминал 2 — `python tools/sync_landing_demo.py` и `cd landing && python -m http.server 8080`.

Пока нет **`demo-chat.local.js`** (не запускали sync) или нет **`DEMO_CHAT_SECRET`** — поле демо отключено и показывается подсказка.

Для **продакшена** задайте **`DEMO_CHAT_API_BASE`** на публичный HTTPS-URL API и после деплоя снова выполните sync на машине с актуальным `.env` (или соберите `demo-chat.local.js` в CI с секретом из переменных окружения — не коммить).

**Cloudflare Pages:** пошагово — **`docs/DEPLOY_CLOUDFLARE_PAGES.md`** (дашборд или `wrangler pages deploy landing`).
