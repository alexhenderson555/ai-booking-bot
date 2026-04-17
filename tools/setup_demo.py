#!/usr/bin/env python3
"""Готовит демо-окружение: каталог data/, копирует .env.demo → .env (если ещё нет).

Запуск из корня репозитория:
    python tools/setup_demo.py
    python tools/setup_demo.py --force   # перезаписать .env из .env.demo (осторожно)
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV_DEMO = ROOT / ".env.demo"
ENV = ROOT / ".env"
DATA = ROOT / "data"


def main() -> int:
    parser = argparse.ArgumentParser(description="Подготовка демо: .env из .env.demo и папка data/")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Перезаписать существующий .env содержимым .env.demo",
    )
    args = parser.parse_args()

    if not ENV_DEMO.is_file():
        print(f"Не найден {ENV_DEMO}", file=sys.stderr)
        return 1

    DATA.mkdir(parents=True, exist_ok=True)

    if ENV.exists() and not args.force:
        print(f"Уже есть {ENV.name} — пропуск копирования.")
        print("  Подсказка: сравните с .env.demo (CONFIG_PATH, DATABASE_URL) или запустите с --force")
        print(f"  Демо (салон красоты): config/salon.demo.yaml")
        print(f"  Демо-БД: data/bookings_demo.db (создаётся при первом запуске бота)")
        return 0

    if ENV.exists() and args.force:
        shutil.copy(ENV_DEMO, ENV)
        print(f"Перезаписан {ENV} из .env.demo")
    else:
        shutil.copy(ENV_DEMO, ENV)
        print(f"Создан {ENV} из .env.demo")

    print()
    print("Дальше:")
    print("  1. Откройте .env и подставьте TELEGRAM_BOT_TOKEN и ADMIN_CHAT_ID")
    print("  2. Запуск: python -m bot.main")
    print("  3. В Telegram: /start → меню «Салон красоты «Локон»»")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
