"""Apply a business preset to config/salon.yaml."""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path

import yaml


def load_presets(path: Path) -> dict:
    with path.open(encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}
    presets = raw.get("presets", {})
    if not isinstance(presets, dict):
        raise ValueError("Invalid presets file format: 'presets' must be a mapping")
    return presets


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Apply preset from config/presets/services-v1.yaml to config/salon.yaml",
    )
    parser.add_argument("preset", nargs="?", help="Preset key (e.g. restaurant_basic)")
    parser.add_argument("--list", action="store_true", help="List available presets")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite without creating timestamp backup",
    )
    args = parser.parse_args()

    root = Path(__file__).resolve().parent.parent
    presets_path = root / "config" / "presets" / "services-v1.yaml"
    target_path = root / "config" / "salon.yaml"

    presets = load_presets(presets_path)

    if args.list or not args.preset:
        print("Available presets:")
        for key in sorted(presets):
            print(f" - {key}")
        if not args.preset:
            return

    if args.preset not in presets:
        print(f"Unknown preset: {args.preset}")
        print("Use --list to see available presets.")
        raise SystemExit(1)

    if target_path.exists() and not args.force:
        backup_dir = root / "config" / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup_path = backup_dir / f"salon-{ts}.yaml.bak"
        backup_path.write_text(target_path.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"Backup saved: {backup_path}")

    content = presets[args.preset]
    with target_path.open("w", encoding="utf-8") as f:
        yaml.safe_dump(content, f, allow_unicode=True, sort_keys=False)

    print(f"Applied preset '{args.preset}' to {target_path}")


if __name__ == "__main__":
    main()
