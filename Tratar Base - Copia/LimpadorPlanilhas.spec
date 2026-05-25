# -*- mode: python ; coding: utf-8 -*-
#
# Build: pyinstaller --clean --noconfirm LimpadorPlanilhas.spec
# Saída: dist\LimpadorPlanilhas.exe (onefile, otimizado)
#
# Como o import de sqlalchemy/pandas é lazy (dentro de função), o PyInstaller
# não detecta sozinho. Por isso usamos collect_submodules pra bundlear tudo.

from PyInstaller.utils.hooks import collect_submodules, collect_dynamic_libs

_hidden = []
_hidden += collect_submodules('sqlalchemy')      # toda a árvore do sqlalchemy
_hidden += collect_submodules('pyodbc')
_hidden += collect_submodules('openpyxl')
_hidden += [
    'sqlalchemy.dialects.mssql',
    'sqlalchemy.dialects.mssql.pyodbc',
]

_binaries = []
_binaries += collect_dynamic_libs('pyodbc')      # garante DLLs do pyodbc

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=_binaries,
    datas=[],
    hiddenimports=_hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # GUIs alternativas que pandas/numpy às vezes puxam por conftest
        'PyQt5', 'PyQt6', 'PySide2', 'PySide6', 'wx',
        # Plotting / científico não usado
        'matplotlib', 'scipy',
        # Jupyter
        'IPython', 'notebook', 'jupyter', 'jupyter_client', 'jupyter_core',
        'jedi', 'parso',
        # Test frameworks
        'pytest', '_pytest',
        # Stdlib pesado / não usado
        'lib2to3', 'pydoc_data', 'turtle', 'turtledemo',
        'tkinter.test', 'test', 'tests',
    ],
    noarchive=False,
    optimize=2,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='LimpadorPlanilhas',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,                 # UPX comprime mas atrasa startup -> off
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
