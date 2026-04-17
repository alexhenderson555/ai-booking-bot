#!/usr/bin/env python3
"""Report presence/length of web tokens in .env (no values). Run on VPS."""
from __future__ import annotations

import pathlib
import pwd
import re
import sys

ENV = pathlib.Path("/opt/ai-booking-bot/.env")
KEYS = ("ADMIN_DASHBOARD_TOKEN", "DEMO_CHAT_SECRET", "SELF_BOOKING_TOKEN")
MIN_LEN = 32


def main() -> None:
    if not ENV.is_file():
        print("missing", ENV, file=sys.stderr)
        sys.exit(1)
    st = ENV.stat()
    mode = oct(st.st_mode & 0o777)
    try:
        owner = pwd.getpwuid(st.st_uid).pw_name
    except KeyError:
        owner = str(st.st_uid)
    text = ENV.read_text(encoding="utf-8", errors="replace")
    for k in KEYS:
        m = re.search(rf"^{re.escape(k)}=(.*)$", text, re.MULTILINE)
        if not m:
            print(f"{k}: MISSING")
            continue
        v = m.group(1).strip().strip('"').strip("'")
        if not v:
            print(f"{k}: EMPTY")
        elif len(v) < MIN_LEN:
            print(f"{k}: SHORT (len={len(v)}, need>={MIN_LEN})")
        else:
            print(f"{k}: OK (len={len(v)})")
    print(f".env: mode={mode} owner={owner}")


if __name__ == "__main__":
    main()
