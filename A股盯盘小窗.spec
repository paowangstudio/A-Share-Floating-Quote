# -*- mode: python ; coding: utf-8 -*-

import sys
from PyInstaller.utils.hooks import collect_data_files
from pathlib import Path
tcl_root = Path(sys.base_prefix) / 'tcl'

a = Analysis(
    ['app.py'],
    pathex=[str(Path(sys.base_prefix) / 'Lib'), str(Path(sys.base_prefix) / 'DLLs')],
    binaries=[(str(Path(__import__('tkinterdnd2').__file__).parent/'tkdnd/win-x64/*.dll'),'tkinterdnd2/tkdnd/win-x64')],
    datas=collect_data_files('winrt',includes=['**/*.pywinrt'])+collect_data_files('tkinterdnd2',includes=['tkdnd/win-x64/*'],excludes=[])+[('assets\\app_icon.ico', 'assets'),
           (str(tcl_root / 'tcl8.6'), '_tcl_data'),
           (str(tcl_root / 'tk8.6'), '_tk_data'),
           (str(tcl_root / 'tcl8'), 'tcl8')],
    hiddenimports=['tkinter', 'tkinter.ttk', 'tkinter.filedialog', 'tkinter.messagebox', '_tkinter'],
    hookspath=['hooks'],
    hooksconfig={},
    runtime_hooks=['hooks/init_tcl.py'],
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
    name='A股盯盘小窗',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['assets\\app_icon.ico'],
    version='version_info.txt',
)
