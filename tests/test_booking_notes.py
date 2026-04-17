"""Tests for booking notes JSON helpers."""

from __future__ import annotations

import pytest

from bot.utils.booking_notes import parse_requested_units


@pytest.mark.parametrize(
    "notes,expected",
    [
        (None, 1),
        ("", 1),
        ("   ", 1),
        ("{}", 1),
        ('{"party_size": "3"}', 3),
        ('{"ticket_qty": "10"}', 10),
        ('{"participants": "2"}', 2),
        ('{"party_size": 5}', 5),
        ('{"other": 99}', 1),
        ("not json", 1),
    ],
)
def test_parse_requested_units(notes: str | None, expected: int) -> None:
    assert parse_requested_units(notes) == expected
