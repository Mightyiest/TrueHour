"""
Cross-platform macOS compatibility regression tests.
Designed to run cleanly on both Windows (via mocks) and macOS.
"""

import hashlib
import json
import os
import sys
import threading
import time
import types
import zipfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_macos_auto_excluded_app_and_trailing_slash_stripping():
    """Verify .app and trailing '/' stripping plus truehour.app self-exclusion."""
    import tracker

    orig_loaded = tracker._auto_excluded_loaded
    orig_exes = set(tracker._AUTO_EXCLUDED_EXES)
    try:
        tracker._auto_excluded_loaded = True
        tracker._AUTO_EXCLUDED_EXES = {"finder", "dock", "loginwindow", "screensaverengine"}

        assert tracker._is_auto_excluded("/Applications/TrueHour.app") is True
        assert tracker._is_auto_excluded("/Applications/TrueHour.app/") is True
        assert tracker._is_auto_excluded("/System/Library/CoreServices/Finder.app") is True
        assert tracker._is_auto_excluded("/System/Library/CoreServices/Finder.app/") is True
        assert tracker._is_auto_excluded("/System/Library/CoreServices/Dock.app/") is True
        assert tracker._is_auto_excluded("/Applications/Visual Studio Code.app") is False
    finally:
        tracker._auto_excluded_loaded = orig_loaded
        tracker._AUTO_EXCLUDED_EXES = orig_exes


def test_macos_distraction_matching_strips_app_and_trailing_slash():
    """Verify distraction auto-pause matches macOS .app paths with or without trailing slash."""
    from tracker import AppTracker

    t = AppTracker(poll_interval=0.01, min_track_seconds=0)
    t.enable_distraction_auto_pause = True
    t.distraction_apps = ["discord.app", "google chrome"]

    with patch(
        "tracker.get_foreground_app_info",
        return_value=("Visual Studio Code", "/Applications/Visual Studio Code.app"),
    ):
        t.start(session_name="macOS Distraction Test")
        time.sleep(0.05)
        assert not t.paused
        assert not t._distraction_paused

        with patch(
            "tracker.get_foreground_app_info",
            return_value=("Discord", "/Applications/Discord.app/"),
        ):
            time.sleep(0.05)
            assert t.paused
            assert t._distraction_paused

        with patch(
            "tracker.get_foreground_app_info",
            return_value=("Visual Studio Code", "/Applications/Visual Studio Code.app"),
        ):
            time.sleep(0.05)
            assert not t.paused
            assert not t._distraction_paused

        t.stop()


def test_secure_time_sleep_wake_rebase_without_holding_lock():
    """Verify sleep/wake rebase succeeds and does NOT hold detector._lock during network I/O."""
    from secure_time import TimeTamperDetector

    detector = TimeTamperDetector()
    detector.monotonic_start = 1000.0
    detector.system_start = 1000.0
    detector.last_monotonic = 1000.0
    detector.last_system = 1000.0
    detector.network_time_offset = 0.0
    detector.last_network_sync = 1600.0

    lock_was_free_during_network_call = []

    def fake_get_network_time(timeout=5):
        # Probe from a second thread because self._lock is an RLock (reentrant on same thread)
        result = []

        def probe():
            acquired = detector._lock.acquire(blocking=False)
            if acquired:
                detector._lock.release()
            result.append(acquired)

        th = threading.Thread(target=probe)
        th.start()
        th.join(timeout=2.0)
        lock_was_free_during_network_call.append(result[0] if result else False)
        return 0.0

    with patch.object(detector, "get_network_time", side_effect=fake_get_network_time), \
         patch("secure_time._get_monotonic_time", return_value=1001.0, create=True), \
         patch("time.monotonic", return_value=1001.0), \
         patch("time.time", return_value=1601.0):
        res = detector.validate_and_record("VS Code", 1.0)

    assert lock_was_free_during_network_call == [True]
    assert res["integrity_status"] == "VALID"
    assert detector.trust_score == 100
    assert detector.system_start == pytest.approx(1600.0)


def test_about_dialog_open_legal_generates_valid_file_uri():
    """Verify AboutDialog.open_legal() resolves about_legal.html and opens a valid file:// URI."""
    from PyQt6.QtWidgets import QApplication
    from dialogs.about_dialog import AboutDialog

    app = QApplication.instance() or QApplication([])
    dlg = AboutDialog(parent=None, theme_style="light")
    try:
        opened_urls = []
        with patch("webbrowser.open", side_effect=lambda u: opened_urls.append(u) or True):
            dlg._open_legal()

        assert len(opened_urls) == 1
        uri = opened_urls[0]
        assert uri.startswith("file://")
        assert not uri.startswith("file:////")
        assert uri.endswith("about_legal.html")
    finally:
        dlg.close()
        dlg.deleteLater()
        app.processEvents()


def test_config_get_app_data_root_darwin_and_legacy_fallback(tmp_path, monkeypatch):
    """Verify darwin data dir uses ~/Library/Application Support/TrueHour with ~/TrueHour fallback."""
    import config

    fake_home = tmp_path / "mac_user"
    fake_home.mkdir()

    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.delenv("TRUEHOUR_DATA_DIR", raising=False)
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setattr(os.path, "expanduser", lambda p: str(fake_home) if p == "~" else p)

    # 1. Fresh macOS install -> ~/Library/Application Support/TrueHour
    root_fresh = Path(config.get_app_data_root())
    expected_mac = fake_home / "Library" / "Application Support" / "TrueHour"
    assert root_fresh == expected_mac
    assert expected_mac.is_dir()

    # 2. Legacy macOS install (~/TrueHour populated, ~/Library/Application Support/TrueHour absent)
    fake_home_legacy = tmp_path / "mac_legacy_user"
    legacy_dir = fake_home_legacy / "TrueHour"
    legacy_dir.mkdir(parents=True)
    (legacy_dir / "profiles.json").write_text('{"active_profile": "Default"}', encoding="utf-8")

    monkeypatch.setenv("HOME", str(fake_home_legacy))
    monkeypatch.setattr(os.path, "expanduser", lambda p: str(fake_home_legacy) if p == "~" else p)

    root_legacy = Path(config.get_app_data_root())
    assert root_legacy == legacy_dir


def test_theme_qss_quotes_checkmark_url_for_spaces():
    """Verify theme QSS quotes url(\"CHECKMARK_PATH\") so paths with spaces (Application Support) work."""
    import theme

    for style in ("light", "modern-dark", "classic-dark"):
        qss = theme.get_qss_style(style)
        assert 'url("CHECKMARK_PATH")' in qss
        rendered = qss.replace(
            "CHECKMARK_PATH",
            "/Users/test/Library/Application Support/TrueHour/checkmark.png",
        )
        assert 'url("/Users/test/Library/Application Support/TrueHour/checkmark.png")' in rendered


def test_config_send_to_trash_darwin_uses_nsfilemanager_and_never_unlinks_on_failure(
    tmp_path, monkeypatch
):
    """Verify darwin send_to_trash uses NSFileManager and NEVER falls back to permanent os.remove."""
    import config

    target = tmp_path / "session_to_trash.json"
    target.write_text("{}", encoding="utf-8")

    monkeypatch.setattr(sys, "platform", "darwin")

    # 1. Success path via NSFileManager
    mock_mgr = MagicMock()
    mock_mgr.trashItemAtURL_resultingItemURL_error_.return_value = (True, None)
    mock_nsfilemanager = MagicMock()
    mock_nsfilemanager.defaultManager.return_value = mock_mgr
    mock_nsurl = MagicMock()
    mock_nsurl.fileURLWithPath_.return_value = "file:///mock/url"

    fake_foundation = types.ModuleType("Foundation")
    fake_foundation.NSFileManager = mock_nsfilemanager
    fake_foundation.NSURL = mock_nsurl

    with patch.dict(sys.modules, {"Foundation": fake_foundation}), \
         patch("os.remove") as mock_remove:
        assert config.send_to_trash(str(target)) is True
        mock_nsurl.fileURLWithPath_.assert_called_once()
        mock_mgr.trashItemAtURL_resultingItemURL_error_.assert_called_once()
        mock_remove.assert_not_called()

    # 2. Failure path: must return False and MUST NOT call os.remove
    mock_mgr_fail = MagicMock()
    mock_mgr_fail.trashItemAtURL_resultingItemURL_error_.side_effect = RuntimeError("trash failed")
    mock_nsfilemanager_fail = MagicMock()
    mock_nsfilemanager_fail.defaultManager.return_value = mock_mgr_fail

    fake_foundation_fail = types.ModuleType("Foundation")
    fake_foundation_fail.NSFileManager = mock_nsfilemanager_fail
    fake_foundation_fail.NSURL = mock_nsurl

    with patch.dict(sys.modules, {"Foundation": fake_foundation_fail}), \
         patch("os.remove") as mock_remove:
        assert config.send_to_trash(str(target)) is False
        mock_remove.assert_not_called()
        assert target.exists()


def test_crypto_get_secure_key_darwin_uses_ioplatformuuid(monkeypatch):
    """Verify _get_secure_key() on darwin derives key from IOPlatformUUID."""
    import crypto

    fake_uuid = "11111111-2222-3333-4444-555555555555"
    mock_proc = MagicMock()
    mock_proc.returncode = 0
    mock_proc.stdout = f'    "IOPlatformUUID" = "{fake_uuid}"\n'

    crypto._get_darwin_machine_id.cache_clear()
    try:
        monkeypatch.setattr(sys, "platform", "darwin")
        with patch("crypto.subprocess.run", return_value=mock_proc):
            key = crypto._get_secure_key("seed-abc")

        expected = hashlib.sha256(f"seed-abc:{fake_uuid}".encode("utf-8")).hexdigest()
        assert key == expected
    finally:
        crypto._get_darwin_machine_id.cache_clear()


def test_backup_manager_excludes_ds_store_and_blocks_backslash_zip_slip(tmp_path):
    """Verify backup_workspace excludes .DS_Store/._* and import rejects backslash Zip Slip."""
    from core.backup_manager import backup_workspace, import_settings, import_workspace

    root_dir = tmp_path / "workspace_root"
    prof_dir = root_dir / "profiles" / "Default"
    (prof_dir / "sessions").mkdir(parents=True)
    (prof_dir / "sessions" / "session_1.json").write_text('{"name": "ok"}', encoding="utf-8")
    (prof_dir / "app_settings.json").write_text('{"business_name": "MacCo"}', encoding="utf-8")
    (prof_dir / ".DS_Store").write_bytes(b"macos finder metadata")
    (prof_dir / "._app_settings.json").write_bytes(b"appledouble resource fork")
    (root_dir / ".DS_Store").write_bytes(b"root ds store")
    (root_dir / "profiles.json").write_text(
        json.dumps({"active_profile": "Default", "profiles": ["Default"]}),
        encoding="utf-8",
    )

    zip_file = str(tmp_path / "mac_workspace.truehour")
    with patch("core.backup_manager.get_app_data_root", return_value=str(root_dir)):
        assert backup_workspace(zip_file) is True

    with zipfile.ZipFile(zip_file, "r") as zf:
        names = zf.namelist()
        assert not any(n.endswith(".DS_Store") or "/._" in n or n.startswith("._") for n in names)
        assert "profiles/Default/sessions/session_1.json" in names

    # Backslash Zip Slip rejection in import_settings and import_workspace
    evil_zip = str(tmp_path / "evil_backslash.truehour")
    with zipfile.ZipFile(evil_zip, "w") as zf:
        zf.writestr("..\\escaped.txt", "pwned")

    restore_root = tmp_path / "restore_root"
    restore_root.mkdir()
    with patch("core.backup_manager.get_app_data_root", return_value=str(restore_root)):
        assert import_settings(evil_zip, "Default") == "error"
        res_ws = import_workspace(evil_zip)
        assert res_ws["status"] == "error"

    assert not (tmp_path / "escaped.txt").exists()


def test_shell_scripts_lf_endings_and_clean_packaging():
    """Verify macOS shell scripts have pure LF line endings and no broken/stale commands."""
    for script_name in ("run.sh", "build.sh", "build_onedir.sh", "packaging/macos/create_dmg.sh"):
        script_path = PROJECT_ROOT / script_name
        raw = script_path.read_bytes()
        assert raw.startswith(b"#!/bin/bash\n"), f"{script_name} must start with LF shebang"
        assert b"\r" not in raw, f"{script_name} must not contain CRLF (\\r) bytes"
        assert b"pyobjc-framework-AppKit" not in raw, f"{script_name} references non-existent PyPI package"
        assert b"telemetry_config.py" not in raw, f"{script_name} contains stale telemetry_config.py"


def test_macos_dmg_packaging_and_workflow_assets():
    """Verify DMG packager, entitlements plist, and GitHub Actions Intel/ARM workflow."""
    import plistlib

    entitlements_path = PROJECT_ROOT / "packaging" / "macos" / "entitlements.plist"
    assert entitlements_path.exists()
    entitlements = plistlib.loads(entitlements_path.read_bytes())
    assert entitlements.get("com.apple.security.cs.allow-unsigned-executable-memory") is True
    assert entitlements.get("com.apple.security.cs.disable-library-validation") is True

    create_dmg_text = (PROJECT_ROOT / "packaging" / "macos" / "create_dmg.sh").read_text(encoding="utf-8")
    for required_cmd in ("ditto", "hdiutil", "codesign", "How to Open TrueHour.txt"):
        assert required_cmd in create_dmg_text

    workflow_path = PROJECT_ROOT / ".github" / "workflows" / "build-macos.yml"
    assert workflow_path.exists()
    workflow_bytes = workflow_path.read_bytes()
    assert b"\r" not in workflow_bytes
    workflow_text = workflow_bytes.decode("utf-8")
    assert "macos-15-intel" in workflow_text
    assert "x86_64" in workflow_text
    assert "arm64" in workflow_text
    assert "packaging/macos/create_dmg.sh" in workflow_text
