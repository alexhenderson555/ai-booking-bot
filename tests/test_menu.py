"""Shared keyboard menu structure."""

from __future__ import annotations

import json

import pytest

from bot.keyboards.menu import MAIN_MENU_LABELS, MAIN_MENU_ROWS, vk_main_keyboard_json


def test_main_menu_rows_structure():
    assert len(MAIN_MENU_ROWS) == 3
    assert len(MAIN_MENU_ROWS[-1]) == 2
    assert all(isinstance(r, list) for r in MAIN_MENU_ROWS)


def test_main_menu_labels_matches_rows():
    flat = [x for row in MAIN_MENU_ROWS for x in row]
    assert set(flat) == MAIN_MENU_LABELS
    assert len(MAIN_MENU_LABELS) == len(flat)


def test_vk_keyboard_json_valid():
    pytest.importorskip("vkbottle")
    raw = vk_main_keyboard_json()
    data = json.loads(raw)
    assert isinstance(data, dict)
