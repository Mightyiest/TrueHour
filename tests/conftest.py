import os
import sys
from pathlib import Path
import pytest

# Ensure project root is on sys.path
PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import config  # noqa: E402


@pytest.fixture(autouse=True)
def isolate_test_environment(tmp_path, monkeypatch):
    """
    Globally isolates LOCALAPPDATA, APPDATA, and HOME for all pytest executions,
    preventing any test from reading or overwriting user profile data on Windows or macOS.
    """
    test_appdata = str(tmp_path / "AppDataLocal")
    test_home = str(tmp_path / "Home")
    os.makedirs(test_appdata, exist_ok=True)
    os.makedirs(test_home, exist_ok=True)
    monkeypatch.setenv("LOCALAPPDATA", test_appdata)
    monkeypatch.setenv("APPDATA", test_appdata)
    monkeypatch.setenv("HOME", test_home)
    monkeypatch.delenv("TRUEHOUR_DATA_DIR", raising=False)
    config.invalidate_app_data_dir_cache()
    yield
    config.invalidate_app_data_dir_cache()
