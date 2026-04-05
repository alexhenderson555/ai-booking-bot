# 🤖 AI Booking Bot for Small Businesses

An AI-powered Telegram bot for beauty salons, barbershops, and other small businesses that need online appointment booking. Built with Python, aiogram 3, and any OpenAI-compatible AI provider (OpenAI, Google Gemini, Groq, Ollama — or no AI at all for testing).

![Python](https://img.shields.io/badge/Python-3.12-blue)
![aiogram](https://img.shields.io/badge/aiogram-3.x-green)
![AI](https://img.shields.io/badge/AI-Multi--Provider-orange)
![License](https://img.shields.io/badge/License-MIT-yellow)

## ✨ Features

- **🧠 AI-Powered Conversations** — Natural language understanding in Russian via any OpenAI-compatible model (GPT, Gemini, Llama, etc.) or keyword fallback. Clients can ask questions in free text, not just press buttons.
- **📋 Online Booking** — Full appointment flow: category → service → master → date → time → phone → confirm.
- **📅 Smart Scheduling** — Automatically calculates available time slots based on master schedules and existing bookings.
- **📅 Google Calendar Sync** — Two-way integration: bookings appear in the salon owner's Google Calendar.
- **💰 Price List** — Dynamic price catalog from config.
- **❓ FAQ** — AI answers common questions from the knowledge base.
- **🔔 Reminders** — Automatic reminder 1 hour before the appointment.
- **✅ Reminder Actions** — Client can confirm visit or cancel directly from reminder.
- **🗓 One-Tap Reschedule** — Client can move an active booking to another free slot.
- **👩‍💼 Admin Panel** — Telegram notifications for new bookings + admin commands.
- **💾 Daily Backups** — Automatic daily SQLite backup to `data/backups/`.
- **🛡️ Race-Safe Booking** — Double-booking protection on both app and DB levels.
- **📊 Local Ops Dashboard** — Local web dashboard for today's/tomorrow's load and KPIs.
- **⚙️ Config-Driven** — All business data in a single YAML file. Clone, edit config, deploy for a new client.

## 🚀 Quick Start

### Prerequisites

- Python 3.11+
- Telegram Bot Token (get from [@BotFather](https://t.me/BotFather))
- **AI provider (optional)** — see [AI Provider Setup](#-ai-provider-setup) below. The bot works even without any AI key!

### 1. Clone and install

```bash
git clone <URL-вашего-форка-или-репозитория>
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

## 📁 Project Structure

```
ai-booking-bot/
├── bot/
│   ├── main.py                 # Entry point
│   ├── settings.py             # Environment config
│   ├── handlers/
│   │   ├── start.py            # /start command
│   │   ├── booking.py          # Multi-step booking FSM
│   │   ├── catalog.py          # Prices, FAQ, contacts, my bookings
│   │   ├── faq.py              # AI-powered free-text handler
│   │   └── admin.py            # Admin notifications & commands
│   ├── services/
│   │   ├── ai_service.py       # OpenAI integration
│   │   ├── booking_service.py  # Booking business logic
│   │   ├── schedule_service.py # Time slot calculation
│   │   ├── gcal_service.py     # Google Calendar sync
│   │   └── reminder_service.py # Appointment reminders
│   ├── models/
│   │   └── database.py         # SQLite schema & CRUD
│   └── utils/
│       └── config_loader.py    # YAML config parser
├── config/
│   ├── salon.yaml              # Business configuration
│   └── prompts/
│       └── system_prompt.txt   # AI system prompt template
├── data/                       # SQLite database (auto-created)
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── .env.example
└── README.md
```

## ⚙️ Configuration

All business data lives in `config/salon.yaml`:

```yaml
business:
  name: "Your Salon Name"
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

Dashboard views:
- `today` — KPIs + today/tomorrow tables
- `week` — 7-day staff calendar with status colors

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
- `POST /api/v1/bookings?token=...`

## 🧠 AI Provider Setup

The bot uses an **OpenAI-compatible API** — meaning you can plug in any provider that speaks the same protocol. All you change is 3 environment variables: `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL`.

### Option 0: No AI (zero cost, zero setup)

Leave `OPENAI_API_KEY` empty. The bot will use **keyword-based intent detection** and **template-based replies** from your `salon.yaml` config. Booking, prices, FAQ — everything works. You just don't get free-form AI conversation.

```env
OPENAI_API_KEY=
```

### Option 1: 🌟 Google Gemini (recommended for free testing)

**Free tier:** 15 requests/min, 1500 requests/day. More than enough for a small salon.

1. Go to [Google AI Studio](https://aistudio.google.com/apikey) and create a free API key
2. Set in `.env`:

```env
OPENAI_API_KEY=your_gemini_api_key
OPENAI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
OPENAI_MODEL=gemini-2.0-flash
```

### Option 2: Groq (free, ultra-fast inference)

**Free tier:** 30 requests/min with Llama 3.3 70B. Fastest inference provider.

1. Go to [Groq Console](https://console.groq.com/keys) and create a free API key
2. Set in `.env`:

```env
OPENAI_API_KEY=your_groq_api_key
OPENAI_BASE_URL=https://api.groq.com/openai/v1
OPENAI_MODEL=llama-3.3-70b-versatile
```

### Option 3: Ollama (100% local, 100% free)

Run AI models on your own machine. No data leaves your computer.

1. Install [Ollama](https://ollama.com)
2. Pull a model: `ollama pull llama3`
3. Set in `.env`:

```env
OPENAI_API_KEY=ollama
OPENAI_BASE_URL=http://localhost:11434/v1
OPENAI_MODEL=llama3
```

### Option 4: OpenAI (paid, best quality)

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
                SQLite    Calendar   Admin    Gemini / Groq /
                  DB       Sync     Notify   Ollama / OpenAI
```

## 💡 For New Clients

To deploy for a new client:

1. Copy the project
2. Edit `config/salon.yaml` with new business data
3. Create a new Telegram bot via @BotFather
4. Set new `.env` with the new bot token
5. Deploy — done!

**Average setup time: 1-2 hours per client**

## 📊 Cost

- **AI API**: **$0** with Gemini / Groq / Ollama, or ~$2-5/month with OpenAI
- **Hosting**: $5-10/month on any VPS (or free on home server with Ollama)
- **Telegram API**: Free
- **Google Calendar API**: Free (within quota)

## 📄 License

MIT

## 🛠️ Built With

- [aiogram 3](https://docs.aiogram.dev/) — Async Telegram bot framework
- [OpenAI-compatible API](https://platform.openai.com/docs) — GPT, Gemini, Groq, Ollama for NLU
- [aiosqlite](https://github.com/omnilib/aiosqlite) — Async SQLite
- [Google Calendar API](https://developers.google.com/calendar) — Calendar sync
- [APScheduler](https://apscheduler.readthedocs.io/) — Task scheduling
- [Pydantic](https://docs.pydantic.dev/) — Config validation
