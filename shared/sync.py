#!/usr/bin/env python3
"""Copy shared/lite.py into every *-lite skill that uses it (each skill folder must stand alone
when installed). tests/test_shared.py fails when a copy is out of date."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
core = (ROOT / "shared" / "lite.py").read_bytes()
for copy in sorted(ROOT.glob("*-lite/scripts/lite.py")):
    if copy.read_bytes() != core:
        copy.write_bytes(core)
        print(f"updated {copy.relative_to(ROOT)}")
