#!/usr/bin/env python3
"""
Заменяет устаревшие блоки Nginx (только /health и /api/v1/demo-chat) на один location / → aiohttp.
Для серверов, где Certbot уже настроил listen 443 — нельзя перезаписать весь файл шаблоном только с :80.

Запуск: python3 patch_nginx_full_proxy.py /etc/nginx/sites-available/ai-booking-api
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

LOCATION_BLOCK = """    location / {
        proxy_pass http://127.0.0.1:8787;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        client_max_body_size 2m;
    }
"""

# Не использовать \s* после последней } — иначе съедается отступ перед следующей директивой (listen ssl).
_LEGACY_PAIR = re.compile(
    r"\s*location /health \{[^}]*\}\s*\n"
    r"\s*location /api/v1/demo-chat \{[^}]*\}(\s*\n)",
    re.DOTALL,
)
_LEGACY_HEALTH = re.compile(r"\s*location /health \{[^}]*\}(\s*\n)", re.DOTALL)
_LEGACY_DEMO = re.compile(r"\s*location /api/v1/demo-chat \{[^}]*\}(\s*\n)", re.DOTALL)


def patch_content(text: str) -> tuple[str, bool]:
    if "proxy_pass http://127.0.0.1:8787" not in text:
        return text, False

    has_legacy = "location /health" in text or "location /api/v1/demo-chat" in text
    has_full = "location / {" in text and "client_max_body_size 2m" in text

    if not has_legacy:
        if has_full:
            print("OK: already using full location / proxy")
        else:
            print("WARN: unexpected nginx (no legacy locations, no full block)", file=sys.stderr)
        return text, False

    t = text
    if _LEGACY_PAIR.search(t):
        t = _LEGACY_PAIR.sub("\n" + LOCATION_BLOCK + r"\1", t, count=1)
        return t, True

    if "location /health" in t:
        t = _LEGACY_HEALTH.sub("\n" + LOCATION_BLOCK + r"\1", t, count=1)
    while "location /api/v1/demo-chat" in t:
        t2 = _LEGACY_DEMO.sub("\n", t, count=1)
        if t2 == t:
            break
        t = t2

    return t, t != text


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: patch_nginx_full_proxy.py /path/to/nginx-site.conf", file=sys.stderr)
        return 1
    path = Path(sys.argv[1])
    if not path.is_file():
        print(f"ERROR: not a file: {path}", file=sys.stderr)
        return 1
    raw = path.read_text(encoding="utf-8")
    new, changed = patch_content(raw)
    if not changed:
        if "location /health" in raw or "location /api/v1/demo-chat" in raw:
            print("ERROR: could not patch legacy locations automatically", file=sys.stderr)
            return 1
        return 0
    path.write_text(new, encoding="utf-8", newline="\n")
    print(f"OK: wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
