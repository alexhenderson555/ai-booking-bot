"""Текст «связаться с человеком» в зависимости от канала (Telegram / VK / MAX)."""

from __future__ import annotations

from bot.utils.config_loader import SalonConfig


def _normalize_tg_link(raw: str) -> str:
    s = (raw or "").strip()
    if not s:
        return ""
    if s.startswith("http://") or s.startswith("https://"):
        return s
    if s.startswith("t.me/"):
        return "https://" + s
    if s.startswith("@"):
        return "https://t.me/" + s[1:]
    if "/" not in s and " " not in s:
        return "https://t.me/" + s.lstrip("@")
    return s


def format_human_contact_message(
    cfg: SalonConfig, channel: str, *, markdown: bool = True
) -> str:
    """Сообщение для кнопки живого администратора. channel: telegram | vk | max"""
    hc = cfg.human_contact
    b = cfg.business
    ch = (channel or "telegram").strip().lower()

    title = "\U0001f4de *Связь с администратором*" if markdown else "\U0001f4de Связь с администратором"
    lines: list[str] = [title, ""]

    if ch == "telegram":
        link = _normalize_tg_link(hc.telegram)
        if link:
            if markdown:
                lines.append(f"\U0001f4f1 Telegram: [написать]({link})")
            else:
                lines.append(f"\U0001f4f1 Telegram: {link}")
        elif b.phone.strip():
            lines.append(f"\U0001f4de Телефон: {b.phone.strip()}")
        else:
            lines.append("Контакт администратора в Telegram не настроен в конфиге (human_contact.telegram).")
    elif ch == "vk":
        vk = (hc.vk or "").strip()
        if vk:
            if not vk.startswith("http"):
                vk = "https://" + vk.lstrip("/")
            if markdown:
                lines.append(f"\U0001f465 ВКонтакте: [открыть чат или страницу]({vk})")
            else:
                lines.append(f"\U0001f465 ВКонтакте: {vk}")
        elif b.phone.strip():
            lines.append(f"\U0001f4de Телефон: {b.phone.strip()}")
        else:
            lines.append("Ссылка ВКонтакте не настроена (human_contact.vk).")
    elif ch == "max":
        phone = (hc.max_phone or "").strip() or b.phone.strip()
        if phone:
            lines.append(f"\U0001f4f1 Позвоните или напишите в SMS: {phone}")
        else:
            lines.append("Телефон для MAX не настроен (human_contact.max_phone или business.phone).")
    else:
        lines.append(b.phone.strip() or "Контакты уточните у администратора.")

    lines.append("")
    tail = f"\U0001f4cd {b.name} — адрес и режим: кнопка «{cfg.branding.btn_contacts}»."
    lines.append(tail if markdown else tail.replace("*", ""))
    return "\n".join(lines)
