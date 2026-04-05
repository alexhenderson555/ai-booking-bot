"""Lightweight admin dashboard server for operational visibility."""

from __future__ import annotations

import html
import json
import logging
from datetime import date, datetime, timedelta

from aiohttp import web

from bot.models.database import get_booking_stats, get_bookings_for_date, get_bookings_in_range
from bot.services.booking_service import SlotUnavailableError, book_appointment
from bot.services.schedule_service import get_available_slots
from bot.settings import settings
from bot.utils.config_loader import get_config

logger = logging.getLogger(__name__)

_DOW = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
_MONTH = ["янв", "фев", "мар", "апр", "мая", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"]


def _is_authorized(request: web.Request) -> bool:
    token = settings.admin_dashboard_token.strip()
    if not token:
        return False
    provided = request.query.get("token", "").strip()
    return provided == token


def _is_self_booking_authorized(request: web.Request) -> bool:
    token = settings.self_booking_token.strip()
    if not token:
        return False
    provided = request.query.get("token", "").strip()
    return provided == token


def _fmt_day_label(d: date) -> str:
    return f"{_DOW[d.weekday()]}, {d.day} {_MONTH[d.month - 1]}"


def _status_class(status: str) -> str:
    return {
        "confirmed": "st-confirmed",
        "completed": "st-completed",
        "cancelled": "st-cancelled",
        "no_show": "st-noshow",
    }.get(status, "st-default")


def _status_text(status: str) -> str:
    return {
        "confirmed": "Подтверждено",
        "completed": "Завершено",
        "cancelled": "Отменено",
        "no_show": "No-show",
    }.get(status, status)


def _render_bookings_table(title: str, rows: list[dict]) -> str:
    cfg = get_config()
    staff_label = cfg.business.staff_label.capitalize()
    if not rows:
        return (
            f"<section class='panel'><h3>{html.escape(title)}</h3>"
            "<p class='muted'>Записей нет.</p></section>"
        )

    body_rows: list[str] = []
    for b in rows:
        service = cfg.get_service_by_id(b["service_id"])
        master = cfg.get_master_by_id(b["master_id"])
        service_name = service.name if service else b["service_id"]
        master_name = master.name if master else b["master_id"]
        body_rows.append(
            "<tr>"
            f"<td>#{b['id']}</td>"
            f"<td>{html.escape(b['booking_time'])}</td>"
            f"<td>{html.escape(service_name)}</td>"
            f"<td>{html.escape(master_name)}</td>"
            f"<td>{int(b['price'])} ₽</td>"
            "</tr>"
        )

    return (
        f"<section class='panel'><h3>{html.escape(title)}</h3>"
        "<div class='table-wrap'><table>"
        f"<thead><tr><th>ID</th><th>Время</th><th>Услуга</th><th>{html.escape(staff_label)}</th><th>Цена</th></tr></thead>"
        f"<tbody>{''.join(body_rows)}</tbody></table></div></section>"
    )


def _render_week_calendar(bookings: list[dict], week_days: list[date]) -> str:
    cfg = get_config()
    staff_label = cfg.business.staff_label.capitalize()
    by_master_day: dict[tuple[str, str], list[dict]] = {}
    for row in bookings:
        key = (row["master_id"], row["booking_date"])
        by_master_day.setdefault(key, []).append(row)

    day_headers = "".join(
        f"<th><div>{_DOW[d.weekday()]}</div><small>{d.day} {_MONTH[d.month - 1]}</small></th>"
        for d in week_days
    )

    rows_html: list[str] = []
    for master in cfg.get_staff():
        cells: list[str] = []
        for d in week_days:
            day_key = d.isoformat()
            items = by_master_day.get((master.id, day_key), [])
            if not items:
                cells.append("<td><div class='empty'>—</div></td>")
                continue

            cards: list[str] = []
            for b in items:
                service = cfg.get_service_by_id(b["service_id"])
                service_name = service.name if service else b["service_id"]
                cards.append(
                    "<div class='slot "
                    + _status_class(b["status"])
                    + "'>"
                    + f"<div class='slot-time'>{html.escape(b['booking_time'])}</div>"
                    + f"<div class='slot-service'>{html.escape(service_name)}</div>"
                    + f"<div class='slot-meta'>{_status_text(b['status'])}</div>"
                    + "</div>"
                )
            cells.append("<td>" + "".join(cards) + "</td>")
        rows_html.append(
            "<tr>"
            f"<th class='master'>{html.escape(master.name)}</th>"
            + "".join(cells)
            + "</tr>"
        )

    return (
        "<section class='panel'>"
        "<h3>Календарь по специалистам — 7 дней</h3>"
        "<div class='legend'>"
        "<span class='dot st-confirmed'></span>Подтверждено"
        "<span class='dot st-completed'></span>Завершено"
        "<span class='dot st-cancelled'></span>Отменено"
        "<span class='dot st-noshow'></span>No-show"
        "</div>"
        "<div class='calendar-wrap'>"
        "<table class='calendar'>"
        f"<thead><tr><th>{html.escape(staff_label)}</th>"
        + day_headers
        + "</tr></thead>"
        "<tbody>"
        + "".join(rows_html)
        + "</tbody></table></div></section>"
    )


def _render_dashboard_page(
    stats: dict[str, int],
    today_rows: list[dict],
    tomorrow_rows: list[dict],
    week_rows: list[dict],
    week_days: list[date],
    token: str,
    view: str,
) -> str:
    cancellation_rate = (stats["cancelled"] / stats["total"] * 100) if stats["total"] else 0.0
    today_active = "nav-active" if view == "today" else ""
    week_active = "nav-active" if view == "week" else ""
    main_section = (
        _render_bookings_table("Сегодня", today_rows) + _render_bookings_table("Завтра", tomorrow_rows)
        if view == "today"
        else _render_week_calendar(week_rows, week_days)
    )

    return f"""<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Salon Ops Dashboard</title>
  <style>
    :root {{
      --bg: #0f1115;
      --bg-2: #171b22;
      --card: #1d2430;
      --line: #2d3748;
      --text: #eef2ff;
      --muted: #9aa7bd;
      --accent: #6ee7b7;
      --accent-2: #7aa2ff;
      --ok: #34d399;
      --done: #60a5fa;
      --warn: #f59e0b;
      --danger: #f87171;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: radial-gradient(1200px 500px at 15% -20%, #243044 0%, var(--bg) 55%);
      color: var(--text);
      font: 15px/1.45 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }}
    .wrap {{ max-width: 1080px; margin: 36px auto; padding: 0 16px; }}
    .head {{
      display: flex; align-items: end; justify-content: space-between; gap: 16px; margin-bottom: 20px;
    }}
    h1 {{ margin: 0; font-size: 28px; letter-spacing: 0.2px; }}
    .sub {{ color: var(--muted); font-size: 13px; }}
    .grid {{
      display: grid; gap: 12px;
      grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
      margin-bottom: 16px;
    }}
    .card {{
      background: linear-gradient(180deg, #1f2734, var(--card));
      border: 1px solid var(--line); border-radius: 14px; padding: 14px;
    }}
    .k {{ color: var(--muted); font-size: 12px; margin-bottom: 6px; }}
    .v {{ font-size: 24px; font-weight: 700; }}
    .panel {{
      background: var(--bg-2);
      border: 1px solid var(--line);
      border-radius: 14px;
      padding: 14px;
      margin-bottom: 12px;
    }}
    h3 {{ margin: 0 0 10px; font-size: 16px; }}
    .muted {{ color: var(--muted); margin: 0; }}
    .table-wrap {{ overflow: auto; }}
    table {{ width: 100%; border-collapse: collapse; min-width: 560px; }}
    th, td {{ text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--line); }}
    th {{ color: var(--muted); font-weight: 600; font-size: 12px; text-transform: uppercase; letter-spacing: 0.04em; }}
    .pill {{ color: var(--accent); }}
    .pill-2 {{ color: var(--accent-2); }}
    .nav {{
      display: inline-flex; gap: 6px; margin-bottom: 12px; background: #121826;
      border: 1px solid var(--line); border-radius: 999px; padding: 4px;
    }}
    .nav a {{
      color: var(--muted); text-decoration: none; padding: 7px 12px;
      border-radius: 999px; font-size: 13px; transition: .15s ease;
    }}
    .nav a:hover {{ color: var(--text); }}
    .nav .nav-active {{ background: #273247; color: var(--text); }}
    .calendar-wrap {{ overflow: auto; }}
    .calendar {{ width: 100%; border-collapse: separate; border-spacing: 0; min-width: 980px; }}
    .calendar th, .calendar td {{ vertical-align: top; padding: 10px; border-bottom: 1px solid var(--line); }}
    .calendar thead th {{ color: var(--muted); font-size: 12px; font-weight: 600; background: #131927; position: sticky; top: 0; z-index: 1; }}
    .calendar .master {{ width: 160px; color: var(--text); font-size: 14px; background: #131927; }}
    .calendar th small {{ color: var(--muted); font-weight: 500; }}
    .slot {{
      border: 1px solid var(--line); border-left-width: 4px; border-radius: 10px;
      padding: 7px 8px; margin-bottom: 7px; background: #101722;
    }}
    .slot-time {{ font-weight: 700; font-size: 13px; }}
    .slot-service {{ font-size: 12px; color: var(--text); margin-top: 2px; }}
    .slot-meta {{ font-size: 11px; color: var(--muted); margin-top: 4px; }}
    .st-confirmed {{ border-left-color: var(--ok); }}
    .st-completed {{ border-left-color: var(--done); }}
    .st-cancelled {{ border-left-color: var(--warn); }}
    .st-noshow {{ border-left-color: var(--danger); }}
    .st-default {{ border-left-color: var(--line); }}
    .legend {{
      display: flex; gap: 12px; align-items: center; color: var(--muted);
      font-size: 12px; margin-bottom: 10px;
    }}
    .dot {{
      display: inline-block; width: 8px; height: 8px; border-radius: 999px; margin-right: 6px;
      vertical-align: middle;
    }}
    .empty {{ color: #586177; font-size: 13px; }}
    .footer {{ margin-top: 12px; color: var(--muted); font-size: 12px; }}
  </style>
</head>
<body>
  <main class="wrap">
    <header class="head">
      <div>
        <h1>Salon Ops Dashboard</h1>
        <div class="sub">Локальная панель администратора</div>
      </div>
      <div class="sub">Обновите страницу для свежих данных</div>
    </header>

    <section class="grid">
      <article class="card"><div class="k">Подтверждено сегодня</div><div class="v pill">{stats["today_confirmed"]}</div></article>
      <article class="card"><div class="k">Подтверждено завтра</div><div class="v pill-2">{stats["tomorrow_confirmed"]}</div></article>
      <article class="card"><div class="k">Ближайшие 7 дней</div><div class="v">{stats["next_7_days_confirmed"]}</div></article>
      <article class="card"><div class="k">Создано за {stats["window_days"]} дней</div><div class="v">{stats["total"]}</div></article>
      <article class="card"><div class="k">Отмены</div><div class="v">{stats["cancelled"]} ({cancellation_rate:.1f}%)</div></article>
      <article class="card"><div class="k">No-show</div><div class="v">{stats["no_show"]}</div></article>
    </section>

    <nav class="nav">
      <a class="{today_active}" href="/?token={html.escape(token)}&view=today">Сегодня / Завтра</a>
      <a class="{week_active}" href="/?token={html.escape(token)}&view=week">Неделя по специалистам</a>
    </nav>

    {main_section}
    <div class="footer">Telegram bot admin controls остаются в чате – это панель мониторинга.</div>
  </main>
</body>
</html>"""


async def dashboard_handler(request: web.Request) -> web.Response:
    if not _is_authorized(request):
        return web.Response(text="Unauthorized", status=401)

    today = date.today().isoformat()
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    week_start = date.today()
    week_days = [week_start + timedelta(days=i) for i in range(7)]
    week_end = week_days[-1].isoformat()
    view = request.query.get("view", "today").strip().lower()
    if view not in {"today", "week"}:
        view = "today"

    stats = await get_booking_stats(days=30)
    today_rows = await get_bookings_for_date(today)
    tomorrow_rows = await get_bookings_for_date(tomorrow)
    week_rows = await get_bookings_in_range(week_start.isoformat(), week_end)
    html_page = _render_dashboard_page(
        stats=stats,
        today_rows=today_rows,
        tomorrow_rows=tomorrow_rows,
        week_rows=week_rows,
        week_days=week_days,
        token=request.query.get("token", ""),
        view=view,
    )
    return web.Response(text=html_page, content_type="text/html")


def _public_meta() -> dict:
    cfg = get_config()
    return {
        "business": {
            "name": cfg.business.name,
            "description": cfg.business.description,
            "staff_label": cfg.business.staff_label.capitalize(),
            "address": cfg.business.address,
            "phone": cfg.business.phone,
        },
        "services": [
            {
                "id": s.id,
                "name": s.name,
                "duration_min": s.duration_min,
                "price": s.price,
                "category": s.category,
            }
            for s in cfg.services
        ],
        "staff": [{"id": m.id, "name": m.name} for m in cfg.get_staff()],
    }


def _render_public_booking_form(token: str) -> str:
    meta_json = json.dumps(_public_meta(), ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Онлайн-запись</title>
<style>
:root{{--bg:#0f1115;--panel:#171b22;--line:#2d3748;--txt:#eef2ff;--muted:#9aa7bd;--accent:#7aa2ff;}}
*{{box-sizing:border-box}}
body{{margin:0;background:radial-gradient(1200px 500px at 15% -20%, #243044 0%, var(--bg) 55%);color:var(--txt);font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;padding:24px}}
.card{{max-width:760px;margin:0 auto;background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:18px}}
h2{{margin:0 0 6px}} .muted{{margin:0 0 14px;color:var(--muted);font-size:13px}}
label{{display:block;margin:10px 0 6px;color:var(--muted);font-size:13px}}
input,select,button{{width:100%;padding:11px;border-radius:10px;border:1px solid var(--line);background:#101722;color:var(--txt)}}
button{{background:#30425f;cursor:pointer;margin-top:14px}}
.row{{display:grid;grid-template-columns:1fr 1fr;gap:10px}}
.hint{{margin-top:8px;color:var(--muted);font-size:12px}}
.msg{{margin:8px 0 2px;font-size:14px}}
.ok{{color:#22c55e}} .err{{color:#f87171}}
@media (max-width:640px){{.row{{grid-template-columns:1fr}}}}
</style></head><body>
<main class="card">
  <h2 id="bizName">Онлайн-запись</h2>
  <p class="muted" id="bizDesc"></p>
  <div id="message" class="msg"></div>
  <form id="bookingForm">
    <div class="row">
      <div><label>Имя</label><input id="firstName" required></div>
      <div><label>Телефон</label><input id="phone" required></div>
    </div>
    <div class="row">
      <div><label>Услуга</label><select id="serviceId" required></select></div>
      <div><label id="staffLabel">Специалист</label><select id="masterId" required></select></div>
    </div>
    <div class="row">
      <div><label>Дата</label><input id="bookingDate" type="date" required></div>
      <div><label>Свободный слот</label><select id="bookingTime" required><option value="">Сначала выберите дату</option></select></div>
    </div>
    <button type="button" id="loadSlots">Показать свободные слоты</button>
    <button type="submit">Записаться</button>
    <p class="hint">Подбор слотов и создание записи работают через API.</p>
  </form>
</main>
<script>
const TOKEN = {json.dumps(token)};
const META = {meta_json};
const msg = document.getElementById('message');
const serviceSelect = document.getElementById('serviceId');
const staffSelect = document.getElementById('masterId');
const timeSelect = document.getElementById('bookingTime');
const dateInput = document.getElementById('bookingDate');
const staffLabel = document.getElementById('staffLabel');
document.getElementById('bizName').textContent = META.business.name + ' - онлайн-запись';
document.getElementById('bizDesc').textContent = META.business.description || 'Выберите удобное время и отправьте заявку.';
staffLabel.textContent = META.business.staff_label;
function setMsg(text, ok=false) {{ msg.className = 'msg ' + (ok ? 'ok':'err'); msg.textContent = text; }}
for (const s of META.services) {{
  const o = document.createElement('option');
  o.value = s.id; o.textContent = `${{s.name}} - ${{s.price}} ₽ (${{s.duration_min}} мин)`; serviceSelect.appendChild(o);
}}
for (const m of META.staff) {{
  const o = document.createElement('option');
  o.value = m.id; o.textContent = m.name; staffSelect.appendChild(o);
}}
async function loadSlots() {{
  setMsg('');
  const service_id = serviceSelect.value;
  const master_id = staffSelect.value;
  const date = dateInput.value;
  if (!service_id || !master_id || !date) {{ setMsg('Выберите услугу, специалиста и дату.'); return; }}
  const url = `/api/v1/slots?token=${{encodeURIComponent(TOKEN)}}&service_id=${{encodeURIComponent(service_id)}}&master_id=${{encodeURIComponent(master_id)}}&date=${{encodeURIComponent(date)}}`;
  const res = await fetch(url);
  const data = await res.json();
  timeSelect.innerHTML = '';
  const slots = data.slots || [];
  if (!slots.length) {{
    const o = document.createElement('option');
    o.value = ''; o.textContent = 'Нет свободных слотов'; timeSelect.appendChild(o);
    return;
  }}
  for (const t of slots) {{
    const o = document.createElement('option');
    o.value = t; o.textContent = t; timeSelect.appendChild(o);
  }}
}}
document.getElementById('loadSlots').addEventListener('click', loadSlots);
document.getElementById('bookingForm').addEventListener('submit', async (e) => {{
  e.preventDefault();
  setMsg('');
  const payload = {{
    first_name: document.getElementById('firstName').value.trim(),
    phone: document.getElementById('phone').value.trim(),
    service_id: serviceSelect.value,
    master_id: staffSelect.value,
    booking_date: dateInput.value,
    booking_time: timeSelect.value,
  }};
  const res = await fetch(`/api/v1/bookings?token=${{encodeURIComponent(TOKEN)}}`, {{
    method:'POST', headers:{{'Content-Type':'application/json'}}, body:JSON.stringify(payload)
  }});
  const data = await res.json();
  if (!res.ok || !data.ok) {{ setMsg(data.error || 'Не удалось создать запись'); return; }}
  setMsg(`Запись создана. Номер #${{data.booking_id}}`, true);
}});
</script></body></html>"""


async def self_book_form_handler(request: web.Request) -> web.Response:
    if not _is_self_booking_authorized(request):
        return web.Response(text="Unauthorized", status=401)
    token = request.query.get("token", "")
    return web.Response(text=_render_public_booking_form(token), content_type="text/html")


async def api_meta_handler(request: web.Request) -> web.Response:
    if not _is_self_booking_authorized(request):
        return web.json_response({"ok": False, "error": "Unauthorized"}, status=401)
    return web.json_response({"ok": True, "meta": _public_meta()})


async def api_slots_handler(request: web.Request) -> web.Response:
    if not _is_self_booking_authorized(request):
        return web.json_response({"ok": False, "error": "Unauthorized"}, status=401)
    service_id = request.query.get("service_id", "").strip()
    master_id = request.query.get("master_id", "").strip()
    date_str = request.query.get("date", "").strip()
    cfg = get_config()
    service = cfg.get_service_by_id(service_id)
    if not service:
        return web.json_response({"ok": False, "error": "Unknown service"}, status=400)
    try:
        target_date = date.fromisoformat(date_str)
    except Exception:
        return web.json_response({"ok": False, "error": "Invalid date format"}, status=400)
    slots = await get_available_slots(
        master_id=master_id,
        target_date=target_date,
        duration_min=service.duration_min,
        service_id=service_id,
    )
    return web.json_response({"ok": True, "slots": slots})


async def api_create_booking_handler(request: web.Request) -> web.Response:
    if not _is_self_booking_authorized(request):
        return web.json_response({"ok": False, "error": "Unauthorized"}, status=401)
    try:
        payload = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "Invalid JSON"}, status=400)

    service_id = str(payload.get("service_id", "")).strip()
    master_id = str(payload.get("master_id", "")).strip()
    booking_date = str(payload.get("booking_date", "")).strip()
    booking_time = str(payload.get("booking_time", "")).strip()
    phone = str(payload.get("phone", "")).strip()
    first_name = str(payload.get("first_name", "")).strip() or "Клиент"
    if not all([service_id, master_id, booking_date, booking_time, phone]):
        return web.json_response({"ok": False, "error": "Missing required fields"}, status=400)

    try:
        pseudo_telegram_id = -int(datetime.now().timestamp() * 1000)
        booking_id = await book_appointment(
            telegram_id=pseudo_telegram_id,
            service_id=service_id,
            master_id=master_id,
            booking_date=booking_date,
            booking_time=booking_time,
            phone=phone,
            first_name=first_name,
        )
        return web.json_response({"ok": True, "booking_id": booking_id})
    except SlotUnavailableError:
        return web.json_response({"ok": False, "error": "Selected slot is unavailable"}, status=409)
    except Exception:
        logger.exception("API create booking failed")
        return web.json_response({"ok": False, "error": "Internal error"}, status=500)


async def health_handler(_: web.Request) -> web.Response:
    return web.json_response({"ok": True})


async def start_dashboard_server() -> tuple[web.AppRunner, web.TCPSite] | None:
    """Start dashboard/self-book server if any token is configured."""
    admin_enabled = bool(settings.admin_dashboard_token.strip())
    self_booking_enabled = bool(settings.self_booking_token.strip())
    if not admin_enabled and not self_booking_enabled:
        logger.info("Web server disabled (no ADMIN_DASHBOARD_TOKEN or SELF_BOOKING_TOKEN)")
        return None

    app = web.Application()
    if admin_enabled:
        app.router.add_get("/", dashboard_handler)
    if self_booking_enabled:
        app.router.add_get("/self-book", self_book_form_handler)
        app.router.add_get("/api/v1/meta", api_meta_handler)
        app.router.add_get("/api/v1/slots", api_slots_handler)
        app.router.add_post("/api/v1/bookings", api_create_booking_handler)
    app.router.add_get("/health", health_handler)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(
        runner,
        host=settings.admin_dashboard_host,
        port=settings.admin_dashboard_port,
    )
    await site.start()
    logger.info(
        "Web server running on http://%s:%d (dashboard=%s, self-booking=%s)",
        settings.admin_dashboard_host,
        settings.admin_dashboard_port,
        "on" if admin_enabled else "off",
        "on" if self_booking_enabled else "off",
    )
    return runner, site
