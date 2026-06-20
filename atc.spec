# PyInstaller spec for `atc` — agent-tool-cli.
# Build with: pyinstaller atc.spec
# Or via the cross-platform script: python build.py

# -*- mode: python ; coding: utf-8 -*-
import os
from pathlib import Path

block_cipher = None
project_root = Path(SPECPATH).resolve()  # SPECPATH is injected by PyInstaller

# Data files to ship inside the binary. .env.example acts as a template
# users copy to .env next to the binary at runtime.
datas = [
    (str(project_root / ".env.example"), "."),
]

# Hidden imports — PyInstaller's static analysis sometimes misses
# submodules imported dynamically (e.g. by jira, gitlab).
hiddenimports = [
    "dotenv",
    "github",
    "github.Auth",
    "gitlab",
    "gitlab.v4",
    "gitlab.v4.objects",
    "jira",
    "jira.resources",
]

# Strip development-only modules that bloat the binary and are not used
# at runtime.
excludes = [
    "tkinter",
    "test",
    "unittest",
    "pydoc",
    "doctest",
]

a = Analysis(
    ["atc_run.py"],
    pathex=[str(project_root)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=["runtime_hook.py"],
    excludes=excludes,
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="atc",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,           # compress; ignored if upx not on PATH
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,       # CLI tool, needs a terminal
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,   # auto
    codesign_identity=None,
    entitlements_file=None,
)
