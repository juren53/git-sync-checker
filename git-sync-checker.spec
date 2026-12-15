# -*- mode: python ; coding: utf-8 -*-
# Build with the project venv: venv/Scripts/pyinstaller.exe git-sync-checker.spec

import os
import runpy

# Regenerate version_info.txt from __version__ so the EXE metadata is never stale.
runpy.run_path(os.path.join(SPECPATH, 'generate_version_info.py'))

a = Analysis(
    ['git_sync_checker.py'],
    pathex=[],
    binaries=[],
    datas=[('resources/icons', 'resources/icons'), ('CHANGELOG.md', '.'), ('README.md', '.')],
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
    name='git-sync-checker',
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
    icon=['resources\\icons\\app.ico'],
    version='version_info.txt',
)
