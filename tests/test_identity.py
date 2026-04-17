"""Stable cross-channel user id mapping."""

from __future__ import annotations

from bot.identity import stable_internal_id


def test_stable_internal_id_deterministic():
    a = stable_internal_id("vk", "12345")
    b = stable_internal_id("vk", "12345")
    assert a == b
    assert a > 0


def test_stable_internal_id_different_platform():
    assert stable_internal_id("vk", "1") != stable_internal_id("telegram", "1")


def test_stable_internal_id_whitespace_trimmed():
    assert stable_internal_id("  vk  ", "  x  ") == stable_internal_id("vk", "x")
