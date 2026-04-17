"""Собирает landing/demo-chat.local.js из .env (токен не в git). Запуск: python tools/sync_landing_demo.py"""

from __future__ import annotations

import json
from pathlib import Path


def _parse_env(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not path.is_file():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" in line:
            k, _, v = line.partition("=")
            out[k.strip()] = v.strip()
    return out


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    env_path = root / ".env"
    out_path = root / "landing" / "demo-chat.local.js"
    env = _parse_env(env_path)
    secret = env.get("DEMO_CHAT_SECRET", "").strip()
    api_base = env.get("DEMO_CHAT_API_BASE", "http://127.0.0.1:8787").strip().rstrip("/")
    tg_href = env.get("LANDING_DEMO_TELEGRAM_URL", "https://t.me/alexhenderson").strip() or "https://t.me/alexhenderson"

    if not secret:
        out_path.write_text(
            "// Нет DEMO_CHAT_SECRET в .env — добавьте секрет и снова: python tools/sync_landing_demo.py\n",
            encoding="utf-8",
        )
        print("Wrote stub (no DEMO_CHAT_SECRET):", out_path)
        return

    js = (
        "// Авто из .env — в .gitignore; не коммитить\n"
        "(function () {\n"
        f"  document.body.dataset.demoChatApi = {json.dumps(api_base)};\n"
        f"  document.body.dataset.demoChatToken = {json.dumps(secret)};\n"
        f"  document.body.dataset.demoTelegramHref = {json.dumps(tg_href)};\n"
        "})();\n"
    )
    out_path.write_text(js, encoding="utf-8")
    print("OK:", out_path)


if __name__ == "__main__":
    main()
