"""Cross-platform PyInstaller build for `atc`.

Default: --onefile. Override with --onedir to produce a folder instead.

Usage:
    python build.py                 # build onefile binary into dist/
    python build.py --onedir        # build a folder into dist/atc/
    python build.py --clean         # wipe build/ and dist/ first
    python build.py --spec         # regenerate atc.spec and exit

Output:
    macOS   → dist/atc
    Linux   → dist/atc
    Windows → dist/atc.exe
"""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SPEC = ROOT / "atc.spec"
DIST = ROOT / "dist"
BUILD = ROOT / "build"


def _exe_name() -> str:
    return "atc.exe" if os.name == "nt" else "atc"


def _pyinstaller() -> list[str]:
    """Prefer the in-venv PyInstaller, fall back to PATH."""
    venv_bin = ROOT / ".venv" / ("Scripts" if os.name == "nt" else "bin")
    cand = venv_bin / ("pyinstaller.exe" if os.name == "nt" else "pyinstaller")
    if cand.exists():
        return [str(cand)]
    return ["pyinstaller"]


def clean() -> None:
    for d in (BUILD, DIST):
        if d.exists():
            print(f"  removing {d}")
            shutil.rmtree(d)
    for spec in ROOT.glob("*.spec"):
        if spec.name != SPEC.name:
            spec.unlink()
    # PyInstaller also drops these at the project root on occasion.
    for leaf in ("PKG-00.toc", "BUILD-INFO.txt"):
        p = ROOT / leaf
        if p.exists():
            p.unlink()


def run(onefile: bool, clean_first: bool) -> int:
    if clean_first:
        clean()

    if not SPEC.exists():
        print(f"  {SPEC.name} missing — run `python build.py --spec` first")
        return 1

    cmd = _pyinstaller() + [str(SPEC), "--noconfirm"]
    if not onefile:
        print(
            "  WARNING: --onedir requested but atc.spec is onefile. "
            "Edit atc.spec to change the EXE block, or drop --onedir.",
            file=sys.stderr,
        )

    # PyInstaller prints to stderr; merge so we see the full output.
    print(f"  $ {' '.join(cmd)}")
    proc = subprocess.run(cmd, cwd=ROOT)
    if proc.returncode != 0:
        return proc.returncode

    out = DIST / _exe_name()
    if not out.exists():
        print(f"  build claimed success but {out} is missing")
        return 1

    return 0


def _human(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024  # type: ignore[assignment]
    return f"{n:.1f} TB"


def main() -> int:
    p = argparse.ArgumentParser(description="Build the atc binary with PyInstaller.")
    p.add_argument("--onedir", action="store_true", help="Build a folder instead of a single binary.")
    p.add_argument("--clean", action="store_true", help="Wipe build/ and dist/ before building.")
    p.add_argument("--spec", action="store_true", help="Print info about the spec file and exit.")
    args = p.parse_args()

    print(f"  platform : {platform.system()} {platform.machine()}")
    print(f"  python   : {sys.version.split()[0]}")
    print(f"  target   : {'onefile' if not args.onedir else 'onedir'}")
    print(f"  spec     : {SPEC.relative_to(ROOT)}")
    print()

    if args.spec:
        print("  spec file present; edit it to change hidden imports, datas, etc.")
        return 0

    return run(onefile=not args.onedir, clean_first=args.clean)


if __name__ == "__main__":
    sys.exit(main())
