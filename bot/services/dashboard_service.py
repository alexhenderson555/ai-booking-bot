"""Lightweight admin dashboard server for operational visibility."""

from __future__ import annotations

import html
import json
import logging
import time

import yaml
from datetime import date, datetime, timedelta

from aiohttp import web
from openai import (
    APIConnectionError,
    APIError,
    AuthenticationError,
    BadRequestError,
    PermissionDeniedError,
    RateLimitError,
)

try:
    from anthropic import AnthropicError as AnthropicSDKError
except ImportError:
    AnthropicSDKError = None  # type: ignore[misc, assignment]

from bot.services.landing_demo_chat import run_demo_chat

from pydantic import ValidationError

from bot.handlers.admin import apply_yookassa_webhook_payload
from bot.models.database import (
    get_booking,
    get_booking_counts_by_master,
    get_booking_stats,
    get_bookings_for_date,
    get_bookings_in_range,
    get_daily_booking_counts,
    get_deposit_revenue_kopeks_last_days,
    get_status_counts_recent,
)
from bot.services.health_deep import build_deep_health_body
from bot.services.booking_service import (
    SlotUnavailableError,
    book_appointment,
    cancel_client_booking,
    reschedule_client_booking,
)
from bot.services.payment_service import try_refund_deposit_on_cancel, yookassa_configured
from bot.services.schedule_service import get_available_slots
from bot.settings import settings
from bot.utils.config_loader import (
    apply_salon_yaml,
    get_config,
    get_config_path,
    reload_config_from_disk,
)
from bot.utils.timezone import today_tz

logger = logging.getLogger(__name__)

# IP → список unix-time запросов к демо-чату (скользящее окно; не используется для :free — см. ниже)
_demo_chat_rate: dict[str, list[float]] = {}
_DEMO_CHAT_WINDOW_SEC = 3600.0
_DEMO_CHAT_MAX_PER_WINDOW = 48


def _demo_chat_skip_ip_rate_limit() -> bool:
    """Бесплатные модели OpenRouter: суффикс `:free` или алиас `…/free` — лимит на IP с демо-чата не вешаем."""
    m = (settings.openai_model or "").strip().lower()
    return ":free" in m or m.endswith("/free")


def _log_demo_chat_provider_rate_limit(e: RateLimitError) -> None:
    """429 от провайдера: в журнал — тело ответа и типичные заголовки (иначе не видно реальной причины)."""
    parts: list[str] = [e.message]
    try:
        parts.append(f"http_status={e.status_code}")
        if e.body is not None:
            parts.append(f"body={e.body!r}")
        resp = getattr(e, "response", None)
        if resp is not None:
            h = resp.headers
            for key in (
                "retry-after",
                "x-ratelimit-limit",
                "x-ratelimit-remaining",
                "x-ratelimit-reset",
                "x-ratelimit-limit-requests",
                "x-ratelimit-remaining-requests",
            ):
                v = h.get(key)
                if v is not None:
                    parts.append(f"{key}={v!r}")
            rid = h.get("x-request-id") or e.request_id
            if rid:
                parts.append(f"x-request-id={rid!r}")
    except Exception:
        logger.exception("failed to extend rate limit log")
    logger.warning("Demo chat provider 429: %s", " | ".join(parts))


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


def _render_bookings_table(
    title: str,
    rows: list[dict],
    *,
    token: str = "",
    admin_actions: bool = False,
) -> str:
    cfg = get_config()
    staff_label = cfg.business.staff_label.capitalize()
    if not rows:
        return (
            f"<section class='panel'><h3>{html.escape(title)}</h3>"
            "<p class='muted'>Записей нет.</p></section>"
        )

    action_th = "<th>Действия</th>" if admin_actions else ""
    body_rows: list[str] = []
    for b in rows:
        service = cfg.get_service_by_id(b["service_id"])
        master = cfg.get_master_by_id(b["master_id"])
        service_name = service.name if service else b["service_id"]
        master_name = master.name if master else b["master_id"]
        st = str(b.get("status") or "")
        action_cell = ""
        if admin_actions and token and st == "confirmed":
            bid = int(b["id"])
            action_cell = (
                "<td class='admin-act'>"
                f"<button type='button' class='btn-sm danger' data-adm-cancel='{bid}'>Отменить</button> "
                f"<button type='button' class='btn-sm' data-adm-resched='{bid}'>Перенос</button>"
                "</td>"
            )
        elif admin_actions:
            action_cell = "<td class='muted'>—</td>"
        body_rows.append(
            "<tr>"
            f"<td>#{b['id']}</td>"
            f"<td>{html.escape(b['booking_time'])}</td>"
            f"<td>{html.escape(service_name)}</td>"
            f"<td>{html.escape(master_name)}</td>"
            f"<td>{int(b['price'])} \u20bd</td>"
            f"{action_cell}"
            "</tr>"
        )

    return (
        f"<section class='panel'><h3>{html.escape(title)}</h3>"
        "<div class='table-wrap'><table>"
        f"<thead><tr><th>ID</th><th>Время</th><th>Услуга</th><th>{html.escape(staff_label)}</th><th>Цена</th>"
        f"{action_th}</tr></thead>"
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
        _render_bookings_table("Сегодня", today_rows, token=token, admin_actions=True)
        + _render_bookings_table("Завтра", tomorrow_rows, token=token, admin_actions=True)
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
    .btn-sm {{
      font-size: 11px; padding: 4px 8px; margin-right: 4px;
      border-radius: 8px; border: 1px solid var(--line); background: #273247; color: var(--text);
      cursor: pointer;
    }}
    .btn-sm.danger {{ border-color: #7f1d1d; background: #3f1a1a; color: #fecaca; }}
    .btn-sm:hover {{ filter: brightness(1.08); }}
    td.admin-act {{ white-space: nowrap; }}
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
      <a href="/analytics?token={html.escape(token)}">Аналитика</a>
    </nav>

    {main_section}
    <div class="footer">
      <a href="/analytics?token={html.escape(token)}">Аналитика</a>
      · <a href="/config?token={html.escape(token)}">Конфиг салона (YAML)</a>
      · Telegram-админка по-прежнему в чате — здесь мониторинг и правка конфига.
    </div>
  </main>
  <script>
  (function() {{
    const T = {json.dumps(token)};
    document.querySelectorAll("[data-adm-cancel]").forEach((btn) => {{
      btn.addEventListener("click", async () => {{
        const id = btn.getAttribute("data-adm-cancel");
        if (!confirm("Отменить запись #" + id + "?")) return;
        const r = await fetch("/api/v1/admin/bookings/" + id + "/cancel?token=" + encodeURIComponent(T), {{ method: "POST" }});
        const j = await r.json();
        alert(j.ok ? "Запись отменена." : (j.error || "Ошибка"));
        if (j.ok) location.reload();
      }});
    }});
    document.querySelectorAll("[data-adm-resched]").forEach((btn) => {{
      btn.addEventListener("click", async () => {{
        const id = btn.getAttribute("data-adm-resched");
        const d = prompt("Новая дата (YYYY-MM-DD)");
        const t = prompt("Новое время (HH:MM)");
        if (!d || !t) return;
        const r = await fetch("/api/v1/admin/bookings/" + id + "/reschedule?token=" + encodeURIComponent(T), {{
          method: "POST",
          headers: {{ "Content-Type": "application/json" }},
          body: JSON.stringify({{ booking_date: d, booking_time: t }}),
        }});
        const j = await r.json();
        alert(j.ok ? "Перенос выполнен." : (j.error || "Ошибка"));
        if (j.ok) location.reload();
      }});
    }});
  }})();
  </script>
</body>
</html>"""


def _render_analytics_page(
    token: str,
    daily: list[tuple[str, int]],
    by_master: list[tuple[str, int]],
    status_mix: dict[str, int],
    stats30: dict[str, int],
    deposit_revenue_rub: int = 0,
) -> str:
    cfg = get_config()
    master_labels: list[str] = []
    master_vals: list[int] = []
    for mid, cnt in by_master[:14]:
        m = cfg.get_master_by_id(mid)
        master_labels.append(m.name if m else mid)
        master_vals.append(cnt)

    chart_payload = {
        "daily_labels": [d[0] for d in daily],
        "daily_vals": [d[1] for d in daily],
        "master_labels": master_labels,
        "master_vals": master_vals,
        "status_labels": list(status_mix.keys()),
        "status_vals": [status_mix[k] for k in status_mix.keys()],
    }
    payload_json = json.dumps(chart_payload, ensure_ascii=False)

    cancel_rate = (
        (stats30["cancelled"] / stats30["total"] * 100) if stats30.get("total") else 0.0
    )
    biz = html.escape(cfg.business.name)

    return f"""<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <meta name="robots" content="noindex,nofollow" />
  <title>Аналитика — {biz}</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
  <style>
    :root {{
      --bg: #0c0e12;
      --bg2: #12161e;
      --card: #171d28;
      --line: #2a3344;
      --text: #e8ecff;
      --muted: #8b97b3;
      --accent: #5eead4;
      --accent2: #818cf8;
      --warn: #fbbf24;
      --bad: #f87171;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      min-height: 100vh;
      background:
        radial-gradient(900px 420px at 80% -10%, #1e2a3d 0%, transparent 55%),
        radial-gradient(700px 380px at 10% 20%, #152238 0%, var(--bg) 60%);
      color: var(--text);
      font: 15px/1.5 ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif;
    }}
    .wrap {{ max-width: 1120px; margin: 0 auto; padding: 32px 18px 48px; }}
    header {{
      display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between;
      gap: 14px; margin-bottom: 28px;
    }}
    h1 {{ margin: 0; font-size: 26px; font-weight: 700; letter-spacing: -0.02em; }}
    .sub {{ color: var(--muted); font-size: 13px; max-width: 520px; }}
    .nav {{
      display: inline-flex; flex-wrap: wrap; gap: 8px; align-items: center;
      background: rgba(18, 22, 30, 0.85); border: 1px solid var(--line);
      border-radius: 999px; padding: 5px 8px;
    }}
    .nav a {{
      color: var(--muted); text-decoration: none; padding: 8px 14px; border-radius: 999px;
      font-size: 13px; transition: color .15s, background .15s;
    }}
    .nav a:hover {{ color: var(--text); background: #1f2736; }}
    .kpis {{
      display: grid; gap: 12px;
      grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
      margin-bottom: 22px;
    }}
    .kpi {{
      background: linear-gradient(165deg, #1a2230, var(--card));
      border: 1px solid var(--line); border-radius: 16px; padding: 16px 18px;
      position: relative; overflow: hidden;
    }}
    .kpi::before {{
      content: ""; position: absolute; inset: 0;
      background: radial-gradient(400px 120px at 0% 0%, rgba(94, 234, 212, 0.07), transparent);
      pointer-events: none;
    }}
    .kpi .l {{ color: var(--muted); font-size: 11px; text-transform: uppercase; letter-spacing: .08em; }}
    .kpi .v {{ font-size: 28px; font-weight: 800; margin-top: 6px; }}
    .kpi .v.accent {{ color: var(--accent); }}
    .kpi .v.warn {{ color: var(--warn); }}
    .grid-charts {{
      display: grid; gap: 16px;
      grid-template-columns: 1.35fr 1fr;
    }}
    @media (max-width: 960px) {{ .grid-charts {{ grid-template-columns: 1fr; }} }}
    .panel {{
      background: var(--bg2); border: 1px solid var(--line); border-radius: 18px;
      padding: 18px 18px 8px;
    }}
    .panel h2 {{
      margin: 0 0 14px; font-size: 15px; font-weight: 600; color: var(--muted);
      letter-spacing: .02em;
    }}
    canvas {{ max-height: 320px; }}
    .footer {{ margin-top: 28px; color: var(--muted); font-size: 12px; }}
    .footer a {{ color: var(--accent2); text-decoration: none; }}
    .footer a:hover {{ text-decoration: underline; }}
  </style>
</head>
<body>
  <main class="wrap">
    <header>
      <div>
        <h1>Аналитика</h1>
        <p class="sub">Окно 30 дней: созданные записи, загрузка по специалистам (подтверждённые визиты), смесь статусов.</p>
      </div>
      <nav class="nav" aria-label="Разделы">
        <a href="/?token={html.escape(token)}&view=today">Операции</a>
        <a href="/config?token={html.escape(token)}">YAML</a>
      </nav>
    </header>

    <section class="kpis">
      <div class="kpi"><div class="l">Создано за 30 дней</div><div class="v accent">{stats30.get("total", 0)}</div></div>
      <div class="kpi"><div class="l">Подтверждено</div><div class="v">{stats30.get("confirmed", 0)}</div></div>
      <div class="kpi"><div class="l">Отмены</div><div class="v warn">{stats30.get("cancelled", 0)}</div></div>
      <div class="kpi"><div class="l">Доля отмен</div><div class="v">{cancel_rate:.1f}%</div></div>
      <div class="kpi"><div class="l">Депозиты (успешные, 30 дн.)</div><div class="v accent">{deposit_revenue_rub:,} ₽</div></div>
    </section>

    <div class="grid-charts">
      <div class="panel">
        <h2>Новые записи по дням (по дате создания)</h2>
        <canvas id="cDaily" height="120"></canvas>
      </div>
      <div class="panel">
        <h2>Статусы (созданные за период)</h2>
        <canvas id="cStatus" height="120"></canvas>
      </div>
    </div>
    <div class="panel" style="margin-top:16px">
      <h2>Подтверждённые визиты по специалистам (окно по дате визита)</h2>
      <canvas id="cMaster" height="140"></canvas>
    </div>

    <p class="footer">
      <a href="/?token={html.escape(token)}&view=today">← К дашборду записей</a>
    </p>
  </main>
  <script>
  const CHART = {payload_json};
  const grid = 'rgba(148,163,184,0.12)';
  const font = {{ family: 'system-ui,sans-serif' }};
  Chart.defaults.color = '#9aa7bd';
  Chart.defaults.font = font;

  new Chart(document.getElementById('cDaily'), {{
    type: 'line',
    data: {{
      labels: CHART.daily_labels,
      datasets: [{{
        label: 'Записей',
        data: CHART.daily_vals,
        borderColor: '#5eead4',
        backgroundColor: 'rgba(94,234,212,0.12)',
        fill: true,
        tension: 0.35,
        borderWidth: 2,
        pointRadius: 0,
        pointHoverRadius: 4,
      }}],
    }},
    options: {{
      responsive: true,
      plugins: {{ legend: {{ display: false }} }},
      scales: {{
        x: {{ grid: {{ color: grid }}, ticks: {{ maxRotation: 45, minRotation: 0 }} }},
        y: {{ beginAtZero: true, grid: {{ color: grid }} }},
      }},
    }},
  }});

  new Chart(document.getElementById('cStatus'), {{
    type: 'doughnut',
    data: {{
      labels: CHART.status_labels,
      datasets: [{{
        data: CHART.status_vals,
        backgroundColor: ['#34d399','#fbbf24','#60a5fa','#f87171','#a78bfa'],
        borderWidth: 0,
      }}],
    }},
    options: {{
      plugins: {{ legend: {{ position: 'bottom' }} }},
      cutout: '58%',
    }},
  }});

  new Chart(document.getElementById('cMaster'), {{
    type: 'bar',
    data: {{
      labels: CHART.master_labels,
      datasets: [{{
        label: 'Визитов',
        data: CHART.master_vals,
        backgroundColor: 'rgba(129,140,248,0.55)',
        borderRadius: 8,
      }}],
    }},
    options: {{
      indexAxis: 'y',
      plugins: {{ legend: {{ display: false }} }},
      scales: {{
        x: {{ beginAtZero: true, grid: {{ color: grid }} }},
        y: {{ grid: {{ display: false }} }},
      }},
    }},
  }});
  </script>
</body>
</html>"""


async def analytics_page_handler(request: web.Request) -> web.Response:
    if not _is_authorized(request):
        return web.Response(text="Unauthorized", status=401)
    token = request.query.get("token", "")
    daily = await get_daily_booking_counts(30)
    by_master = await get_booking_counts_by_master(30, "confirmed")
    status_mix = await get_status_counts_recent(30)
    stats30 = await get_booking_stats(days=30)
    rev_k = await get_deposit_revenue_kopeks_last_days(30)
    rev_rub = int(rev_k // 100)
    page = _render_analytics_page(
        token, daily, by_master, status_mix, stats30, deposit_revenue_rub=rev_rub
    )
    return web.Response(text=page, content_type="text/html")


async def api_admin_booking_cancel(request: web.Request) -> web.Response:
    if not _is_authorized(request):
        return web.Response(status=401)
    try:
        bid = int(request.match_info["id"])
    except (KeyError, ValueError):
        return web.json_response({"ok": False, "error": "Некорректный id"}, status=400)
    booking = await get_booking(bid)
    if not booking or booking.get("status") != "confirmed":
        return web.json_response(
            {"ok": False, "error": "Запись не найдена или уже не активна"},
            status=400,
        )
    ok = await cancel_client_booking(bid)
    if ok:
        await try_refund_deposit_on_cancel(bid)
        from bot.handlers.admin import notify_booking_cancelled

        await notify_booking_cancelled(bid)
    return web.json_response({"ok": ok})


async def api_admin_booking_reschedule(request: web.Request) -> web.Response:
    if not _is_authorized(request):
        return web.Response(status=401)
    try:
        bid = int(request.match_info["id"])
    except (KeyError, ValueError):
        return web.json_response({"ok": False, "error": "Некорректный id"}, status=400)
    booking = await get_booking(bid)
    if not booking or booking.get("status") != "confirmed":
        return web.json_response(
            {"ok": False, "error": "Запись не найдена или уже не активна"},
            status=400,
        )
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "Нужен JSON"}, status=400)
    nd = str(body.get("booking_date", "")).strip()
    nt = str(body.get("booking_time", "")).strip()
    if not nd or not nt:
        return web.json_response({"ok": False, "error": "Укажите дату и время"}, status=400)
    old_date = str(booking["booking_date"])
    old_time = str(booking["booking_time"])
    try:
        ok = await reschedule_client_booking(bid, nd, nt)
    except SlotUnavailableError as e:
        return web.json_response({"ok": False, "error": str(e)}, status=400)
    if ok:
        from bot.handlers.admin import notify_booking_rescheduled

        await notify_booking_rescheduled(bid, old_date, old_time, nd, nt)
    return web.json_response({"ok": ok})


async def yookassa_webhook_handler(request: web.Request) -> web.Response:
    if not yookassa_configured():
        return web.json_response({"ok": False, "error": "YooKassa not configured"}, status=503)
    try:
        payload = await request.json()
    except Exception:
        return web.Response(status=400)
    try:
        ok = await apply_yookassa_webhook_payload(payload)
    except Exception:
        logger.exception("YooKassa webhook failed")
        return web.json_response({"ok": False}, status=500)
    return web.json_response({"ok": ok})


def _render_config_editor_page(token: str) -> str:
    cfg_path = get_config_path()
    return f"""<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <meta name="robots" content="noindex,nofollow" />
  <title>Конфиг салона</title>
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
      --err: #f87171;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: radial-gradient(1200px 500px at 15% -20%, #243044 0%, var(--bg) 55%);
      color: var(--text);
      font: 14px/1.45 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }}
    .wrap {{ max-width: 960px; margin: 28px auto; padding: 0 16px; }}
    .head {{ display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 12px; margin-bottom: 14px; }}
    h1 {{ margin: 0; font-size: 22px; }}
    .path {{ color: var(--muted); font-size: 12px; word-break: break-all; }}
    .toolbar {{ display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 10px; align-items: center; }}
    button, .link-btn {{
      font: inherit; cursor: pointer; border-radius: 10px; padding: 9px 14px;
      border: 1px solid var(--line); background: #273247; color: var(--text);
    }}
    button.primary {{ background: #30425f; border-color: #3d5270; }}
    button:disabled {{ opacity: 0.5; cursor: not-allowed; }}
    a {{ color: var(--accent-2); text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    textarea {{
      width: 100%; min-height: 62vh; padding: 14px; font-family: ui-monospace, "Cascadia Code", Consolas, monospace;
      font-size: 13px; line-height: 1.45; background: #101722; color: #e2e8f0;
      border: 1px solid var(--line); border-radius: 12px; resize: vertical;
    }}
    .status {{ margin-top: 10px; font-size: 13px; min-height: 1.2em; }}
    .status.ok {{ color: var(--accent); }}
    .status.err {{ color: var(--err); white-space: pre-wrap; }}
    .hint {{ color: var(--muted); font-size: 12px; margin: 10px 0 0; }}
  </style>
</head>
<body>
  <main class="wrap">
    <header class="head">
      <h1>Конфиг салона</h1>
      <div>
        <a href="/?token={html.escape(token)}">Дашборд</a>
        · <a href="/analytics?token={html.escape(token)}">Аналитика</a>
      </div>
    </header>
    <p class="path">{html.escape(str(cfg_path))}</p>
    <div class="toolbar">
      <button type="button" class="primary" id="btnSave">Сохранить</button>
      <button type="button" id="btnReload">Перечитать с диска</button>
    </div>
    <textarea id="yaml" spellcheck="false" aria-label="YAML конфигурации"></textarea>
    <p class="status" id="st" role="status"></p>
    <p class="hint">После сохранения бот подхватывает конфиг без перезапуска. Проверьте YAML на ошибки — при невалидных данных сохранение будет отклонено.</p>
  </main>
  <script>
  const TOKEN = {json.dumps(token)};
  const st = document.getElementById('st');
  const ta = document.getElementById('yaml');
  function setStatus(text, ok) {{
    st.textContent = text || '';
    st.className = 'status ' + (ok === true ? 'ok' : ok === false ? 'err' : '');
  }}
  async function loadYaml() {{
    setStatus('Загрузка…', null);
    const r = await fetch('/api/v1/admin/config?token=' + encodeURIComponent(TOKEN));
    const d = await r.json().catch(() => ({{}}));
    if (!r.ok || !d.ok) {{ setStatus(d.error || 'Ошибка загрузки', false); return; }}
    ta.value = d.yaml || '';
    setStatus('Загружено.', true);
  }}
  async function saveYaml() {{
    setStatus('Сохранение…', null);
    const r = await fetch('/api/v1/admin/config?token=' + encodeURIComponent(TOKEN), {{
      method: 'PUT',
      headers: {{ 'Content-Type': 'application/json' }},
      body: JSON.stringify({{ yaml: ta.value }})
    }});
    const d = await r.json().catch(() => ({{}}));
    if (!r.ok || !d.ok) {{
      const msg = typeof d.error === 'string' ? d.error : JSON.stringify(d.error || d, null, 2);
      setStatus(msg, false);
      return;
    }}
    setStatus('Сохранено. Конфиг применён в памяти.', true);
  }}
  document.getElementById('btnSave').addEventListener('click', saveYaml);
  document.getElementById('btnReload').addEventListener('click', loadYaml);
  loadYaml();
  </script>
</body>
</html>"""


async def config_editor_handler(request: web.Request) -> web.Response:
    if not _is_authorized(request):
        return web.Response(text="Unauthorized", status=401)
    token = request.query.get("token", "")
    try:
        page = _render_config_editor_page(token)
    except RuntimeError:
        return web.Response(text="Config not initialized", status=503)
    return web.Response(text=page, content_type="text/html")


async def api_admin_config_get(request: web.Request) -> web.Response:
    if not _is_authorized(request):
        return web.json_response({"ok": False, "error": "Unauthorized"}, status=401)
    try:
        path = get_config_path()
        text = path.read_text(encoding="utf-8")
    except Exception as e:
        logger.exception("admin config read failed")
        return web.json_response({"ok": False, "error": str(e)}, status=500)
    return web.json_response({"ok": True, "yaml": text, "path": str(path)})


async def api_admin_config_put(request: web.Request) -> web.Response:
    if not _is_authorized(request):
        return web.json_response({"ok": False, "error": "Unauthorized"}, status=401)
    try:
        payload = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "Ожидается JSON"}, status=400)
    raw_yaml = payload.get("yaml") if isinstance(payload, dict) else None
    if not isinstance(raw_yaml, str):
        return web.json_response({"ok": False, "error": "Нужно поле yaml: строка"}, status=400)
    try:
        apply_salon_yaml(raw_yaml)
    except yaml.YAMLError as e:
        return web.json_response({"ok": False, "error": f"Синтаксис YAML: {e}"}, status=400)
    except ValueError as e:
        return web.json_response({"ok": False, "error": str(e)}, status=400)
    except ValidationError as e:
        return web.json_response({"ok": False, "error": e.errors()}, status=400)
    except Exception as e:
        logger.exception("apply_salon_yaml failed")
        return web.json_response({"ok": False, "error": str(e)}, status=500)
    return web.json_response({"ok": True})


async def dashboard_handler(request: web.Request) -> web.Response:
    if not _is_authorized(request):
        return web.Response(text="Unauthorized", status=401)

    today = today_tz().isoformat()
    tomorrow = (today_tz() + timedelta(days=1)).isoformat()
    week_start = today_tz()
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
        "locations": [{"id": loc.id, "name": loc.name} for loc in cfg.locations],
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
        "staff": [
            {"id": m.id, "name": m.name, "location_id": m.location_id}
            for m in cfg.get_staff()
        ],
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
    <div class="row" id="locRow" style="display:none">
      <div style="grid-column:1/-1">
        <label>Точка</label>
        <select id="locationId"></select>
      </div>
    </div>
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
const locRow = document.getElementById('locRow');
const locSelect = document.getElementById('locationId');
function effectiveLocationId() {{
  if (!META.locations || META.locations.length === 0) return '';
  if (META.locations.length === 1) return META.locations[0].id;
  return locSelect && locSelect.value ? locSelect.value : '';
}}
function fillStaff() {{
  staffSelect.innerHTML = '';
  const lid = effectiveLocationId();
  const multi = META.locations && META.locations.length > 1;
  for (const m of META.staff) {{
    if (multi && m.location_id && m.location_id !== lid) continue;
    const o = document.createElement('option');
    o.value = m.id; o.textContent = m.name; staffSelect.appendChild(o);
  }}
}}
function setMsg(text, ok=false) {{ msg.className = 'msg ' + (ok ? 'ok':'err'); msg.textContent = text; }}
for (const s of META.services) {{
  const o = document.createElement('option');
  o.value = s.id; o.textContent = `${{s.name}} - ${{s.price}} ₽ (${{s.duration_min}} мин)`; serviceSelect.appendChild(o);
}}
if (META.locations && META.locations.length > 1) {{
  locRow.style.display = 'grid';
  for (const L of META.locations) {{
    const o = document.createElement('option');
    o.value = L.id; o.textContent = L.name; locSelect.appendChild(o);
  }}
  locSelect.addEventListener('change', fillStaff);
}}
fillStaff();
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
    location_id: effectiveLocationId(),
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

    location_id = str(payload.get("location_id") or "").strip()
    cfg = get_config()
    masters_ok = cfg.get_masters_for_service_at_location(service_id, location_id or None)
    if not any(m.id == master_id for m in masters_ok):
        return web.json_response(
            {"ok": False, "error": "Специалист недоступен для выбранной точки или услуги."},
            status=400,
        )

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
            location_id=location_id,
        )
        return web.json_response({"ok": True, "booking_id": booking_id})
    except SlotUnavailableError:
        return web.json_response({"ok": False, "error": "Selected slot is unavailable"}, status=409)
    except Exception:
        logger.exception("API create booking failed")
        return web.json_response({"ok": False, "error": "Internal error"}, status=500)


async def health_handler(_: web.Request) -> web.Response:
    return web.json_response({"ok": True})


async def health_deep_handler(_: web.Request) -> web.Response:
    """Telegram getMe + опционально AI models.list.503 если критичная проверка не прошла."""
    ok, body = await build_deep_health_body()
    return web.json_response(body, status=200 if ok else 503)


def _demo_chat_cors_headers() -> dict[str, str]:
    origin = settings.demo_chat_cors_origin.strip() or "*"
    return {
        "Access-Control-Allow-Origin": origin,
        "Access-Control-Allow-Methods": "POST, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type, X-Demo-Chat-Token",
        "Access-Control-Max-Age": "86400",
    }


def _demo_chat_rate_ok(ip: str) -> bool:
    now = time.time()
    window = _DEMO_CHAT_WINDOW_SEC
    limit = _DEMO_CHAT_MAX_PER_WINDOW
    times = _demo_chat_rate.setdefault(ip, [])
    times[:] = [t for t in times if now - t < window]
    if len(times) >= limit:
        return False
    times.append(now)
    return True


def _client_ip(request: web.Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip() or request.remote or "unknown"
    return request.remote or "unknown"


async def demo_chat_options_handler(_: web.Request) -> web.Response:
    return web.Response(status=204, headers=_demo_chat_cors_headers())


async def demo_chat_post_handler(request: web.Request) -> web.Response:
    headers = _demo_chat_cors_headers()
    secret = settings.demo_chat_secret.strip()
    if not secret:
        return web.json_response(
            {"ok": False, "error": "Демо-чат не настроен на сервере"},
            status=503,
            headers=headers,
        )
    token = request.headers.get("X-Demo-Chat-Token", "").strip()
    if token != secret:
        return web.json_response({"ok": False, "error": "Неверный токен"}, status=401, headers=headers)

    ip = _client_ip(request)
    if not _demo_chat_skip_ip_rate_limit() and not _demo_chat_rate_ok(ip):
        return web.json_response(
            {"ok": False, "error": "Слишком много запросов. Попробуйте позже."},
            status=429,
            headers=headers,
        )

    try:
        payload = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "Некорректный JSON"}, status=400, headers=headers)

    messages = payload.get("messages")
    if not isinstance(messages, list):
        return web.json_response({"ok": False, "error": "Ожидается messages: []"}, status=400, headers=headers)

    try:
        reply = await run_demo_chat(messages)
    except UnicodeEncodeError as e:
        # UnicodeEncodeError subclasses ValueError — must not hit the generic ValueError branch
        # or the client sees raw "'ascii' codec can't encode…" (e.g. non-ASCII OpenRouter headers).
        logger.warning("Demo chat encoding error (API/headers): %s", e)
        return web.json_response(
            {
                "ok": False,
                "error": (
                    "Ошибка кодировки при запросе к API ИИ. "
                    "Для OpenRouter укажите OPENROUTER_HTTP_REFERER и OPENROUTER_APP_TITLE латиницей в .env."
                ),
            },
            status=502,
            headers=headers,
        )
    except ValueError as e:
        return web.json_response({"ok": False, "error": str(e)}, status=400, headers=headers)
    except RuntimeError as e:
        logger.warning("Demo chat unavailable: %s", e)
        return web.json_response(
            {"ok": False, "error": "ИИ временно недоступен. Проверьте ключ API."},
            status=503,
            headers=headers,
        )
    except (AuthenticationError, PermissionDeniedError) as e:
        logger.warning("Demo chat API key rejected: %s", e)
        return web.json_response(
            {
                "ok": False,
                "error": "Ключ API отклонён (401/403). Проверьте OPENAI_API_KEY (OpenRouter / Groq / AI Studio).",
            },
            status=502,
            headers=headers,
        )
    except RateLimitError as e:
        _log_demo_chat_provider_rate_limit(e)
        return web.json_response(
            {"ok": False, "error": "Слишком много запросов к API ИИ. Подождите минуту."},
            status=429,
            headers=headers,
        )
    except APIConnectionError as e:
        logger.warning("Demo chat connection failed: %s", e)
        return web.json_response(
            {"ok": False, "error": "Не удалось подключиться к API ИИ. Проверьте сеть и OPENAI_BASE_URL."},
            status=502,
            headers=headers,
        )
    except BadRequestError as e:
        logger.warning("Demo chat BadRequest: %s | body=%s", e, getattr(e, "body", None))
        err_obj = e.body if isinstance(e.body, dict) else {}
        nested = err_obj.get("error") if isinstance(err_obj.get("error"), dict) else {}
        code = nested.get("code") or err_obj.get("code")
        if code == "context_length_exceeded":
            return web.json_response(
                {
                    "ok": False,
                    "error": (
                        "Слишком длинный промпт для этой модели (демо шлёт большую базу знаний). "
                        "В .env задайте OPENAI_MODEL с большим контекстом, например llama-3.3-70b-versatile, "
                        "или сократите файл базы знаний лендинга."
                    ),
                },
                status=502,
                headers=headers,
            )
        return web.json_response(
            {
                "ok": False,
                "error": "Запрос к API ИИ отклонён (400). Проверьте модель и размер сообщения.",
            },
            status=502,
            headers=headers,
        )
    except APIError as e:
        logger.warning("Demo chat API error: %s | body=%s", e, getattr(e, "body", None))
        return web.json_response(
            {"ok": False, "error": "Ошибка провайдера ИИ. Проверьте модель (OPENAI_MODEL) и ключ."},
            status=502,
            headers=headers,
        )
    except ImportError as e:
        logger.warning("Demo chat import failed: %s", e)
        return web.json_response(
            {
                "ok": False,
                "error": (
                    "Не установлен пакет для режима Anthropic. На сервере: "
                    "pip install -r requirements.txt и перезапуск бота."
                ),
            },
            status=503,
            headers=headers,
        )
    except Exception as e:
        # Anthropic SDK (прокси /v1/messages) — не подкласс openai.APIError
        if AnthropicSDKError is not None and isinstance(e, AnthropicSDKError):
            logger.warning("Demo chat Anthropic API: %s", e)
            return web.json_response(
                {
                    "ok": False,
                    "error": (
                        "Ошибка API Anthropic (прокси). Проверьте OPENAI_API_KEY, OPENAI_BASE_URL, "
                        "AI_API_STYLE=anthropic и доступность хоста."
                    ),
                },
                status=502,
                headers=headers,
            )
        _mod = getattr(type(e), "__module__", "") or ""
        if _mod.startswith("anthropic"):
            logger.warning("Demo chat anthropic.* error: %s: %s", type(e).__name__, e)
            return web.json_response(
                {
                    "ok": False,
                    "error": (
                        "Ошибка Anthropic/прокси. Проверьте ключ, модель и URL; детали в логах сервера."
                    ),
                },
                status=502,
                headers=headers,
            )
        if _mod.startswith(("httpx", "httpcore")):
            logger.warning("Demo chat HTTP transport: %s: %s", type(e).__name__, e)
            return web.json_response(
                {
                    "ok": False,
                    "error": (
                        "Сеть до API ИИ: таймаут, TLS или недоступен хост из OPENAI_BASE_URL. "
                        "Проверьте firewall на VPS и доступность прокси."
                    ),
                },
                status=502,
                headers=headers,
            )
        if isinstance(e, ConnectionError):
            logger.warning("Demo chat connection: %s", e)
            return web.json_response(
                {
                    "ok": False,
                    "error": "Нет соединения с API ИИ с сервера бота. Проверьте сеть и URL прокси.",
                },
                status=502,
                headers=headers,
            )
        logger.exception("Demo chat failed")
        return web.json_response({"ok": False, "error": "Внутренняя ошибка"}, status=500, headers=headers)

    return web.json_response({"ok": True, "reply": reply}, headers=headers)


def create_dashboard_app(
    *,
    admin_enabled: bool | None = None,
    self_booking_enabled: bool | None = None,
    demo_chat_enabled: bool | None = None,
) -> web.Application:
    """Build aiohttp app with dashboard / self-book / demo-chat routes.

    When a flag is ``None``, it is derived from the corresponding ``settings`` token
    (non-empty = enabled). Used by tests with explicit flags without touching ``.env``.
    """
    if admin_enabled is None:
        admin_enabled = bool(settings.admin_dashboard_token.strip())
    if self_booking_enabled is None:
        self_booking_enabled = bool(settings.self_booking_token.strip())
    if demo_chat_enabled is None:
        demo_chat_enabled = bool(settings.demo_chat_secret.strip())

    app = web.Application()
    if admin_enabled:
        app.router.add_get("/", dashboard_handler)
        app.router.add_get("/analytics", analytics_page_handler)
        app.router.add_get("/config", config_editor_handler)
        app.router.add_get("/api/v1/admin/config", api_admin_config_get)
        app.router.add_put("/api/v1/admin/config", api_admin_config_put)
        app.router.add_post(
            "/api/v1/admin/bookings/{id}/cancel", api_admin_booking_cancel
        )
        app.router.add_post(
            "/api/v1/admin/bookings/{id}/reschedule", api_admin_booking_reschedule
        )
    app.router.add_post("/api/v1/payments/yookassa", yookassa_webhook_handler)
    if self_booking_enabled:
        app.router.add_get("/self-book", self_book_form_handler)
        app.router.add_get("/api/v1/meta", api_meta_handler)
        app.router.add_get("/api/v1/slots", api_slots_handler)
        app.router.add_post("/api/v1/bookings", api_create_booking_handler)
    if demo_chat_enabled:
        app.router.add_route("OPTIONS", "/api/v1/demo-chat", demo_chat_options_handler)
        app.router.add_post("/api/v1/demo-chat", demo_chat_post_handler)
    app.router.add_get("/health", health_handler)
    app.router.add_get("/health/deep", health_deep_handler)
    return app


async def start_dashboard_server() -> tuple[web.AppRunner, web.TCPSite] | None:
    """Start dashboard/self-book/demo-chat server if any feature is configured."""
    admin_enabled = bool(settings.admin_dashboard_token.strip())
    self_booking_enabled = bool(settings.self_booking_token.strip())
    demo_chat_enabled = bool(settings.demo_chat_secret.strip())
    if not admin_enabled and not self_booking_enabled and not demo_chat_enabled:
        logger.info(
            "Web server disabled (set ADMIN_DASHBOARD_TOKEN, SELF_BOOKING_TOKEN, or DEMO_CHAT_SECRET)"
        )
        return None

    app = create_dashboard_app(
        admin_enabled=admin_enabled,
        self_booking_enabled=self_booking_enabled,
        demo_chat_enabled=demo_chat_enabled,
    )

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(
        runner,
        host=settings.admin_dashboard_host,
        port=settings.admin_dashboard_port,
    )
    await site.start()
    logger.info(
        "Web server running on http://%s:%d (dashboard=%s, self-booking=%s, demo-chat=%s)",
        settings.admin_dashboard_host,
        settings.admin_dashboard_port,
        "on" if admin_enabled else "off",
        "on" if self_booking_enabled else "off",
        "on" if demo_chat_enabled else "off",
    )
    return runner, site
