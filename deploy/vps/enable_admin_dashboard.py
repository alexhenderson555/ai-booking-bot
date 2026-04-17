#!/usr/bin/env python3
"""Set ADMIN_DASHBOARD_TOKEN on VPS and write bookmark URL for root only.

Run on the server as root:

  sudo python3 /opt/ai-booking-bot/deploy/vps/enable_admin_dashboard.py

After copying the link from /root/dashboard_demo_access.txt, delete that file.
"""
from __future__ import annotations

import grp
import os
import pathlib
import pwd
import re
import secrets

ENV_PATH = pathlib.Path("/opt/ai-booking-bot/.env")
KEY = "ADMIN_DASHBOARD_TOKEN"
HINT = pathlib.Path("/root/dashboard_demo_access.txt")


def _api_base_from_env(text: str) -> str:
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("#") or not s:
            continue
        m = re.match(r"^DEMO_CHAT_API_BASE\s*=\s*(.*)$", s)
        if m:
            v = m.group(1).strip().strip('"').strip("'")
            if v:
                return v.rstrip("/")
    return "https://api.zapiis.ru"


def main() -> None:
    if not ENV_PATH.is_file():
        raise SystemExit(f"missing {ENV_PATH}")

    text = ENV_PATH.read_text(encoding="utf-8", errors="replace")
    base = _api_base_from_env(text)
    tok = secrets.token_urlsafe(48)

    lines = text.splitlines(keepends=True)
    out: list[str] = []
    found = False
    for line in lines:
        raw = line
        s = raw.rstrip("\r\n")
        eol = raw[len(s) :] or "\n"
        if re.match(rf"^{re.escape(KEY)}\s*=", s):
            found = True
            out.append(f"{KEY}={tok}{eol}")
        else:
            out.append(raw)
    if not found:
        if out and not out[-1].endswith("\n"):
            out.append("\n")
        out.append(f"{KEY}={tok}\n")

    ENV_PATH.write_text("".join(out), encoding="utf-8")
    uid = pwd.getpwnam("aiobot").pw_uid
    gid = grp.getgrnam("aiobot").gr_gid
    os.chown(ENV_PATH, uid, gid)
    os.chmod(ENV_PATH, 0o600)

    q = f"?token={tok}"
    HINT.write_text(
        "Dashboard — скопируй ссылки, затем удали этот файл (rm /root/dashboard_demo_access.txt).\n\n"
        f"Главная: {base}/{q}\n"
        f"Конфиг:  {base}/config{q}\n"
        f"Аналитика: {base}/analytics{q}\n",
        encoding="utf-8",
    )
    os.chmod(HINT, 0o600)
    print("OK: ADMIN_DASHBOARD_TOKEN set. Links: /root/dashboard_demo_access.txt")


if __name__ == "__main__":
    main()
