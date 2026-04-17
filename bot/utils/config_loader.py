"""YAML configuration loader with Pydantic validation."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import yaml
from pydantic import BaseModel, Field


class FAQItem(BaseModel):
    q: str
    a: str


class ServiceConfig(BaseModel):
    id: str
    name: str
    duration_min: int
    price: int
    category: str
    slot_capacity: int = 1
    price_modifiers: dict[str, dict[str, float]] = {}


class BookingFieldConfig(BaseModel):
    id: str
    label: str
    type: str = "text"  # text | number | choice
    required: bool = True
    options: list[str] = []


class MasterConfig(BaseModel):
    id: str
    name: str
    specializations: list[str]
    schedule: dict[str, Optional[str]]  # day -> "HH:MM-HH:MM" or None
    # При нескольких филиалах: привязка к `locations[].id`; None — мастер доступен во всех точках
    location_id: Optional[str] = None


class BusinessConfig(BaseModel):
    name: str
    description: str = ""
    address: str = ""
    phone: str = ""
    instagram: str = ""
    staff_label: str = "специалист"
    booking_mode: str = "exclusive"  # exclusive | capacity
    slot_buffer_min: int = 0
    peak_hours: str = ""  # e.g. "18:00-21:00"
    min_duration_peak_min: int = 0
    deposit_required: bool = False
    deposit_amount: int = 0
    # 0 = не возвращать депозит при отмене клиентом/админом; 100 = полный; 50 = половина и т.д.
    deposit_refund_percent_on_cancel: int = Field(default=0, ge=0, le=100)
    # Горизонт записи: на сколько дней вперёд показывать свободные даты
    booking_days_ahead: int = 14
    # Сценарий записи в Telegram: спросить имя для обращения (если нет поля client_name/display_name в booking_form)
    booking_ask_display_name: bool = True
    # Подставить имя из профиля мессенджера без отдельного шага (если не пустое)
    booking_use_messenger_profile_name: bool = True
    working_hours: dict[str, Optional[str]]  # day -> "HH:MM-HH:MM" or None
    # Кастомный текст напоминания (добавляется к стандартному; полезен для ниш: ветеринар, тату и т.д.)
    reminder_text: str = ""


class LocationConfig(BaseModel):
    """Филиал / точка приёма (несколько адресов в одном боте)."""

    id: str
    name: str
    address: str = ""
    phone: str = ""


class BrandingConfig(BaseModel):
    """Тексты главного меню и приветствия (white-label без смены логики обработчиков)."""

    btn_book: str = "📋 Записаться"
    btn_prices: str = "💰 Прайс-лист"
    btn_my_bookings: str = "📅 Мои записи"
    btn_faq: str = "❓ FAQ"
    btn_contacts: str = "📍 Адрес и контакты"
    btn_human: str = "📞 Связаться с администратором"
    welcome_tagline: str = "Я — ваш виртуальный администратор. Могу:"


class HumanContactConfig(BaseModel):
    """Контакты живого администратора по каналам (кнопка «связаться с человеком»)."""

    telegram: str = ""  # @username или https://t.me/...
    vk: str = ""  # ссылка ВКонтакте
    max_phone: str = ""  # телефон для гостей из MAX


class NotificationEventsConfig(BaseModel):
    new_booking: bool = True
    cancellation: bool = True
    reschedule: bool = True


class NotificationsConfig(BaseModel):
    """Доп. чаты Telegram для операционных уведомлений (основной ADMIN_CHAT_ID из .env сохраняется)."""

    extra_telegram_chat_ids: list[int] = Field(default_factory=list)
    events: NotificationEventsConfig = Field(default_factory=NotificationEventsConfig)


class SalonConfig(BaseModel):
    business: BusinessConfig
    # `staff` is the canonical neutral field.
    # `masters` remains for backward compatibility with existing configs.
    staff: list[MasterConfig] = []
    masters: list[MasterConfig] = []
    services: list[ServiceConfig]
    faq: list[FAQItem] = []
    booking_form: list[BookingFieldConfig] = []
    locations: list[LocationConfig] = Field(default_factory=list)
    branding: BrandingConfig = Field(default_factory=BrandingConfig)
    human_contact: HumanContactConfig = Field(default_factory=HumanContactConfig)
    notifications: NotificationsConfig = Field(default_factory=NotificationsConfig)

    def get_staff(self) -> list[MasterConfig]:
        """Return staff list with backward compatibility for old config keys."""
        return self.staff or self.masters

    def get_service_by_id(self, service_id: str) -> Optional[ServiceConfig]:
        """Find a service by its id."""
        for s in self.services:
            if s.id == service_id:
                return s
        return None

    def get_master_by_id(self, master_id: str) -> Optional[MasterConfig]:
        """Find a master by their id."""
        for m in self.get_staff():
            if m.id == master_id:
                return m
        return None

    def has_multiple_locations(self) -> bool:
        return len(self.locations) > 1

    def get_location_by_id(self, location_id: str) -> Optional[LocationConfig]:
        for loc in self.locations:
            if loc.id == location_id:
                return loc
        return None

    def resolve_location_address(self, location_id: str | None) -> str:
        lid = (location_id or "").strip()
        if lid:
            loc = self.get_location_by_id(lid)
            if loc and loc.address.strip():
                return loc.address.strip()
        return (self.business.address or "").strip()

    def resolve_location_phone(self, location_id: str | None) -> str:
        lid = (location_id or "").strip()
        if lid:
            loc = self.get_location_by_id(lid)
            if loc and loc.phone.strip():
                return loc.phone.strip()
        return (self.business.phone or "").strip()

    def get_masters_for_service(self, service_id: str) -> list[MasterConfig]:
        """Return masters who can perform the given service."""
        service = self.get_service_by_id(service_id)
        if not service:
            return []
        return [
            m
            for m in self.get_staff()
            if service.category in m.specializations
        ]

    def get_masters_for_service_at_location(
        self, service_id: str, location_id: str | None
    ) -> list[MasterConfig]:
        """Учитывает филиал: мастер без location_id доступен везде; иначе только в своей точке."""
        masters = self.get_masters_for_service(service_id)
        if not self.has_multiple_locations():
            return masters
        lid = (location_id or "").strip()
        if not lid:
            return masters
        out: list[MasterConfig] = []
        for m in masters:
            if m.location_id is None or (m.location_id or "").strip() == lid:
                out.append(m)
        return out

    def notification_recipient_chat_ids(self) -> list[int]:
        """Уникальные chat_id для операционных уведомлений (env admin + YAML extras)."""
        from bot.settings import settings

        ids: list[int] = []
        main = int(settings.admin_chat_id)
        if main not in ids:
            ids.append(main)
        for x in self.notifications.extra_telegram_chat_ids:
            if isinstance(x, int) and x not in ids:
                ids.append(x)
        return ids

    def get_categories(self) -> list[str]:
        """Return unique service categories preserving order."""
        seen: set[str] = set()
        cats: list[str] = []
        for s in self.services:
            if s.category not in seen:
                seen.add(s.category)
                cats.append(s.category)
        return cats

    def get_services_by_category(self, category: str) -> list[ServiceConfig]:
        """Return services in a given category."""
        return [s for s in self.services if s.category == category]

    def format_price_list(self) -> str:
        """Generate a human-readable price list."""
        lines: list[str] = []
        for cat in self.get_categories():
            lines.append(f"\n📌 *{cat}*")
            for s in self.get_services_by_category(cat):
                lines.append(f"  • {s.name} — {s.price}₽ ({s.duration_min} мин)")
        return "\n".join(lines)

    def format_faq(self) -> str:
        """Generate FAQ text."""
        lines: list[str] = []
        for item in self.faq:
            lines.append(f"❓ *{item.q}*\n{item.a}\n")
        return "\n".join(lines)


def parse_salon_dict(raw: dict) -> SalonConfig:
    """Normalize staff/masters keys and build ``SalonConfig``."""
    data = dict(raw)
    # Compatibility bridge:
    if "staff" not in data and "masters" in data:
        data["staff"] = data["masters"]
    if "masters" not in data and "staff" in data:
        data["masters"] = data["staff"]
    return SalonConfig(**data)


def load_config(path: str | Path) -> SalonConfig:
    """Load and validate salon config from a YAML file."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    with open(path, encoding="utf-8") as f:
        raw = yaml.safe_load(f)
    if raw is None or not isinstance(raw, dict):
        raise ValueError(f"Config must be a YAML mapping: {path}")
    return parse_salon_dict(raw)


# Singleton: loaded once at startup and shared across the app.
_config: SalonConfig | None = None
_config_path: Path | None = None


def get_config() -> SalonConfig:
    """Return the cached config. Must call ``load_config`` first."""
    if _config is None:
        raise RuntimeError("Config not loaded. Call load_config() at startup.")
    return _config


def get_config_path() -> Path:
    """Path to the active salon YAML (set in ``init_config``)."""
    if _config_path is None:
        raise RuntimeError("Config path not set. Call init_config() first.")
    return _config_path


def init_config(path: str | Path) -> SalonConfig:
    """Load config and cache it globally."""
    global _config, _config_path
    _config_path = Path(path)
    _config = load_config(_config_path)
    return _config


def reload_config_from_disk() -> SalonConfig:
    """Re-read YAML from disk and refresh the in-memory singleton."""
    global _config
    p = get_config_path()
    _config = load_config(p)
    return _config


def apply_salon_yaml(raw_yaml: str) -> None:
    """Validate YAML text, atomically write to the config file, update cache.

    Preserves the submitted text (including comments) if validation passes.
    """
    global _config
    parsed = yaml.safe_load(raw_yaml)
    if parsed is None or not isinstance(parsed, dict):
        raise ValueError("Корень файла должен быть YAML-объектом (mapping), не пустым.")
    cfg = parse_salon_dict(parsed)
    p = get_config_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(raw_yaml, encoding="utf-8")
    tmp.replace(p)
    _config = cfg
