# -*- mode: python ; coding: utf-8 -*-
# Empacotamento do Performer com PyInstaller (pasta única, sem console).
# Use packaging/build.ps1 — ele gera version_info.txt antes de chamar este arquivo.
from pathlib import Path

ROOT = Path(SPECPATH).parent
ASSETS = ROOT / "performer" / "assets"

a = Analysis(
    [str(ROOT / "packaging" / "launcher.py")],
    pathex=[str(ROOT)],
    datas=[(str(ASSETS), "performer/assets")],
    hiddenimports=[],
    excludes=["tkinter", "unittest", "pydoc", "doctest", "PIL", "PyInstaller",
              "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtSql", "PySide6.QtTest",
              "PySide6.QtXml", "PySide6.QtDBus", "PySide6.QtConcurrent", "PySide6.QtOpenGL"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Performer",
    console=False,
    icon=str(ASSETS / "icon.ico"),
    version=str(ROOT / "packaging" / "version_info.txt"),
    uac_admin=False,  # abre como usuário comum; pede administrador só quando você pedir
)
coll = COLLECT(exe, a.binaries, a.datas, name="Performer", strip=False, upx=False)
