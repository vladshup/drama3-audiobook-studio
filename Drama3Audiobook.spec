# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_submodules

hidden = collect_submodules('uvicorn') + ['fastapi', 'pydantic', 'requests']

a = Analysis(
    ['app/server.py'],
    pathex=['app'],
    binaries=[],
    datas=[('app/static', 'static')],
    hiddenimports=hidden,
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
)

pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name='Drama3Audiobook',
    debug=False,
    strip=False,
    upx=False,
    console=False,
    icon=None,
)
