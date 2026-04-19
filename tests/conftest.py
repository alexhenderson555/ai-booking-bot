"""Shared fixtures: minimal salon config for tests that need ``init_config``."""

from __future__ import annotations

import pytest

MINIMAL_SALON_YAML = """
business:
  name: Test Salon
  description: Test
  working_hours:
    mon: 09:00-18:00
    tue: 09:00-18:00
    wed: 09:00-18:00
    thu: 09:00-18:00
    fri: 09:00-18:00
    sat: null
    sun: null
staff:
  - id: m1
    name: Master One
    specializations: [Hair]
    schedule:
      mon: 09:00-18:00
      tue: 09:00-18:00
      wed: 09:00-18:00
      thu: 09:00-18:00
      fri: 09:00-18:00
      sat: null
      sun: null
services:
  - id: s1
    name: Стрижка
    duration_min: 60
    price: 1500
    category: Hair
faq: []
booking_form: []
"""


@pytest.fixture
def minimal_salon_path(tmp_path):
    p = tmp_path / "salon.yaml"
    p.write_text(MINIMAL_SALON_YAML.strip(), encoding="utf-8")
    return p


@pytest.fixture
def init_minimal_config(minimal_salon_path):
    """Load minimal YAML into config singleton; reset after test."""
    import bot.utils.config_loader as cl

    cl.init_config(minimal_salon_path)
    yield minimal_salon_path
    cl._config = None  # noqa: SLF001
    cl._config_path = None  # noqa: SLF001


@pytest.fixture(autouse=True)
def _reset_slot_cache():
    """Slot cache is a module-level dict — prevent leakage between tests."""
    from bot.services import slot_cache

    slot_cache.clear_all()
    yield
    slot_cache.clear_all()
