# PyInstaller specification for the first-run setup wizard.
# Build with: pyinstaller installer\VelldotSetup.spec

from pathlib import Path

project_root = Path(SPECPATH).resolve().parent

analysis = Analysis(
    [str(project_root / "scripts" / "setup_wizard.py")],
    pathex=[str(project_root)],
    binaries=[],
    datas=[
        (str(project_root / "templates"), "templates"),
        (str(project_root / "static"), "static"),
        (str(project_root / "apps"), "apps"),
        (str(project_root / "config"), "config"),
    ],
    hiddenimports=[
        "django",
        "django.contrib.admin",
        "django.contrib.auth",
        "django.contrib.contenttypes",
        "django.contrib.sessions",
        "django.contrib.messages",
        "django.contrib.staticfiles",
        "django.contrib.humanize",
        "psycopg",
        "psycopg.binary",
        "whitenoise",
        "waitress",
        "tkinter",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["matplotlib", "numpy", "pandas"],
    noarchive=False,
)

pyz = PYZ(analysis.pure)

exe = EXE(
    pyz,
    analysis.binaries,
    analysis.datas,
    [],
    name="VelldotSetup",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(project_root / "static" / "brand" / "velldot-mark.ico")
    if (project_root / "static" / "brand" / "velldot-mark.ico").exists()
    else None,
)
