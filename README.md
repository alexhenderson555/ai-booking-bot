# Zapiis · Online booking

A client asks for a service in chat. The assistant identifies what they need, checks availability against the schedule and asks for confirmation. Staff can change services and prices through configuration.

[Try a simulated booking](https://zapiis.ru/#demo-chat) · [Estimate scheduling costs](https://zapiis.ru/audit/) · [Interactive case study](https://alexeyfeskov.cv/#work/zapiis) · [Tests](tests/)

<img src="https://alexeyfeskov.cv/images/shots/zapiis-01-hero.webp" width="820" alt="Zapiis appointment booking and service selection">

## Explore the implementation

- [Bot logic](bot/) handles the conversation and scheduling rules.
- [Configuration](config/) defines the business, staff, services and prices.
- [Documentation](docs/) covers setup, integrations and operation.

The web demo uses a sample schedule. It does not create appointments. For a local Telegram bot, follow **Quick Start** below with your own bot token.

## 🇷🇺 Возможности продукта (кратко)

Ниже — **актуальный** список на русском; детали конфигурации — в `config/salon.yaml` и `.env.example`.

- **Хостинг** — по умолчанию разворачиваем мы на своём сервере (клиент получает готового бота); при желании клиент может хостить сам (VPS/Docker).
- **Запись в Telegram, VK и MAX** — один сценарий (услуга → мастер → время → подтверждение), настраивается YAML.
- **Несколько филиалов** — в конфиге блок `locations`, у мастеров опционально `location_id`; при более чем одной точке клиент выбирает адрес перед категорией услуг.
- **ИИ и FAQ** — ответы из базы в `salon.yaml`; провайдер задаётся через OpenAI-compatible API (см. раздел AI ниже).
- **Google Calendar** — события записей в календарь владельца (опционально, credentials на сервере).
- **Напоминания, отмена, перенос** — порог отмены задаётся `CANCELLATION_CUTOFF_HOURS`.
- **Депозит онлайн (опционально)** — [YooKassa](https://yookassa.ru/): переменные `YOOKASSA_SHOP_ID`, `YOOKASSA_SECRET_KEY`, `YOOKASSA_RETURN_URL`; webhook `POST /api/v1/payments/yookassa` (проксируйте с HTTPS). В конфиге: `deposit_required` / `deposit_amount`.
- **Локальная панель** — `/?token=…` оперативные записи и KPI, **`/analytics?token=…`** — графики (созданные записи, статусы, загрузка по мастерам), **`/config?token=…`** — правка `salon.yaml` без рестарта.
- **Уведомления админам** — основной чат из `ADMIN_CHAT_ID` + дополнительные из `notifications.extra_telegram_chat_ids` в YAML; события: новая запись, отмена, перенос.
- **White-label меню** — блок `branding` в YAML (подписи кнопок главного меню и строка приветствия).
- **Онлайн-запись с сайта** — `SELF_BOOKING_TOKEN`, страница `/self-book`, API; при нескольких точках в форме выбирается филиал.
- **Бэкапы БД** — ежедневно в `data/backups/`; экспорт CSV из Telegram-админки (`/export_csv`).

Подробнее о продажах и внедрении: **`docs/PRODUCT_MASTER_PLAYBOOK.md`**, карта проекта: **`docs/PROJECT_HANDBOOK.md`**.

## ✨ Features

- **🧠 AI-Powered Conversations** — Natural language understanding in Russian via any OpenAI-compatible model (GPT, Gemini, Llama, etc.) or keyword fallback. Clients can ask questions in free text, not just press buttons. **Inline buttons** for services/times/dates reduce typing.
- **🎤 Voice Messages** — Users can send voice notes; Whisper transcribes them and processes as text.
- **📋 Online Booking** — Full appointment flow: category → service → master → date → time → phone → confirm (with optional **branch selection** when multiple `locations` are configured).
- **🔄 Repeat Booking** — "Как в прошлый раз" — rebook the same service/master from your last visit.
- **📝 Waitlist** — When no slots are available, users can join a waitlist and get notified when slots open.
- **⭐ Post-Visit Reviews** — After a completed appointment, users are prompted to rate their experience (1-5 stars).
- **📅 Smart Scheduling** — Automatically calculates available time slots based on master schedules and existing bookings.
- **📅 Google Calendar Sync** — Two-way integration: bookings appear in the business owner's Google Calendar.
- **💰 Price List** — Dynamic price catalog from config.
- **❓ FAQ** — AI answers common questions from the knowledge base.
- **🔔 Reminders** — Automatic reminder 1 hour before the appointment.
- **✅ Reminder Actions** — Client can confirm visit or cancel directly from reminder.
- **🗓 One-Tap Reschedule** — Client can move an active booking to another free slot.
- **👩‍💼 Admin Notifications** — Telegram alerts for new bookings, cancellations, and reschedules to **multiple chat IDs** (`ADMIN_CHAT_ID` + optional `notifications.extra_telegram_chat_ids` in YAML).
- **💳 Optional Deposit (YooKassa)** — Online prepayment link after booking when `deposit_required` is set and YooKassa env vars are configured; HTTP webhook on `/api/v1/payments/yookassa`.
- **💾 Daily Backups** — Automatic daily SQLite backup to `data/backups/`.
- **🛡️ Race-Safe Booking** — Double-booking protection on both app and DB levels.
- **🚦 Rate Limiting** — Per-user rate limits for messages and AI requests to prevent abuse.
- **📊 Local Ops Dashboard + Analytics** — Web UI on the bot port: today/tomorrow/week views, **analytics charts** (`/analytics`), and a **YAML editor** (`/config`) — all protected by `ADMIN_DASHBOARD_TOKEN`; edit `config/salon.yaml` without restarting the bot.
- **📈 Metrics & Sentry** — Optional Sentry error tracking (`SENTRY_DSN`) and internal metrics logging (hourly summaries).
- **🎨 Branding / White-label** — Customize main menu button labels and welcome line via `branding` in `salon.yaml`.
- **⚙️ Config-Driven** — All business data in a single YAML file. Clone, edit config, deploy for a new client.
- **🌐 Webhook Mode** — Optional webhook support instead of polling for lower latency (`WEBHOOK_URL`).
- **💬 VK & MAX (optional)** — Same AI + booking tools via [VK community bot](https://dev.vk.com/) (`VK_GROUP_TOKEN`) and [Messenger MAX](https://dev.max.ru/) (`MAX_BOT_TOKEN`). **Main menu** buttons use the same labels as in Telegram (VK: reply keyboard; MAX: inline callbacks) so the booking flow matches. Reminders on VK/MAX are plain text (confirm/cancel via chat).

## 📘 Продукт, продажи, развёртывание

Полный **playbook для тебя и для разговора с клиентом** — что продавать, как искать лиды, как вести диалог, честный список функций: **`docs/PRODUCT_MASTER_PLAYBOOK.md`**.

**Карта проекта, роли демо (лендинг vs Telegram), навигация по `docs/`:** **`docs/PROJECT_HANDBOOK.md`**.  
**Памятка после сброса контекста (продукт, деплой, REG.RU, VPS, env):** **`docs/CONTEXT_RESET_GUIDE.md`**.

## 🚀 Quick Start

### Prerequisites

- Python 3.11+
- Telegram Bot Token (get from [@BotFather](https://t.me/BotFather))
- **AI provider (optional)** — see [AI Provider Setup](#-ai-provider-setup) below. The bot works even without any AI key!

### 1. Clone and install

```bash
git clone https://github.com/alexhenderson555/ai-booking-bot.git
cd ai-booking-bot
python -m venv venv
source venv/bin/activate  # or venv\Scripts\activate on Windows
pip install -r requirements.txt
```

### 2. Configure

```bash
cp .env.example .env
# Edit .env with your API keys:
#   TELEGRAM_BOT_TOKEN=your_token
#   ADMIN_CHAT_ID=your_telegram_id
#   OPENAI_API_KEY=your_key
```

**Демо для ручного теста** (отдельный YAML и БД, не трогает `config/salon.yaml`):

```bash
python tools/setup_demo.py
# в .env подставьте TELEGRAM_BOT_TOKEN и ADMIN_CHAT_ID
```

В **`config/salon.demo.yaml`** задан пример **салона красоты «Локон»** (стрижка, окрашивание, маникюр; три мастера). Подробнее: **`docs/DEMO_SETUP.md`**.

### 3. Customize business config

Edit `config/salon.yaml` — add your services, staff, schedule, and FAQ.

### 4. Run

```bash
python -m bot.main
```

### Docker

```bash
docker-compose up -d
```

### Tests (optional)

```bash
pip install -r requirements-dev.txt
pytest
# с покрытием пакета bot (порог как в CI):
pytest tests/ --cov=bot --cov-report=term-missing --cov-fail-under=18
```

On GitHub, **CI** runs tests **with coverage** (`pytest-cov`) on push to `main` / `master`. Подробнее о том, что покрыто и что нет — **`docs/PRODUCT_MASTER_PLAYBOOK.md`** (раздел про тесты).

### Production notes

- **FSM storage:** by default **in-memory** (one process). Set **`REDIS_URL`** (see `.env.example`) to use **Redis** — required if you run **multiple bot processes** or want dialog state to survive restarts. `docker-compose` includes a **redis** service and sets `REDIS_URL` for the `bot` service.
- **Secrets:** set **`ADMIN_DASHBOARD_TOKEN`** before exposing the local ops dashboard; keep `.env` off the server image if you inject env at runtime. For YooKassa deposits, configure **`YOOKASSA_*`** and register the HTTPS webhook URL **`/api/v1/payments/yookassa`** in the YooKassa merchant UI.
- **Data:** persist the **`data/`** volume (SQLite) and rely on the built-in daily backup job or external snapshots.
- **Proxy:** if Telegram is unreachable, set **`BOT_PROXY_URL`** (see `.env.example`).

### Finding paying clients (B2B)

See **`docs/CLIENT_OUTREACH.md`** — niches, channels, pitch, simple pricing ideas (RU).

The **`landing/`** site (`index.html`, **RU**) is a ready-made sales page: features (slots, reminders, calendar, branches, dashboard/analytics, optional deposit), comparison table, pricing tiers, trust + “first week” checklist, FAQ, and links to **`landing/privacy.html`** and **`landing/terms.html`**. Replace placeholder prices, `mailto:`, and legal drafts before production. Also set **`YOUR_DOMAIN`** in **`landing/robots.txt`** and **`landing/sitemap.xml`**, and review **`landing/.well-known/security.txt`**. Launch checklist (RU): **`docs/SALES_LAUNCH_CHECKLIST.md`**. Deploy static landing to **Cloudflare Pages**: **`docs/DEPLOY_CLOUDFLARE_PAGES.md`**. Validate local `href` targets: **`python tools/check_landing_links.py`**.

## 📁 Project Structure

```
ai-booking-bot/
├── bot/
│   ├── main.py                 # Entry point (polling or webhook)
│   ├── settings.py             # Environment config
│   ├── handlers/
│   │   ├── start.py            # /start command
│   │   ├── booking.py          # Multi-step booking FSM
│   │   ├── catalog.py          # Prices, FAQ, contacts, my bookings
│   │   ├── faq.py              # AI-powered free-text handler
│   │   ├── ai_callbacks.py     # Inline button callbacks from AI chat
│   │   ├── voice.py            # Voice message handler (Whisper)
│   │   ├── reviews.py          # Post-visit review collection
│   │   └── admin.py            # Admin notifications & commands
│   ├── keyboards/
│   │   ├── ai_inline.py        # Inline keyboards for AI responses
│   │   ├── booking.py          # Booking flow keyboards
│   │   └── menu.py             # Main menu keyboard
│   ├── middlewares/
│   │   └── rate_limit.py       # Per-user rate limiting
│   ├── filters/
│   │   └── menu_text.py        # White-label aware menu text filters
│   ├── services/
│   │   ├── ai_service.py       # OpenAI integration
│   │   ├── ai_chat.py          # Chat completion with tool calls
│   │   ├── ai_tools.py         # AI tool definitions and execution
│   │   ├── booking_service.py  # Booking business logic
│   │   ├── schedule_service.py # Time slot calculation
│   │   ├── gcal_service.py     # Google Calendar sync
│   │   ├── reminder_service.py # Appointment reminders
│   │   ├── dashboard_service.py # aiohttp: dashboard, self-book, demo-chat, YooKassa webhook
│   │   ├── sentry_service.py   # Sentry error tracking (optional)
│   │   ├── metrics_service.py  # Internal metrics logging
│   │   └── payment_service.py  # YooKassa payment creation (optional)
│   ├── models/
│   │   └── database.py         # SQLite schema & CRUD (bookings, waitlist, reviews)
│   └── utils/
│       └── config_loader.py    # YAML config parser
├── config/
│   ├── salon.yaml              # Business configuration
│   └── prompts/
│       └── system_prompt.txt   # AI system prompt template
├── data/                       # SQLite database (auto-created)
├── docs/
│   ├── CLIENT_OUTREACH.md      # How to find B2B clients (service businesses) (RU)
│   └── SALES_LAUNCH_CHECKLIST.md # Pre-launch checklist (RU)
├── landing/                    # Static product landing (no build; see landing/README.md)
├── tests/                      # pytest (schedule, booking mocks)
├── requirements.txt
├── requirements-dev.txt        # pytest (optional)
├── Dockerfile
├── docker-compose.yml
├── .env.example
└── README.md
```

## ⚙️ Configuration

All business data lives in `config/salon.yaml`:

```yaml
business:
  name: "Your Business Name"
  address: "123 Main St"
  phone: "+7 900 123-45-67"

staff:
  - id: "anna"
    name: "Anna"
    specializations: ["Haircuts", "Coloring"]
    schedule:
      mon: "09:00-18:00"
      tue: null  # day off

services:
  - id: "haircut"
    name: "Women's Haircut"
    duration_min: 60
    price: 2500
    category: "Haircuts"

faq:
  - q: "Where are you located?"
    a: "123 Main St, 2nd floor."
```

Additional behavior settings can be configured via `.env`:

```env
# Minimum hours before appointment when cancellation is still allowed
CANCELLATION_CUTOFF_HOURS=2
```

Role naming is configurable in `business`:

```yaml
business:
  name: "Your Business"
  staff_label: "specialist"
```

`staff_label` is used in UI texts and dashboard headers.

Local admin dashboard (starts only if token is set):

```env
ADMIN_DASHBOARD_HOST=127.0.0.1
ADMIN_DASHBOARD_PORT=8787
ADMIN_DASHBOARD_TOKEN=your_secret_token
```

Open in browser:
`http://127.0.0.1:8787/?token=your_secret_token`

On a VPS with Nginx + TLS (`deploy/vps/install.sh your-api.domain`), use **`https://your-api.domain/?token=your_secret_token`** — Nginx must proxy all paths to `127.0.0.1:8787` (`deploy/vps/nginx-api.conf`). Older installs with only `/health` + demo-chat: run **`deploy/vps/upgrade-nginx-full-proxy.sh`** (uses **`patch_nginx_full_proxy.py`** when Let’s Encrypt is already configured). Details: **`deploy/vps/README.md`**.

Dashboard views:
- `today` — KPIs + today/tomorrow tables
- `week` — 7-day staff calendar with status colors
- `analytics` — `/analytics?token=...` charts (30-day trends, status mix, load by staff)

## 🧩 V1 Template Pack (Multi-service)

You can quickly switch the bot to different niches using presets in:
`config/presets/services-v1.yaml`

Included V1 presets:
- `beauty_salon`
- `barbershop`
- `dental_clinic`
- `massage_center`
- `psychotherapy`
- `tutoring`
- `consulting`
- `auto_service_basic`
- `restaurant_basic`
- `museum_timeslot`
- `photo_studio_rent`
- `coworking_rooms`

Apply preset:

```bash
python tools/apply_preset.py --list
python tools/apply_preset.py restaurant_basic
```

By default, current `config/salon.yaml` is backed up to `config/backups/`.

### V1.1 Niche fields in booking flow

You can define extra booking fields in config:

```yaml
booking_form:
  - id: "party_size"
    label: "Количество гостей"
    type: "number"   # text | number | choice
    required: true
  - id: "seating"
    label: "Предпочтение по столу"
    type: "choice"
    required: false
    options: ["У окна", "В центре зала", "Без разницы"]
```

These fields are asked after phone input, shown in confirmation, and saved to booking notes.

### V1.2 Policies and niche logic

Business-level policy fields:

```yaml
business:
  booking_mode: "exclusive"   # or "capacity"
  slot_buffer_min: 15
  peak_hours: "18:00-21:00"
  min_duration_peak_min: 120
  deposit_required: true
  deposit_amount: 1000
```

Service-level fields:

```yaml
services:
  - id: "ticket_slot"
    name: "Посещение выставки"
    duration_min: 90
    price: 500
    category: "Билеты"
    slot_capacity: 30
    price_modifiers:
      car_class:
        "Кроссовер": 1.15
```

`booking_mode: capacity` + `slot_capacity` enables per-slot quotas (stop-sell when full).

### Public self-booking form

You can enable a public booking page (non-Telegram channel) on the same local server:

```env
SELF_BOOKING_TOKEN=your_form_token
```

Open:
`http://127.0.0.1:8787/self-book?token=your_form_token`

API endpoints for web/app clients (same token in query):

- `GET /api/v1/meta?token=...`
- `GET /api/v1/slots?token=...&service_id=...&master_id=...&date=YYYY-MM-DD`
- `POST /api/v1/bookings?token=...` (JSON body may include `location_id` when multiple branches are configured)

## 🧠 AI Provider Setup

The bot uses an **OpenAI-compatible API** — meaning you can plug in any provider that speaks the same protocol. All you change is 3 environment variables: `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL`.

### Option 0: No AI (zero cost, zero setup)

Leave `OPENAI_API_KEY` empty. The bot will use **keyword-based intent detection** and **template-based replies** from your `salon.yaml` config. Booking, prices, FAQ — everything works. You just don't get free-form AI conversation.

```env
OPENAI_API_KEY=
```

### Option 1: OpenRouter (free models — default in `.env.example`)

[OpenRouter](https://openrouter.ai/) routes requests to available **free** models. Set `OPENAI_MODEL=openrouter/free` or pick a specific free model (e.g. `meta-llama/...:free`) from their catalog.

1. Create a key at [openrouter.ai/keys](https://openrouter.ai/keys)
2. Set in `.env`:

```env
OPENAI_API_KEY=your_openrouter_key
OPENAI_BASE_URL=https://openrouter.ai/api/v1
OPENAI_MODEL=openrouter/free
```

Optional (attribution on OpenRouter leaderboards): `OPENROUTER_HTTP_REFERER`, `OPENROUTER_APP_TITLE` — see `.env.example`.

### Option 2: Groq (free, fast)

**Models:** pick any id from [Groq models](https://console.groq.com/docs/models), or use **`OPENAI_MODEL=auto`** — the bot calls Groq’s `/v1/models` once and picks a suitable chat model (no hardcoded name).

1. Go to [Groq Console](https://console.groq.com/keys) and create a free API key
2. Set in `.env`:

```env
OPENAI_API_KEY=your_groq_api_key
OPENAI_BASE_URL=https://api.groq.com/openai/v1
OPENAI_MODEL=auto
```

### Option 3: 🌟 Google Gemini (free tier)

**Free tier:** subject to Google quotas — see [Google AI Studio](https://aistudio.google.com/apikey).

```env
OPENAI_API_KEY=your_gemini_api_key
OPENAI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
OPENAI_MODEL=gemini-2.5-flash
```

### Option 4: Ollama (100% local, 100% free)

Run AI models on your own machine. No data leaves your computer.

1. Install [Ollama](https://ollama.com)
2. Pull a model: `ollama pull llama3`
3. Set in `.env`:

```env
OPENAI_API_KEY=ollama
OPENAI_BASE_URL=http://localhost:11434/v1
OPENAI_MODEL=llama3
```

### Option 5: OpenAI (paid, best quality)

GPT-4o-mini is very cheap (~$0.15/1M input tokens).

```env
OPENAI_API_KEY=sk-your_key_here
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o-mini
```

## 📅 Google Calendar Setup (Optional)

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a project and enable **Google Calendar API**
3. Create **OAuth 2.0 credentials** (Desktop app type)
4. Download `credentials.json` to `config/credentials.json`
5. On first run, the bot will open a browser for OAuth consent
6. After authorization, a `token.json` will be saved automatically

**Пошагово на русском** (экран согласия, test users, тип «Desktop»): **`docs/GOOGLE_CALENDAR_SETUP.md`**

## 🤖 Bot Commands

### Client commands
- `/start` — Welcome message with main menu

### Admin commands
- `/bookings` — Show today's bookings
- `/tomorrow` — Show tomorrow's bookings
- `/stats` — Show 30-day booking KPIs (cancel rate, no-show, upcoming load)
- `/export_csv [days]` — Export bookings to CSV file (default: 30 days)

From `/bookings`, admin can mark each visit as **completed** or **no-show** in one tap.

## 🏗️ Architecture

```
User → Telegram → aiogram Bot Handler → Intent Detection (AI or Keywords)
                                       ↓
                              ┌────────┴────────┐
                              │                 │
                         Booking Flow      AI / Template Reply
                              │                 │
                    ┌─────────┼─────────┐       │
                    ↓         ↓         ↓       ↓
                SQLite    Calendar   Admin    OpenRouter / Groq /
                  DB       Sync     Notify   Gemini / Ollama / OpenAI
```

## 💡 For New Clients

To deploy for a new client:

1. Copy the project
2. Edit `config/salon.yaml` with new business data
3. Create a new Telegram bot via @BotFather
4. Set new `.env` with the new bot token
5. Deploy — done!

**Average setup time: 1-2 hours per client**

## Operating costs

Budget for hosting, model requests and any paid integrations. Usage depends on message volume and provider pricing.

## Траблшутинг

| Симптом | Что проверить |
|---------|----------------|
| Бот молчит / нет ответа | `TELEGRAM_BOT_TOKEN`, сеть, `BOT_PROXY_URL`, `TELEGRAM_HTTP_TIMEOUT` |
| ИИ не отвечает | `OPENAI_API_KEY`, `OPENAI_BASE_URL`, лимиты провайдера; без ключа — шаблонный режим |
| Ошибка календаря | `config/credentials.json`, OAuth, квоты Google Calendar API |
| `database is locked` | Один процесс на SQLite; не держать файл БД открытым в других программах |
| Демо-чат: «Неверный токен» | `DEMO_CHAT_SECRET`, `demo-chat.local.js`, кэш `?v=` в `landing/index.html` |
| CORS у демо-чата | `DEMO_CHAT_CORS_ORIGIN` на стороне API |
| Панель `/config` | `ADMIN_DASHBOARD_TOKEN`, URL и HTTPS |
| YooKassa | Webhook `/api/v1/payments/yookassa`, секреты в ЛК |
| После деплоя старое поведение | Перезапуск сервиса, venv и `pip install -r requirements.txt` |

Подробнее: **`docs/CONTEXT_RESET_GUIDE.md`**.

## 📄 License

MIT

## 🛠️ Built With

- [aiogram 3](https://docs.aiogram.dev/) — Async Telegram bot framework
- [OpenAI-compatible API](https://platform.openai.com/docs) — GPT, OpenRouter, Groq, Gemini, Ollama for NLU
- [aiosqlite](https://github.com/omnilib/aiosqlite) — Async SQLite
- [Google Calendar API](https://developers.google.com/calendar) — Calendar sync
- [APScheduler](https://apscheduler.readthedocs.io/) — Task scheduling
- [Pydantic](https://docs.pydantic.dev/) — Config validation
