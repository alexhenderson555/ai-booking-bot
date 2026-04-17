from __future__ import annotations

from pathlib import Path

from bot.utils.config_loader import get_config
from bot.utils.timezone import today_tz


def build_system_prompt() -> str:
    cfg = get_config()
    template_path = Path("config/prompts/system_prompt.txt")
    template = template_path.read_text(encoding="utf-8")

    day_names = {
        "mon": "Пн", "tue": "Вт", "wed": "Ср",
        "thu": "Чт", "fri": "Пт", "sat": "Сб", "sun": "Вс",
    }
    wh_lines = [f"  {label}: {cfg.business.working_hours.get(key) or 'выходной'}"
                for key, label in day_names.items()]

    staff_lines = [f"  - {m.name} (id={m.id}) — {', '.join(m.specializations)}" for m in cfg.get_staff()]

    return template.format(
        business_name=cfg.business.name,
        business_description=cfg.business.description,
        business_address=cfg.business.address,
        business_phone=cfg.business.phone,
        business_instagram=cfg.business.instagram,
        working_hours="\n".join(wh_lines),
        price_list=cfg.format_price_list(),
        masters_info="\n".join(staff_lines),
        faq=cfg.format_faq(),
        today=today_tz().isoformat(),
    )


_INTENT_PROMPT = """Определи намерение пользователя. Ответь ТОЛЬКО JSON:
{{"intent": "<one of: booking, prices, faq, my_bookings, cancel, general>"}}

Правила:
- "booking" — хочет записаться, узнать свободное время, забронировать
- "prices" — спрашивает цены, стоимость, прайс, список услуг, «какие услуги»
- "faq" — вопросы про адрес, время работы, материалы, скидки, парковку и т.д.
- "my_bookings" — хочет посмотреть свои записи
- "cancel" — хочет отменить или перенести запись
- "general" — всё остальное (приветствие, благодарность, нерелевантное)

Сообщение пользователя: {message}"""
