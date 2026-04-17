# Подключение Google Calendar

Бот создаёт событие в календаре при новой записи, удаляет при отмене и обновляет при переносе. Используется **OAuth 2.0 (тип «Приложение для компьютера»)** — один раз открывается браузер, дальше токен хранится в `config/token.json`.

## 1. Google Cloud Console

1. Откройте [Google Cloud Console](https://console.cloud.google.com/) и создайте проект (или выберите существующий).
2. **APIs & Services → Library** — найдите **Google Calendar API** → **Enable**.

## 2. Экран согласия OAuth

**APIs & Services → OAuth consent screen**

- Тип пользователей: **External** (или **Internal**, если только корпоративный Google Workspace).
- Заполните название приложения, email поддержки.
- На шаге **Scopes** добавьте: `https://www.googleapis.com/auth/calendar` (или через «Add or remove scopes» → Calendar API → …/auth/calendar).
- Если приложение в статусе **Testing**, в разделе **Test users** добавьте **Google-аккаунт**, под которым будете входить в браузере при первой авторизации. Без этого Google вернёт `access_denied`.

## 3. Учётные данные OAuth

**APIs & Services → Credentials → Create Credentials → OAuth client ID**

- Application type: **Desktop app** (важно: не «Web application»).
- Скачайте JSON и сохраните как **`config/credentials.json`** в репозитории (файл уже в `.gitignore`).

## 4. Переменные окружения

В `.env` (или оставьте значения по умолчанию):

```env
GOOGLE_CREDENTIALS_FILE=config/credentials.json
GOOGLE_CALENDAR_ID=primary
```

- **`primary`** — основной календарь того Google-аккаунта, под которым вы авторизовались.
- **`auto`** — при первом успешном старте бот **сам создаёт** отдельный вторичный календарь: название **`{имя бизнеса из salon.yaml} — запИИсь`**, либо просто **`запИИсь`**, если имя в конфиге пустое. **ID** сохраняется в **`data/google_calendar_id.txt`** (не коммитить) и дальше переиспользуется. Удобно для демо и клиентов, чтобы не засорять личный календарь.
- **Явный ID** другого календаря: в Google Calendar → настройки календаря → **Интеграция календаря** → скопируйте **ID календаря**.

Чтобы **снова** получить новый автокалендарь, остановите бота, удалите **`data/google_calendar_id.txt`**, выставьте **`GOOGLE_CALENDAR_ID=auto`**, запустите снова (или вручную удалите старый календарь в Google и сотрите файл).

Часовой пояс событий берётся из **`TIMEZONE`** в `.env` (например `Europe/Moscow`) — он должен совпадать с логикой расписания в боте.

## 5. Первый вход (браузер)

**На своём ПК** (удобнее, чем на headless VPS):

```bash
python tools/google_calendar_oauth.py
```

Откроется браузер — войдите в нужный Google-аккаунт и разрешите доступ. Появится **`config/token.json`** — не коммитьте.

Либо при первом запуске бота локально:

```bash
python -m bot.main
```

Если `credentials.json` на месте, а `token.json` ещё нет, откроется **браузер** — то же самое.

### VPS без браузера

Сделайте шаг с OAuth **на ПК**, затем скопируйте на сервер **`config/credentials.json`** и **`config/token.json`** в каталог проекта (например `/opt/ai-booking-bot/config/`), выставьте владельца пользователю бота и **`chmod 600`**, перезапустите **`ai-booking-bot`**.

В логах должно быть: `Google Calendar connected` / `Google Calendar integration enabled`.

## 6. Проверка

1. Сделайте тестовую запись через бота.
2. Откройте [Google Calendar](https://calendar.google.com/) под тем же аккаунтом — должно появиться событие с названием услуги и клиентом.

## Частые проблемы

| Симптом | Что сделать |
|--------|-------------|
| `access_denied` | Добавьте свой email в **Test users** на экране согласия (режим Testing). |
| `invalid_grant` / токен устарел | Удалите `config/token.json` и перезапустите бота — снова пройдите вход в браузере. |
| Событий нет, в логе «credentials not found» | Проверьте путь `GOOGLE_CREDENTIALS_FILE` и наличие файла. |
| Событие не в том календаре | Укажите нужный `GOOGLE_CALENDAR_ID` вместо `primary` / `auto`, либо удалите `data/google_calendar_id.txt` и пересоздайте при `auto`. |

## Безопасность

- Не публикуйте `credentials.json` и `token.json`.
- Для продакшена рассмотрите отдельный проект GCP и ограничение по пользователям/домену.
