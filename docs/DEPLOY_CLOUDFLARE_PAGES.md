# Лендинг на Cloudflare Pages

Статика из каталога **`landing/`** — без сборки (чистый HTML/CSS/JS). Подойдёт **Cloudflare Pages**: бесплатный HTTPS, CDN, кастомный домен.

## 1. Подготовка файлов

- **`robots.txt`** и **`sitemap.xml`**: замените **`YOUR_DOMAIN`** на реальный URL (например `https://zapisis.example.com`).
- **`index.html`**: после выкладки раскомментируйте `<link rel="canonical" ...>` и при необходимости добавьте **`og:image`** / **`twitter:image`**.
- **Демо-чат** (`demo-chat.local.js`) в git не входит — его генерируют локально (см. ниже). На Pages без этого файла блок демо покажет подсказку вместо формы.

## 2. Деплой через дашборд Cloudflare

1. [Cloudflare Dashboard](https://dash.cloudflare.com/) → **Workers & Pages** → **Create** → **Pages** → **Connect to Git** *или* **Direct Upload**.
2. **Если Git:** выберите репозиторий, ветку, задайте:
   - **Root directory** (корень проекта): например `ai-booking-bot`, если репозиторий — весь монорепозиторий; если репозиторий только этот бот — оставьте `/`.
   - **Build command:** пусто (или `exit 0`).
   - **Build output directory:** `landing` (путь относительно root directory).
3. **Если Direct Upload:** архив или папка должна содержать **содержимое** `landing/` так, чтобы **`index.html`** был в корне выгрузки.
4. После деплоя появится URL вида **`https://<project-name>.pages.dev`**.

## 3. Деплой через Wrangler (CLI)

Нужен [Node.js](https://nodejs.org/). Из **корня репозитория** (где лежит `landing/`):

```bash
npx wrangler pages deploy landing --project-name=zapisis-landing
```

Первый запрос откроет браузер для входа в Cloudflare. Имя проекта (`--project-name`) задайте своё; при необходимости создастся новый проект Pages.

Повторные выгрузки той же командой обновляют сайт.

## 4. Свой домен

В карточке проекта Pages: **Custom domains** → добавьте домен. DNS лучше держать в Cloudflare — запись на Pages создаётся автоматически.

## 5. Демо-чат с лендинга (опционально)

API живёт на **боте** (`POST /api/v1/demo-chat` на порту **`ADMIN_DASHBOARD_PORT`**, по умолчанию **8787**). С браузера нужен **публичный HTTPS** (туннель Cloudflare Tunnel, VPS с nginx + TLS, и т.д.).

На машине с ботом в **`.env`**:

- **`DEMO_CHAT_SECRET`** — тот же секрет, что попадает в лендинг (через `sync_landing_demo.py`).
- **`DEMO_CHAT_CORS_ORIGIN`** — точный origin лендинга, например `https://zapisis-landing.pages.dev` или `https://ваш-домен.ru` (для продакшена лучше не полагаться только на `*`).
- Публичный URL API в **`DEMO_CHAT_API_BASE`** (например `https://api.ваш-домен.ru`).

Локально перед деплоем лендинга:

```bash
python tools/sync_landing_demo.py
npx wrangler pages deploy landing --project-name=zapisis-landing
```

`sync_landing_demo.py` пишет **`landing/demo-chat.local.js`** из `.env` (токен и база API). Файл попадает в выгрузку Wrangler, даже если он в `.gitignore`.

## 6. Проверка ссылок

Из корня репозитория:

```bash
python tools/check_landing_links.py
```

## Краткий чеклист

| Шаг | Действие |
|-----|----------|
| 1 | Правки `YOUR_DOMAIN` в `robots.txt` / `sitemap.xml` |
| 2 | Деплой каталога **`landing`** как корня сайта |
| 3 | Привязка домена в Pages |
| 4 | Для демо-чата: HTTPS к API, CORS, `sync_landing_demo.py` перед `wrangler deploy` |
