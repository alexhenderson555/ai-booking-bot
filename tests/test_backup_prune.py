"""Ротация файлов bookings-*.db в data/backups/."""

from __future__ import annotations

import os
import time
from pathlib import Path

from bot.services import backup_service as bs


def test_prune_keeps_newest_only(tmp_path: Path, monkeypatch) -> None:
    d = tmp_path / "backups"
    d.mkdir()
    base = time.time()
    for i, name in enumerate(
        ("bookings-20250101-010101.db", "bookings-20250201-010101.db", "bookings-20250301-010101.db")
    ):
        p = d / name
        p.write_bytes(b"x")
        t = base + float(i)
        os.utime(p, (t, t))

    monkeypatch.setattr(bs.settings, "backup_keep_count", 2)
    bs._prune_old_backups(d)  # noqa: SLF001

    remaining = sorted(p.name for p in d.glob("bookings-*.db"))
    assert remaining == ["bookings-20250201-010101.db", "bookings-20250301-010101.db"]


def test_prune_noop_when_keep_zero(tmp_path: Path, monkeypatch) -> None:
    d = tmp_path / "backups"
    d.mkdir()
    p = d / "bookings-20250101-010101.db"
    p.write_bytes(b"x")
    monkeypatch.setattr(bs.settings, "backup_keep_count", 0)
    bs._prune_old_backups(d)  # noqa: SLF001
    assert p.is_file()
