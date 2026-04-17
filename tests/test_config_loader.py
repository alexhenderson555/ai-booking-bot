"""Tests for YAML config parsing, validation, and atomic apply."""

from __future__ import annotations

import pytest
import yaml
from pydantic import ValidationError

from bot.utils.config_loader import (
    apply_salon_yaml,
    get_config,
    get_config_path,
    load_config,
    parse_salon_dict,
    reload_config_from_disk,
)
from tests.conftest import MINIMAL_SALON_YAML


def test_parse_salon_dict_staff_alias():
    raw = {
        "business": {
            "name": "X",
            "working_hours": {d: "10:00-19:00" for d in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]},
        },
        "masters": [
            {
                "id": "a",
                "name": "A",
                "specializations": ["Hair"],
                "schedule": {d: "10:00-19:00" for d in ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]},
            }
        ],
        "services": [
            {"id": "s", "name": "S", "duration_min": 30, "price": 500, "category": "Hair"},
        ],
    }
    cfg = parse_salon_dict(raw)
    assert cfg.business.name == "X"
    assert len(cfg.get_staff()) == 1
    assert cfg.get_staff()[0].id == "a"


def test_load_config_rejects_non_mapping(tmp_path):
    p = tmp_path / "bad.yaml"
    p.write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError, match="mapping"):
        load_config(p)


def test_apply_and_reload_roundtrip(init_minimal_config):
    path = init_minimal_config
    assert get_config().business.name == "Test Salon"
    assert get_config_path() == path

    new_yaml = MINIMAL_SALON_YAML.replace("Test Salon", "Renamed Salon").strip() + "\n"
    apply_salon_yaml(new_yaml)
    assert get_config().business.name == "Renamed Salon"
    assert path.read_text(encoding="utf-8") == new_yaml

    reload_config_from_disk()
    assert get_config().business.name == "Renamed Salon"


def test_apply_salon_yaml_rejects_invalid_pydantic(init_minimal_config):
    with pytest.raises(ValidationError):
        apply_salon_yaml("business: {}")


def test_apply_salon_yaml_rejects_bad_yaml(init_minimal_config):
    with pytest.raises(yaml.YAMLError):
        apply_salon_yaml("business: [\n  unclosed")


# ── Extended config tests ────────────────────────────────────────────────────


def test_get_service_by_id(init_minimal_config):
    cfg = get_config()
    assert cfg.get_service_by_id("s1") is not None
    assert cfg.get_service_by_id("s1").name == "Стрижка"
    assert cfg.get_service_by_id("nonexistent") is None


def test_get_master_by_id(init_minimal_config):
    cfg = get_config()
    assert cfg.get_master_by_id("m1") is not None
    assert cfg.get_master_by_id("m1").name == "Master One"
    assert cfg.get_master_by_id("nonexistent") is None


def test_get_categories(init_minimal_config):
    cfg = get_config()
    cats = cfg.get_categories()
    assert cats == ["Hair"]


def test_get_services_by_category(init_minimal_config):
    cfg = get_config()
    svcs = cfg.get_services_by_category("Hair")
    assert len(svcs) == 1
    assert svcs[0].id == "s1"
    assert cfg.get_services_by_category("Nonexistent") == []


def test_get_masters_for_service(init_minimal_config):
    cfg = get_config()
    masters = cfg.get_masters_for_service("s1")
    assert len(masters) == 1
    assert masters[0].id == "m1"
    assert cfg.get_masters_for_service("nonexistent") == []


def test_has_multiple_locations_false(init_minimal_config):
    cfg = get_config()
    assert cfg.has_multiple_locations() is False


def test_resolve_location_address_fallback(init_minimal_config):
    cfg = get_config()
    # No locations configured, should return empty (business address is empty in minimal config)
    result = cfg.resolve_location_address(None)
    assert isinstance(result, str)


def test_branding_defaults(init_minimal_config):
    cfg = get_config()
    assert cfg.branding.btn_book == "📋 Записаться"
    assert cfg.branding.btn_prices == "💰 Прайс-лист"


def test_format_price_list(init_minimal_config):
    cfg = get_config()
    text = cfg.format_price_list()
    assert "Стрижка" in text
    assert "1500₽" in text


def test_parse_with_locations():
    raw = {
        "business": {
            "name": "Multi",
            "working_hours": {"mon": "09:00-18:00"},
        },
        "staff": [
            {"id": "a", "name": "A", "specializations": ["X"], "schedule": {"mon": "09:00-18:00"}},
            {"id": "b", "name": "B", "specializations": ["X"], "schedule": {"mon": "09:00-18:00"}, "location_id": "west"},
        ],
        "services": [
            {"id": "s", "name": "S", "duration_min": 30, "price": 100, "category": "X"},
        ],
        "locations": [
            {"id": "west", "name": "West", "address": "West St 1"},
            {"id": "east", "name": "East", "address": "East St 2"},
        ],
    }
    cfg = parse_salon_dict(raw)
    assert cfg.has_multiple_locations() is True
    assert cfg.resolve_location_address("west") == "West St 1"
    # Master B is only at west, A is everywhere
    masters = cfg.get_masters_for_service_at_location("s", "west")
    ids = [m.id for m in masters]
    assert "a" in ids  # no location_id = available everywhere
    assert "b" in ids  # location_id matches
