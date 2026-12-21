# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for building the standalone Windows desktop app:
#   pyinstaller bill_studio.spec --clean --noconfirm

from pathlib import Path
from PyInstaller.utils.hooks import collect_submodules

ROOT = Path(SPECPATH)
WEB_DIST = ROOT / "web" / "dist"

datas = []
if WEB_DIST.is_dir():
    datas.append((str(WEB_DIST), "web/dist"))

hiddenimports = (
    collect_submodules("uvicorn")
    + collect_submodules("msedcl")
    + collect_submodules("app")
    + ["multipart", "python_multipart", "webview"]
)

excludes = [
    "matplotlib",
    "scipy",
    "pandas",
    "tkinter",
    "onnxruntime",
    "pymupdf4llm",
    "pymupdf_layout",
    "pytest",
]

a = Analysis(
    [str(ROOT / "launcher.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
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
    name="BillStudio",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,          # No black terminal window for end users
    disable_windowed_traceback=False,
)
