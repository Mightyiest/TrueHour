#!/bin/bash
# TrueHour macOS Standalone Packaging Script
# Note: PyInstaller deprecates --onefile with --windowed on macOS because
# a standard --onedir .app bundle is already a single clickable package in Finder
# with faster startup and reliable macOS code-signing behavior.
set -euo pipefail

cd "$(dirname "$0")"

echo "Note: --onefile --windowed is deprecated on macOS; building standard --onedir TrueHour.app bundle via TrueHour.spec..."
exec bash ./build_onedir.sh "$@"
