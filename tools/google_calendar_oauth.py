"""One-time OAuth 2.0 for Google Calendar (Desktop app client).

Run on a machine with a browser (your PC), from repo root:

  python tools/google_calendar_oauth.py

Requires ``config/credentials.json`` from Google Cloud Console (OAuth client type
**Desktop app**), Calendar API enabled, test user added if app is in Testing.
Writes ``config/token.json`` — do not commit.

Then copy to the VPS (same paths under project root)::

  scp -i ~/.ssh/your_key config/credentials.json config/token.json \\
    root@SERVER:/opt/ai-booking-bot/config/

  ssh root@SERVER 'chown aiobot:aiobot /opt/ai-booking-bot/config/credentials.json \\
    /opt/ai-booking-bot/config/token.json && chmod 600 /opt/ai-booking-bot/config/token.json \\
    /opt/ai-booking-bot/config/credentials.json && systemctl restart ai-booking-bot'

Set in ``.env`` on the server (defaults match if unchanged)::

  GOOGLE_CREDENTIALS_FILE=config/credentials.json
  GOOGLE_CALENDAR_ID=primary

See docs/GOOGLE_CALENDAR_SETUP.md
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CRED = ROOT / "config" / "credentials.json"
TOKEN = ROOT / "config" / "token.json"
SCOPES = ["https://www.googleapis.com/auth/calendar"]


def main() -> None:
    if not CRED.is_file():
        print(f"Missing {CRED} — download Desktop OAuth JSON from GCP, save here.", file=sys.stderr)
        sys.exit(1)

    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow

    creds: Credentials | None = None
    if TOKEN.is_file():
        creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(CRED), SCOPES)
            creds = flow.run_local_server(port=0)
        TOKEN.write_text(creds.to_json(), encoding="utf-8")
        print(f"OK: wrote {TOKEN}")
    else:
        print(f"Token already valid: {TOKEN}")


if __name__ == "__main__":
    main()
