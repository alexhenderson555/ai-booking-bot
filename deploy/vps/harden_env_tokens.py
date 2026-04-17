#!/usr/bin/env python3
"""Harden production .env: rotate non-empty web tokens, chmod 600, chown aiobot.

Only updates lines matching ``KEY=value`` (no spaces around ``=``). Empty values are
left unchanged so features stay disabled. Run on the VPS as root:

 sudo python3 /opt/ai-booking-bot/deploy/vps/harden_env_tokens.py

"""
from __future__ import annotations

import grp
import os
import pathlib
import pwd
import re
import secrets

ENV_PATH = pathlib.Path("/opt/ai-booking-bot/.env")
KEYS = frozenset({"ADMIN_DASHBOARD_TOKEN", "DEMO_CHAT_SECRET", "SELF_BOOKING_TOKEN"})


def main() -> None:
    if not ENV_PATH.is_file():
        raise SystemExit(f"missing {ENV_PATH}")

    text = ENV_PATH.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines(keepends=True)
    out: list[str] = []
    rotated: list[str] = []

    for line in lines:
        raw = line
        stripped = raw.rstrip("\r\n")
        eol = raw[len(stripped) :] or "\n"
        if not stripped or stripped.lstrip().startswith("#"):
            out.append(raw)
            continue
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)=(.*)$", stripped)
        if not m:
            out.append(raw)
            continue
        key, val = m.group(1), m.group(2)
        if key not in KEYS:
            out.append(raw)
            continue
        v = val.strip()
        if (v.startswith('"') and v.endswith('"')) or (v.startswith("'") and v.endswith("'")):
            v = v[1:-1]
        if v.strip():
            new_tok = secrets.token_urlsafe(48)
            out.append(f"{key}={new_tok}{eol}")
            rotated.append(key)
        else:
            out.append(raw)

    ENV_PATH.write_text("".join(out), encoding="utf-8")
    uid = pwd.getpwnam("aiobot").pw_uid
    gid = grp.getgrnam("aiobot").gr_gid
    os.chown(ENV_PATH, uid, gid)
    os.chmod(ENV_PATH, 0o600)
    print("rotated:", ", ".join(rotated) if rotated else "(none)")
    print("mode:", oct(ENV_PATH.stat().st_mode & 0o777))


if __name__ == "__main__":
    main()
