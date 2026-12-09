#!/bin/bash
# TrueHour macOS Launcher
set -euo pipefail

cd "$(dirname "$0")"

# Prefer project virtual environment if present
PYTHON_CMD=""
if [ -x ".venv/bin/python" ]; then
    PYTHON_CMD=".venv/bin/python"
elif [ -x "venv/bin/python" ]; then
    PYTHON_CMD="venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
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
    echo "Create a virtual environment with Python 3.9+ (e.g., brew install python)." >&2
    exit 1
fi

echo "Launching TrueHour..."
exec "$PYTHON_CMD" app.py "$@"
