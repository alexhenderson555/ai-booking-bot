"""Telegram message formatting helpers (legacy Markdown mode)."""

from __future__ import annotations

# Order: backslash first, then characters that open formatting in Telegram Markdown v1.
_MD_V1_SPECIAL = ("\\", "_", "*", "`", "[")


def escape_markdown_v1(text: str) -> str:
    """Escape user-controlled text for Telegram Bot API *legacy* Markdown (used by DefaultBotProperties)."""
    if not text:
        return ""
    out = text
    for ch in _MD_V1_SPECIAL:
        out = out.replace(ch, "\\" + ch)
    return out
