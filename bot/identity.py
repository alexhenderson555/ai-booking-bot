"""Стабильное целочисленное id для одного пользователя на канале (VK / MAX / Telegram).

Колонка в БД по историческим причинам называется telegram_id — это внутренний ключ клиента.
"""

from __future__ import annotations

import hashlib


def stable_internal_id(platform: str, external_id: str) -> int:
    """Детерминированное 63-битное положительное число, не пересекающееся с типичными id Telegram."""
    key = f"{platform.strip().lower()}:{external_id.strip()}"
    digest = hashlib.sha256(key.encode("utf-8")).digest()
    n = int.from_bytes(digest[:8], "big") & ((1 << 63) - 1)
    # Смещение от малых id Telegram (редко > 1e10)
    return n if n > 10**12 else n + 10**12
