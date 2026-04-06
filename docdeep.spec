# PyInstaller build configuration for DocDeep desktop release.

from PyInstaller.utils.hooks import collect_data_files


datas = collect_data_files("app", includes=["static/*", "templates/*", "templates/components/*"])
datas += [("rules", "rules")]


a = Analysis(
    ["docdeep.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=["PyQt6", "PyQt6.QtCore", "PyQt6.QtGui", "PyQt6.QtWidgets"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="docdeep",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="docdeep",
)
