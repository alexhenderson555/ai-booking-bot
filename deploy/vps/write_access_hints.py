#!/usr/bin/env python3
"""Write /root/demo_access_urls.txt from .env (no rotation). Run on VPS as root."""
from __future__ import annotations

import pathlib
import re
import sys

ENV = pathlib.Path("/opt/ai-booking-bot/.env")
OUT = pathlib.Path("/root/demo_access_urls.txt")


def _base(text: str) -> str:
    m = re.search(r"^DEMO_CHAT_API_BASE=(.+)$", text, re.MULTILINE)
    if not m:
        return "https://api.zapiis.ru"
    v = m.group(1).strip().strip('"').strip("'")
    return v.rstrip("/") if v else "https://api.zapiis.ru"


def _tok(text: str, key: str) -> str | None:
    m = re.search(rf"^{re.escape(key)}=(.*)$", text, re.MULTILINE)
    if not m:
        return None
    v = m.group(1).strip().strip('"').strip("'")
    return v if v else None


def main() -> None:
    if not ENV.is_file():
        print("missing", ENV, file=sys.stderr)
        sys.exit(1)
    text = ENV.read_text(encoding="utf-8", errors="replace")
    base = _base(text)
    admin = _tok(text, "ADMIN_DASHBOARD_TOKEN")
    self_t = _tok(text, "SELF_BOOKING_TOKEN")

    if not admin and not self_t:
        print("No ADMIN_DASHBOARD_TOKEN or SELF_BOOKING_TOKEN in .env", file=sys.stderr)
        sys.exit(1)

    lines = [
        "Copy URLs, then: rm /root/demo_access_urls.txt",
        "",
    ]
    if admin:
        q = f"?token={admin}"
        lines += [
            "Dashboard:",
            f"  Main: {base}/{q}",
            f"  Config: {base}/config{q}",
            f"  Analytics: {base}/analytics{q}",
            "",
        ]
    if self_t:
        q = f"?token={self_t}"
        lines += [
            "Self-booking (no trailing slash):",
            f"  Form: {base}/self-book{q}",
            "",
        ]

    OUT.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    OUT.chmod(0o600)
    print("OK:", OUT)


if __name__ == "__main__":
    main()
