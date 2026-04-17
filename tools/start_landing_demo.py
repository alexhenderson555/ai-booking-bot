"""Один запуск: синк демо → бот (API 8787) → http-сервер лендинга (8080). Ctrl+C — останавливает всё."""

from __future__ import annotations

import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HEALTH = "http://127.0.0.1:8787/health"
LANDING_PORT = 8080


def main() -> None:
    sync = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "sync_landing_demo.py")],
        cwd=ROOT,
        check=False,
    )
    if sync.returncode != 0:
        sys.exit(sync.returncode)

    bot = subprocess.Popen(
        [sys.executable, "-m", "bot.main"],
        cwd=ROOT,
    )
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(HEALTH, timeout=1)
                break
            except (urllib.error.URLError, OSError, TimeoutError):
                if bot.poll() is not None:
                    print("Bot process exited with error (see log above).", file=sys.stderr)
                    sys.exit(1)
                time.sleep(0.5)
        else:
            print("Timeout waiting for /health on port 8787.", file=sys.stderr)
            bot.terminate()
            sys.exit(1)

        print(f"Bot OK: {HEALTH}")
        print(f"Landing: http://127.0.0.1:{LANDING_PORT}/  (Ctrl+C to stop)")
        print(f"Демо-чат: http://127.0.0.1:{LANDING_PORT}/index.html#demo-chat  (нужен OPENAI_API_KEY и DEMO_CHAT_SECRET в .env)")
        subprocess.run(
            [sys.executable, "-m", "http.server", str(LANDING_PORT)],
            cwd=ROOT / "landing",
            check=False,
        )
    except KeyboardInterrupt:
        pass
    finally:
        bot.terminate()
        try:
            bot.wait(timeout=8)
        except subprocess.TimeoutExpired:
            bot.kill()


if __name__ == "__main__":
    main()
