"""Repository tooling smoke tests."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_check_landing_links_exits_zero():
    r = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "check_landing_links.py")],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stderr + r.stdout
