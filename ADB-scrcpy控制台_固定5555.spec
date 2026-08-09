# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['adb_scrcpy_gui.py'],
    pathex=[],
    binaries=[],
    datas=[('platform-tools-latest-windows', 'platform-tools-latest-windows'), ('scrcpy-win64-v4.1', 'scrcpy-win64-v4.1')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='ADB-scrcpy控制台_固定5555',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
