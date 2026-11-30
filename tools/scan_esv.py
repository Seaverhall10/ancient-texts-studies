#!/usr/bin/env python3
"""Fail if the public pages still contain an ESV label."""

from __future__ import annotations

import re
import sys
from pathlib import Path

TOKEN = re.compile(r"\bESV\b")


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "docs")
    hits: list[str] = []
    for path in sorted(root.rglob("*.md")):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if TOKEN.search(line):
                hits.append(f"{path}:{number}:{line.strip()[:160]}")
    print(f"esv_labels {len(hits)}")
    for hit in hits[:40]:
        print(hit)
    return 1 if hits else 0


if __name__ == "__main__":
    raise SystemExit(main())
