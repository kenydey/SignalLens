# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

ROOT = Path(SPECPATH).parents[1]  # SPECPATH=apps/desktop → ROOT=SignalLens

a = Analysis(
    [str(Path(SPECPATH) / "signal_lens_desktop" / "__main__.py")],
    pathex=[str(ROOT / "apps" / "api" / "src")],
    binaries=[],
    datas=[
        (str(ROOT / "apps" / "web" / "out"), "out"),
        (str(ROOT / "apps" / "api" / "data" / "industry"), "industry"),
        (str(ROOT / "apps" / "api" / "alembic"), "alembic"),
        (str(ROOT / "apps" / "api" / "alembic.ini"), "."),
    ] + collect_data_files("tldextract"),
    hiddenimports=["uvicorn.logging", "uvicorn.loops", "uvicorn.protocols", "uvicorn.lifespan"],
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "pytest", "mypy", "ruff"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="SignalLens",
    debug=False,
    strip=False,
    upx=False,
    console=False,
)
