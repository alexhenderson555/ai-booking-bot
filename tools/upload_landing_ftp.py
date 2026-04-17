"""Заливка landing/ на REG.RU по FTP (ftplib). В .env задайте:

REG_RU_FTP_HOST=31.31.198.36
REG_RU_FTP_USER=u1234567
REG_RU_FTP_PASSWORD=...
REG_RU_FTP_REMOTE_DIR=   # каталог ДОКУМЕНТОВ сайта (где лежит index.html для zapiis.ru)

Если заливаете не туда — на сайте остаётся старый index. Проверка:
  python tools/upload_landing_ftp.py --inspect
Покажет, в каких папках есть index.html и первые символы файла (версия).

Запуск из корня репозитория: python tools/upload_landing_ftp.py
"""

from __future__ import annotations

import argparse
import sys
from ftplib import FTP, error_perm
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LANDING = ROOT / "landing"

SKIP_NAMES = {"README.md", "nginx.static.example.conf", ".gitkeep"}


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


def _ftp_read_preview(ftp: FTP, remote_name: str, max_bytes: int = 120) -> str:
    chunks: list[bytes] = []
    total = 0

    def _cb(data: bytes) -> None:
        nonlocal total
        if total >= max_bytes:
            return
        take = min(len(data), max_bytes - total)
        chunks.append(data[:take])
        total += take

    try:
        ftp.retrbinary(f"RETR {remote_name}", _cb)
    except error_perm as e:
        return f"<RETR error: {e}>"
    raw = b"".join(chunks)
    try:
        return raw.decode("utf-8", errors="replace").replace("\n", " ")[: max_bytes]
    except Exception:
        return repr(raw[:80])


def _inspect_ftp(ftp: FTP, rel_base: str, depth: int, max_depth: int) -> None:
    """Обход через nlst + попытка cwd (совместимо с REG.RU)."""
    if depth > max_depth:
        return
    indent = "  " * depth
    try:
        names = [n for n in ftp.nlst() if n not in (".", "..")]
    except error_perm as e:
        print(f"{indent}[{rel_base or '/'}] list error: {e}")
        return
    for name in sorted(names, key=str.lower):
        if name.startswith(".") and name != ".well-known":
            continue
        full_display = f"{rel_base}/{name}".strip("/") if rel_base else name
        if name == "index.html":
            try:
                sz = ftp.size(name)
            except Exception:
                sz = None
            prev = _ftp_read_preview(ftp, name)
            has_v3 = "styles.css?v=3" in prev
            print(f"{indent}index.html  path=/{full_display}  size={sz}  has_styles_v3={has_v3}")
            print(f"{indent}  preview: {prev[:200]!r}")
        cwd0 = ftp.pwd()
        try:
            ftp.cwd(name)
        except error_perm:
            continue
        print(f"{indent}(dir) /{full_display}/ -> {ftp.pwd()!r}")
        _inspect_ftp(ftp, full_display, depth + 1, max_depth)
        try:
            ftp.cwd(cwd0)
        except error_perm:
            break


def inspect_remote(env: dict[str, str]) -> int:
    host = env.get("REG_RU_FTP_HOST", "").strip()
    user = env.get("REG_RU_FTP_USER", "").strip()
    password = env.get("REG_RU_FTP_PASSWORD", "").strip()
    start_dir = env.get("REG_RU_FTP_REMOTE_DIR", "").strip().replace("\\", "/")

    if not host or not user or not password:
        print("Нужны REG_RU_FTP_HOST, REG_RU_FTP_USER, REG_RU_FTP_PASSWORD в .env", file=sys.stderr)
        return 1

    ftp = FTP()
    ftp.connect(host, timeout=60)
    ftp.login(user, password)
    print("PWD after login:", ftp.pwd())
    if start_dir:
        try:
            ftp.cwd(start_dir)
            print("PWD after REG_RU_FTP_REMOTE_DIR:", ftp.pwd())
        except error_perm as e:
            print(f"Не удалось cwd {start_dir!r}: {e}", file=sys.stderr)
            ftp.quit()
            return 1

    print("--- поиск index.html (глубина до 4) ---")
    _inspect_ftp(ftp, "", 0, 4)
    ftp.quit()
    print("--- конец ---")
    print(
        "Укажите в .env REG_RU_FTP_REMOTE_DIR= путь к папке, где лежит нужный index.html "
        "(от корня FTP после логина), затем снова: python tools/upload_landing_ftp.py"
    )
    return 0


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
        if name in SKIP_NAMES or p.suffix.lower() == ".md":
            continue
        with p.open("rb") as f:
            ftp.storbinary(f"STOR {name}", f)


def main() -> int:
    parser = argparse.ArgumentParser(description="FTP upload landing/ to REG.RU")
    parser.add_argument(
        "--inspect",
        action="store_true",
        help="Показать дерево и все index.html (найти правильный REG_RU_FTP_REMOTE_DIR)",
    )
    args = parser.parse_args()
    env = _parse_env(ROOT / ".env")

    if args.inspect:
        return inspect_remote(env)

    host = env.get("REG_RU_FTP_HOST", "").strip()
    user = env.get("REG_RU_FTP_USER", "").strip()
    password = env.get("REG_RU_FTP_PASSWORD", "").strip()
    remote_dir = env.get("REG_RU_FTP_REMOTE_DIR", "").strip().replace("\\", "/")

    if not host or not user:
        print(
            "Нет REG_RU_FTP_HOST / REG_RU_FTP_USER в .env — см. tools/upload_landing_ftp.py",
            file=sys.stderr,
        )
        return 1
    if not password:
        print("Нет REG_RU_FTP_PASSWORD в .env", file=sys.stderr)
        return 1
    if not LANDING.is_dir():
        print("Нет каталога landing/", file=sys.stderr)
        return 1

    ftp = FTP()
    ftp.connect(host, timeout=60)
    ftp.login(user, password)
    if remote_dir:
        ftp.cwd(remote_dir)
    _ftp_put_all(ftp, LANDING, "")
    ftp.quit()
    print("OK: landing/ uploaded to FTP", host, remote_dir or "/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
