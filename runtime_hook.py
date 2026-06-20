"""Runtime hook: runs in the bootloader before the main entry script.

Ensures the bundled `atc` package is importable. PyInstaller extracts
binaries to a temp dir (sys._MEIPASS) and that dir is on sys.path, but
the extraction layout can leave `atc/` one level deeper. We add the
MEIPASS dir itself to sys.path so `import atc` resolves.
"""

import sys
import os

_meipass = getattr(sys, "_MEIPASS", None)
if _meipass and _meipass not in sys.path:
    sys.path.insert(0, _meipass)
