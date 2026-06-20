"""PyInstaller entry point.

PyInstaller's bootloader runs this as a top-level script, so we can't use
relative imports from a script file. We do an absolute import of the
`atc` package, which PyInstaller extracts to `_MEIPASS/atc/` and exposes
on `sys.path` automatically.
"""

from __future__ import annotations

import sys


def main() -> int:
    # PyInstaller sets up sys.path so that bundled packages are importable.
    from atc.cli import _run  # noqa: PLC0415  (intentional deferred import)
    try:
        _run()
    except SystemExit as e:
        return int(e.code) if isinstance(e.code, int) else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
