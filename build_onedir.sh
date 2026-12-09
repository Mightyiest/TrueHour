#!/bin/bash
# TrueHour macOS Standalone Packaging Script (One Directory .app Bundle)
set -euo pipefail

cd "$(dirname "$0")"

MAKE_DMG=0
for arg in "$@"; do
    case "$arg" in
        --dmg) MAKE_DMG=1 ;;
        *)
            echo "Unknown option: $arg" >&2
            exit 1
            ;;
    esac
done

echo "Building TrueHour Standalone App Bundle for macOS..."

# Detect Python interpreter (>= 3.9)
PYTHON_CMD=""
if command -v python3 >/dev/null 2>&1; then
    PYTHON_CMD="python3"
elif command -v python >/dev/null 2>&1; then
    PYTHON_CMD="python"
else
    echo "Error: Python 3.9+ is not installed or not in PATH." >&2
    exit 1
fi

if ! "$PYTHON_CMD" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)'; then
    PY_VER="$("$PYTHON_CMD" -c 'import sys; print(".".join(map(str, sys.version_info[:3])))')"
    echo "Error: TrueHour requires Python 3.9 or newer (found $PY_VER)." >&2
    echo "Install a newer Python via Homebrew (brew install python) or https://www.python.org/downloads/." >&2
    exit 1
fi

# Create or reuse an isolated build virtual environment (PEP 668 / Homebrew safe)
VENV_DIR=".venv-build"
if [ ! -x "$VENV_DIR/bin/python" ]; then
    echo "Creating build virtual environment in $VENV_DIR..."
    "$PYTHON_CMD" -m venv "$VENV_DIR"
fi

VENV_PY="$VENV_DIR/bin/python"
echo "Installing dependencies from requirements.txt..."
"$VENV_PY" -m pip install --upgrade pip
"$VENV_PY" -m pip install -r requirements.txt

# Generate macOS icon.icns from docs/logo.png when sips + iconutil are available
if [ -f "docs/logo.png" ] && command -v sips >/dev/null 2>&1 && command -v iconutil >/dev/null 2>&1; then
    echo "Generating icon.icns from docs/logo.png..."
    ICONSET_DIR="TrueHour.iconset"
    rm -rf "$ICONSET_DIR"
    mkdir -p "$ICONSET_DIR"
    sips -z 16 16     "docs/logo.png" --out "$ICONSET_DIR/icon_16x16.png"      >/dev/null
    sips -z 32 32     "docs/logo.png" --out "$ICONSET_DIR/icon_16x16@2x.png"   >/dev/null
    sips -z 32 32     "docs/logo.png" --out "$ICONSET_DIR/icon_32x32.png"      >/dev/null
    sips -z 64 64     "docs/logo.png" --out "$ICONSET_DIR/icon_32x32@2x.png"   >/dev/null
    sips -z 128 128   "docs/logo.png" --out "$ICONSET_DIR/icon_128x128.png"    >/dev/null
    sips -z 256 256   "docs/logo.png" --out "$ICONSET_DIR/icon_128x128@2x.png" >/dev/null
    sips -z 256 256   "docs/logo.png" --out "$ICONSET_DIR/icon_256x256.png"    >/dev/null
    sips -z 512 512   "docs/logo.png" --out "$ICONSET_DIR/icon_256x256@2x.png" >/dev/null
    sips -z 512 512   "docs/logo.png" --out "$ICONSET_DIR/icon_512x512.png"    >/dev/null
    sips -z 1024 1024 "docs/logo.png" --out "$ICONSET_DIR/icon_512x512@2x.png" >/dev/null
    iconutil -c icns "$ICONSET_DIR" -o "icon.icns"
    rm -rf "$ICONSET_DIR"
else
    echo "Skipping icon.icns generation (requires docs/logo.png, sips, and iconutil)."
fi

# Build .app bundle via checked-in TrueHour.spec
echo "Running PyInstaller with TrueHour.spec..."
"$VENV_PY" -O -m PyInstaller --noconfirm --clean TrueHour.spec

if [ -d "dist/TrueHour.app" ]; then
    echo "Moving TrueHour.app bundle to project root..."
    rm -rf ./TrueHour.app
    mv "dist/TrueHour.app" ./TrueHour.app
    echo "Cleaning up temporary build folders..."
    rm -rf build dist
    if [ -z "${MACOS_SIGN_IDENTITY:-}" ] && command -v codesign >/dev/null 2>&1; then
        echo "Applying ad-hoc signature to ./TrueHour.app..."
        codesign --force --deep --sign - ./TrueHour.app || true
    fi
    if [ "$MAKE_DMG" -eq 1 ]; then
        bash packaging/macos/create_dmg.sh --app ./TrueHour.app
    fi
    echo "----------------------------------------"
    echo "Build Complete!"
    echo "Your macOS App Bundle is ready: ./TrueHour.app"
    echo "To also package a drag-and-drop .dmg + .zip, run: ./build_onedir.sh --dmg"
    echo "If macOS Gatekeeper blocks a transferred copy, run:"
    echo "  xattr -cr TrueHour.app"
    echo "----------------------------------------"
else
    echo "Error: App bundle dist/TrueHour.app was not created." >&2
    exit 1
fi
