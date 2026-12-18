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
# Remove o que o Performer não usa: renderizador 3D por software, rede do Qt, plugins extras
# e traduções do Qt (fica só português do Brasil).
DROP_BIN = ("opengl32sw.dll", "qt6network.dll", "qdirect2d.dll", "qminimal.dll", "qoffscreen.dll",
            "qmodernwindowsstyle.dll", "qtuiotouchplugin.dll", "qgif.dll", "qicns.dll", "qjpeg.dll", "qtga.dll",
            "qtiff.dll", "qwbmp.dll", "qwebp.dll", "qsvgicon.dll")
# Qt6Svg.dll + qsvg.dll ficam: os ícones da interface (ui/glyphs.py) e o "check" das caixas são SVG.
a.binaries = [b for b in a.binaries if Path(b[0]).name.lower() not in DROP_BIN]
a.datas = [d for d in a.datas
           if not ("translations" in d[0].replace("\\", "/").lower() and "qtbase_pt_br" not in d[0].lower())]

# Sensores avançados (leitor + LibreHardwareMonitorLib + instalador do PawnIO), se a pasta existir
SENSORS = ROOT / "sensors_runtime"
if SENSORS.is_dir():
    a.datas += [(f"sensors/{f.name}", str(f), "DATA") for f in SENSORS.iterdir() if f.is_file()]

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
