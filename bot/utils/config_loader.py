"""YAML configuration loader with Pydantic validation."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import yaml
from pydantic import BaseModel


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
    working_hours: dict[str, Optional[str]]  # day -> "HH:MM-HH:MM" or None


class SalonConfig(BaseModel):
    business: BusinessConfig
    # `staff` is the canonical neutral field.
    # `masters` remains for backward compatibility with existing configs.
    staff: list[MasterConfig] = []
    masters: list[MasterConfig] = []
    services: list[ServiceConfig]
    faq: list[FAQItem] = []
    booking_form: list[BookingFieldConfig] = []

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


def load_config(path: str | Path) -> SalonConfig:
    """Load and validate salon config from a YAML file."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    with open(path, encoding="utf-8") as f:
        raw = yaml.safe_load(f)

    # Compatibility bridge:
    # - old configs use `masters`
    # - new configs can use `staff`
    if "staff" not in raw and "masters" in raw:
        raw["staff"] = raw["masters"]
    if "masters" not in raw and "staff" in raw:
        raw["masters"] = raw["staff"]

    return SalonConfig(**raw)


# Singleton: loaded once at startup and shared across the app.
_config: SalonConfig | None = None


def get_config() -> SalonConfig:
    """Return the cached config. Must call ``load_config`` first."""
    if _config is None:
        raise RuntimeError("Config not loaded. Call load_config() at startup.")
    return _config


def init_config(path: str | Path) -> SalonConfig:
    """Load config and cache it globally."""
    global _config
    _config = load_config(path)
    return _config
