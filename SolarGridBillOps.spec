# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec for SolarGrid Bill Ops (MSEDCL Bill Extractor UI).

Build on Windows  -> dist/SolarGridBillOps.exe
Build on Linux    -> dist/SolarGridBillOps
Build on macOS    -> dist/SolarGridBillOps

Usage:
    pyinstaller --clean SolarGridBillOps.spec
"""
import sys
from pathlib import Path

ROOT = Path(SPECPATH)

# Explicitly include lazy/dynamic imports used by msedcl/extractor.py and pywebview
hidden_imports = [
    "msedcl",
    "msedcl.checks",
    "msedcl.debug",
    "msedcl.detect",
    "msedcl.display",
    "msedcl.excel_builder",
    "msedcl.extractor",
    "msedcl.extractor_t1",
    "msedcl.extractor_t2",
    "msedcl.layout",
    "msedcl.layout_t2",
    "msedcl.parsers",
    "msedcl.reader",
    "msedcl.store",
    "msedcl.tables",
    "msedcl.validators",
    "msedcl.validators_t2",
    "openpyxl",
    "openpyxl.cell._writer",
    "pymupdf",
    "fitz",
    "webview",
]

# Skip unused heavy transitive packages pulled in by pymupdf 2.x extras
excludes = [
    "onnxruntime",
    "numpy",
    "networkx",
    "pymupdf4llm",
    "pymupdf_layout",
    "pandas",
    "scipy",
    "matplotlib",
    "pytest",
    "IPython",
    "tkinter",
]

a = Analysis(
    [str(ROOT / "app.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[
        (str(ROOT / "ui" / "dist"), "ui/dist"),
    ],
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="SolarGridBillOps",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    # Pure GUI window on Windows; keep terminal output on Linux browser fallback
    console=(sys.platform != "win32"),
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
