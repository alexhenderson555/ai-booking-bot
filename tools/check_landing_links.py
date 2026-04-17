#!/usr/bin/env python3
"""Проверяет, что локальные ссылки в landing/*.html указыва на существующие файлы.

Запуск из корня репозитория: python tools/check_landing_links.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANDING = ROOT / "landing"

# href="foo.html" или href="path/foo.css"
_HREF_RE = re.compile(r"""href=["'](?!https?://|#|mailto:|tel:)([^"'#?]+)""", re.I)


def main() -> int:
    if not LANDING.is_dir():
        print("landing/ not found", file=sys.stderr)
        return 1

    html_files = sorted(LANDING.glob("*.html"))
    errors: list[str] = []

    for html_path in html_files:
        text = html_path.read_text(encoding="utf-8")
        for m in _HREF_RE.finditer(text):
            rel = m.group(1).strip()
            if not rel or rel.startswith("data:"):
                continue
            # Absolute site-root paths (e.g. "/", "/audit/") refer to the
            # deployed site layout, not a local file in the repo.
            if rel.startswith("/"):
                continue
            target = (html_path.parent / rel).resolve()
            try:
                target.relative_to(ROOT)
            except ValueError:
                errors.append(f"{html_path.name}: path escapes repo — {rel}")
                continue
            if not target.is_file():
                errors.append(f"{html_path.name}: missing file for href={rel!r} (expected {target.relative_to(ROOT)})")

    if errors:
        print("Landing link check FAILED:\n", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1

    print(f"OK: {len(html_files)} HTML file(s), local href targets exist.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
