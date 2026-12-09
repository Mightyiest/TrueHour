# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller specification for building TrueHour macOS .app bundle (--onedir).
"""

import os
import sys
from PyInstaller.utils.hooks import collect_data_files

SPEC_DIR = os.path.abspath(os.path.dirname(SPEC)) if "SPEC" in globals() else os.getcwd()
if SPEC_DIR not in sys.path:
    sys.path.insert(0, SPEC_DIR)

import version  # noqa: E402

APP_NAME = "TrueHour"
APP_VERSION = version.__version__
BUILD_NUMBER = str(version.INFO.build_number)

ICON_PATH = (
    os.path.join(SPEC_DIR, "icon.icns")
    if os.path.exists(os.path.join(SPEC_DIR, "icon.icns"))
    else os.path.join(SPEC_DIR, "icon.ico")
)

CODESIGN_IDENTITY = os.environ.get("MACOS_SIGN_IDENTITY") or None
ENTITLEMENTS_CANDIDATE = os.path.join(SPEC_DIR, "packaging", "macos", "entitlements.plist")
ENTITLEMENTS_FILE = (
    ENTITLEMENTS_CANDIDATE
    if CODESIGN_IDENTITY and os.path.exists(ENTITLEMENTS_CANDIDATE)
    else None
)

datas = [
    ("icon.ico", "."),
    ("templates", "templates"),
]
datas += collect_data_files("certifi")

hiddenimports = [
    "PyQt6.QtSvg",
    "certifi",
    "dotenv",
    "cryptography.fernet",
    "google.auth.transport.requests",
    "google.oauth2.credentials",
    "google_auth_oauthlib.flow",
    "googleapiclient.discovery",
    "googleapiclient.http",
]

if sys.platform == "darwin":
    hiddenimports += [
        "AppKit",
        "Foundation",
        "Quartz",
        "CoreFoundation",
        "objc",
    ]

excludes = [
    "pytest",
    "unittest",
    "tkinter",
    "pydoc",
    "doctest",
    "test",
    "setuptools",
    "pip",
    "distutils",
]

a = Analysis(
    ["app.py"],
    pathex=[SPEC_DIR],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=1,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=CODESIGN_IDENTITY,
    entitlements_file=ENTITLEMENTS_FILE,
    icon=ICON_PATH,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name=APP_NAME,
)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name=f"{APP_NAME}.app",
        icon=ICON_PATH,
        bundle_identifier="com.truehour.app",
        version=APP_VERSION,
        info_plist={
            "CFBundleName": APP_NAME,
            "CFBundleDisplayName": APP_NAME,
            "CFBundleIdentifier": "com.truehour.app",
            "CFBundleShortVersionString": APP_VERSION,
            "CFBundleVersion": BUILD_NUMBER,
            "LSMinimumSystemVersion": "12.0",
            "NSHighResolutionCapable": True,
            "NSAppSleepDisabled": True,
            "CFBundleDocumentTypes": [
                {
                    "CFBundleTypeName": "TrueHour Backup Archive",
                    "CFBundleTypeRole": "Editor",
                    "CFBundleTypeExtensions": ["truehour"],
                    "LSItemContentTypes": ["com.truehour.backup"],
                    "LSHandlerRank": "Owner",
                }
            ],
            "UTExportedTypeDeclarations": [
                {
                    "UTTypeIdentifier": "com.truehour.backup",
                    "UTTypeConformsTo": ["public.zip-archive", "public.data"],
                    "UTTypeDescription": "TrueHour Backup Archive",
                    "UTTypeTagSpecification": {
                        "public.filename-extension": ["truehour"],
                    },
                }
            ],
        },
    )
