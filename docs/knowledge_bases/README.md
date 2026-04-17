# Базы знаний для ИИ

| Файл | Назначение |
|------|------------|
| `LANDING_B2B_DEMO.md` | Демо-чат на **маркетинговом лендинге**: ответы **покупателю продукта** (B2B), без записи в БД. Подключается в `bot/services/landing_demo_chat.py`. |
| `config/salon.yaml` / `config/salon.demo.yaml` | Данные **конкретного бизнеса** для боевого и демо Telegram-бота (услуги, FAQ, расписание). |

Путь к файлу лендинга задаётся в настройках: **`LANDING_DEMO_KNOWLEDGE_FILE`** (по умолчанию `docs/knowledge_bases/LANDING_B2B_DEMO.md`).
