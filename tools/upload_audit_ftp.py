"""Заливка landing-audit/ на REG.RU по FTP в подпапку audit/.

Используются те же переменные из .env:
REG_RU_FTP_HOST=31.31.198.36
REG_RU_FTP_USER=u1234567
REG_RU_FTP_PASSWORD=...
REG_RU_FTP_REMOTE_DIR=www/zapiis.ru   # корень сайта

Скрипт создаёт папку audit/ внутри REG_RU_FTP_REMOTE_DIR и заливает туда
содержимое landing-audit/. Результат: https://zapiis.ru/audit/

Запуск из корня репозитория: python tools/upload_audit_ftp.py
"""

from __future__ import annotations

import sys
from ftplib import FTP, error_perm
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AUDIT_DIR = ROOT / "landing-audit"

SKIP_NAMES = {"README.md", "FORMULAS.md", "NICHE-SOURCES.md", ".gitkeep"}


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


def _ftp_put_all(ftp: FTP, local_dir: Path, remote_prefix: str) -> None:
    for p in sorted(local_dir.iterdir()):
        name = p.name
        if name in {".", ".."} or (name.startswith(".") and name != ".well-known"):
            continue
        if p.is_dir():
            if name == ".git":
                continue
            try:
                ftp.mkd(name)
            except error_perm as e:
                if not str(e).startswith("550"):
                    raise
            ftp.cwd(name)
            _ftp_put_all(ftp, p, remote_prefix + name + "/")
            ftp.cwd("..")
            continue
        if name in SKIP_NAMES or (p.suffix.lower() == ".md" and name != "index.html"):
            print(f"  skip: {name}")
            continue
        print(f"  upload: {remote_prefix}{name}")
        with p.open("rb") as f:
            ftp.storbinary(f"STOR {name}", f)


def main() -> int:
    env = _parse_env(ROOT / ".env")

    host = env.get("REG_RU_FTP_HOST", "").strip()
    user = env.get("REG_RU_FTP_USER", "").strip()
    password = env.get("REG_RU_FTP_PASSWORD", "").strip()
    remote_dir = env.get("REG_RU_FTP_REMOTE_DIR", "").strip().replace("\\", "/")

    if not host or not user:
        print(
            "Нет REG_RU_FTP_HOST / REG_RU_FTP_USER в .env",
            file=sys.stderr,
        )
        return 1
    if not password:
        print("Нет REG_RU_FTP_PASSWORD в .env", file=sys.stderr)
        return 1
    if not AUDIT_DIR.is_dir():
        print("Нет каталога landing-audit/", file=sys.stderr)
        return 1

    print(f"Connecting to {host}...")
    ftp = FTP()
    ftp.connect(host, timeout=60)
    ftp.login(user, password)
    print(f"Logged in. PWD: {ftp.pwd()}")

    if remote_dir:
        ftp.cwd(remote_dir)
        print(f"Changed to: {ftp.pwd()}")

    # Create audit/ directory
    try:
        ftp.mkd("audit")
        print("Created audit/")
    except error_perm as e:
        if "550" in str(e):
            print("audit/ already exists")
        else:
            raise

    ftp.cwd("audit")
    print(f"Now in: {ftp.pwd()}")

    print("Uploading files...")
    _ftp_put_all(ftp, AUDIT_DIR, "audit/")

    ftp.quit()
    print(f"\nOK: landing-audit/ uploaded to {host}/{remote_dir}/audit/")
    print("Check: https://zapiis.ru/audit/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
