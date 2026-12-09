#!/bin/bash
# TrueHour macOS Installer (.dmg) & Portable (.zip) Packager
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
cd "$ROOT_DIR"

APP_PATH="./TrueHour.app"
VERSION=""
ARCH="$(uname -m)"
OUT_DIR="./release-artifacts"
SKIP_SIGN=0

while [ "$#" -gt 0 ]; do
    case "$1" in
        --app)
            APP_PATH="$2"
            shift 2
            ;;
        --version)
            VERSION="$2"
            shift 2
            ;;
        --arch)
            ARCH="$2"
            shift 2
            ;;
        --out-dir)
            OUT_DIR="$2"
            shift 2
            ;;
        --skip-sign)
            SKIP_SIGN=1
            shift
            ;;
        *)
            echo "Unknown option: $1" >&2
            exit 1
            ;;
    esac
done

if [ ! -d "$APP_PATH" ]; then
    echo "Error: App bundle not found at $APP_PATH" >&2
    exit 1
fi

if [ -z "$VERSION" ]; then
    PYTHON_CMD="python3"
    command -v python3 >/dev/null 2>&1 || PYTHON_CMD="python"
    VERSION="$("$PYTHON_CMD" -c "import version; print(version.__version__)")"
fi

ENTITLEMENTS="$ROOT_DIR/packaging/macos/entitlements.plist"
mkdir -p "$OUT_DIR"

if [ "$SKIP_SIGN" -eq 0 ] && command -v codesign >/dev/null 2>&1; then
    if [ -n "${MACOS_SIGN_IDENTITY:-}" ]; then
        echo "Signing app bundle with Developer ID: $MACOS_SIGN_IDENTITY"
        while IFS= read -r -d '' file; do
            codesign --force --options runtime --timestamp --entitlements "$ENTITLEMENTS" --sign "$MACOS_SIGN_IDENTITY" "$file"
        done < <(find "$APP_PATH/Contents" -type f \( -name "*.so" -o -name "*.dylib" -o -perm -111 \) -print0)
        codesign --force --options runtime --timestamp --entitlements "$ENTITLEMENTS" --sign "$MACOS_SIGN_IDENTITY" "$APP_PATH"
    else
        echo "Ad-hoc signing app bundle (free, no Apple Developer certificate required)..."
        codesign --force --deep --sign - "$APP_PATH"
    fi
    codesign --verify --deep --strict --verbose=2 "$APP_PATH"
fi

STAGING_DIR="$(mktemp -d "${TMPDIR:-/tmp}/truehour-dmg-XXXXXX")"
trap 'rm -rf "$STAGING_DIR"' EXIT

ditto "$APP_PATH" "$STAGING_DIR/TrueHour.app"
ln -s /Applications "$STAGING_DIR/Applications"

cat > "$STAGING_DIR/How to Open TrueHour.txt" <<'EOF'
How to Install & Open TrueHour on Mac
=====================================

1. Drag the "TrueHour" app icon onto the "Applications" folder shortcut
   right next to it in this window.

2. Open Finder -> Applications, and find "TrueHour".

3. First-time launch (no Terminal required!):
   Because this free release is not notarized with a paid Apple Developer
   account, macOS will ask you to confirm once before opening it:

   - On macOS 12 - 14 (Monterey, Ventura, Sonoma):
     Right-click (or hold Control and click) "TrueHour" -> click "Open"
     -> click "Open" again in the popup.

   - On macOS 15 Sequoia or newer:
     Double-click "TrueHour" -> click "Done" -> open System Settings ->
     Privacy & Security -> scroll down to the Security section -> click
     "Open Anyway" next to TrueHour -> confirm with your password/Touch ID.

4. After that one-time step, TrueHour opens normally every time.
   Core tracking needs zero Accessibility or Screen Recording permissions.
EOF

DMG_NAME="TrueHour-${VERSION}-macos-${ARCH}.dmg"
ZIP_NAME="TrueHour-${VERSION}-macos-${ARCH}.zip"
DMG_PATH="$OUT_DIR/$DMG_NAME"
ZIP_PATH="$OUT_DIR/$ZIP_NAME"

rm -f "$DMG_PATH" "$ZIP_PATH"

echo "Creating DMG installer: $DMG_PATH"
hdiutil create \
    -volname "TrueHour ${VERSION}" \
    -srcfolder "$STAGING_DIR" \
    -ov \
    -format UDZO \
    "$DMG_PATH"

if [ "$SKIP_SIGN" -eq 0 ] && [ -n "${MACOS_SIGN_IDENTITY:-}" ] && command -v codesign >/dev/null 2>&1; then
    codesign --force --timestamp --sign "$MACOS_SIGN_IDENTITY" "$DMG_PATH"
fi

if [ -n "${APPLE_ID:-}" ] && [ -n "${APPLE_APP_PASSWORD:-}" ] && [ -n "${APPLE_TEAM_ID:-}" ] && command -v xcrun >/dev/null 2>&1; then
    echo "Submitting DMG for Apple notarization..."
    xcrun notarytool submit "$DMG_PATH" \
        --apple-id "$APPLE_ID" \
        --password "$APPLE_APP_PASSWORD" \
        --team-id "$APPLE_TEAM_ID" \
        --wait
    xcrun stapler staple "$DMG_PATH"
fi

echo "Creating portable ZIP archive: $ZIP_PATH"
ditto -c -k --sequesterRsrc --keepParent "$APP_PATH" "$ZIP_PATH"

if command -v shasum >/dev/null 2>&1; then
    (
        cd "$OUT_DIR"
        shasum -a 256 "$DMG_NAME" "$ZIP_NAME" > "SHA256SUMS-macos-${ARCH}.txt"
    )
fi

echo "Done! Created:"
echo "  DMG: $DMG_PATH"
echo "  ZIP: $ZIP_PATH"
