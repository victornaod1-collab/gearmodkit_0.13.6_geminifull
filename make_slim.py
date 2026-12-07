#!/usr/bin/env python3
"""Build slim release zip for Gear Mod Kit (excludes internal dev/archive/libs files)."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parent

EXCLUDE_EXACT = {
    "STATE.md",
    "CLAUDE.md",
    "docs/USER_PROMPTS.md",
    "docs/AGENT_ERRORS.md",
    "docs/AUDIT_BRIEF.md",
    "make_slim.py",
}

EXCLUDE_PREFIXES = (
    "docs/archive/",
    "continuity/",
    "libs/",
    "_RECOVERY/",
    "evidence/",
    "dist/",
    ".git/",
)

EXCLUDE_DIR_NAMES = {"__pycache__", "build", ".pytest_cache"}
EXCLUDE_SUFFIXES = (".pyc", ".pyo", ".zip")


def should_include(rel: str, strip_pdf: bool = False) -> bool:
    if rel in EXCLUDE_EXACT:
        return False
    if any(rel.startswith(p) for p in EXCLUDE_PREFIXES):
        return False
    parts = rel.split("/")
    if any(part in EXCLUDE_DIR_NAMES for part in parts):
        return False
    if any(rel.endswith(suf) for suf in EXCLUDE_SUFFIXES):
        return False
    if strip_pdf and rel.lower().endswith(".pdf"):
        return False
    return True


def build_slim(out_path: Path, strip_pdf: bool = False) -> tuple[int, int]:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    files: list[tuple[Path, str]] = []
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT).as_posix()
        if should_include(rel, strip_pdf=strip_pdf):
            files.append((p, rel))

    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for p, rel in files:
            zf.write(p, rel)

    return len(files), out_path.stat().st_size


def main() -> int:
    ver = (ROOT / "kit" / "VERSION").read_text(encoding="utf-8").strip()
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "-o",
        "--out",
        type=Path,
        default=ROOT / "dist" / f"gearmodkit_{ver}_slim.zip",
        help="Output zip path",
    )
    ap.add_argument(
        "--strip-pdf",
        action="store_true",
        help="Also omit *.pdf files (for <1 MB Claude.ai web upload)",
    )
    args = ap.parse_args()
    count, size = build_slim(args.out, strip_pdf=args.strip_pdf)
    print(f"wrote {args.out} ({count} files, {size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
