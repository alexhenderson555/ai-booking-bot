#!/usr/bin/env python3
"""Собирает zip лендинга для заливки на shared-хостинг (FTP): без секретов, со stub demo-chat."""

from __future__ import annotations

import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LANDING = ROOT / "landing"
OUT_DIR = ROOT / "deploy"
ZIP_NAME = "landing-zapiis.ru.zip"

# Файлы, не нужные на веб-сервере
SKIP_NAMES = {"README.md", "nginx.static.example.conf", ".gitkeep"}

DEMO_CHAT_STUB = """// Статическая выкладка: демо-чат включится после sync с ботом (tools/sync_landing_demo.py).
(function () {})();
"""


def main() -> int:
    if not LANDING.is_dir():
        print("landing/ not found", file=sys.stderr)
        return 1

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    zip_path = OUT_DIR / ZIP_NAME

    files: list[Path] = []
    for p in LANDING.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(LANDING)
        if rel.parts and rel.parts[0] == ".git":
            continue
        if p.name in SKIP_NAMES or p.suffix.lower() == ".md":
            continue
        files.append(p)

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for src in sorted(files, key=lambda x: str(x)):
            rel = src.relative_to(LANDING).as_posix()
            if rel == "demo-chat.local.js":
                data = src.read_text(encoding="utf-8") if src.is_file() else ""
                # После `python tools/sync_landing_demo.py` — кладём реальный API URL + токен в zip
                if "demoChatApi" in data and "demoChatToken" in data:
                    zf.writestr(rel, data)
                else:
                    zf.writestr(rel, DEMO_CHAT_STUB)
            else:
                zf.write(src, rel)

    print("OK:", zip_path)
    print("  Upload zip *contents* to site root (www / public_html). See deploy/REG_RU_UPLOAD.txt")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
