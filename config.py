import os
import sys
import ssl
import subprocess
import shutil
import json
import logging
import webbrowser
from pathlib import Path

logger = logging.getLogger("TrueHour.Config")


def get_resource_path(rel_path: str) -> str:
    """Resolve read-only bundled assets across PyInstaller bundles (macOS/Windows) and source."""
    repo_root = os.path.dirname(os.path.abspath(__file__))
    candidates = []

    if getattr(sys, "frozen", False):
        mei_dir = getattr(sys, "_MEIPASS", None)
        if mei_dir:
            candidates.append(os.path.join(mei_dir, rel_path))
        exe_dir = os.path.dirname(os.path.abspath(sys.executable))
        if sys.platform == "darwin":
            candidates.append(
                os.path.normpath(os.path.join(exe_dir, "..", "Resources", rel_path))
            )
        candidates.append(os.path.join(exe_dir, rel_path))

    candidates.append(os.path.join(repo_root, rel_path))

    for candidate in candidates:
        if os.path.exists(candidate):
            return candidate
    return candidates[-1]


def get_ssl_context() -> ssl.SSLContext:
    """Return an SSLContext backed by certifi's CA bundle when available."""
    try:
        import certifi

        cafile = certifi.where()
        if cafile and os.path.exists(cafile):
            return ssl.create_default_context(cafile=cafile)
    except Exception:
        pass
    return ssl.create_default_context()


def configure_ssl_cert_env() -> None:
    """Point ssl/requests/httplib2 env vars at certifi's CA bundle if not already configured."""
    try:
        import certifi

        cafile = certifi.where()
        if cafile and os.path.exists(cafile):
            os.environ.setdefault("SSL_CERT_FILE", cafile)
            os.environ.setdefault("REQUESTS_CA_BUNDLE", cafile)
            os.environ.setdefault("HTTPLIB2_CA_CERTS", cafile)
    except Exception:
        pass


def open_in_browser(path_or_url: str) -> bool:
    """Open an HTTP(S)/file URL or local file path in the default web browser."""
    if not path_or_url:
        return False
    try:
        lower = path_or_url.lower()
        if lower.startswith(("http://", "https://", "file://")):
            url = path_or_url
        else:
            url = Path(os.path.abspath(path_or_url)).as_uri()
        return bool(webbrowser.open(url))
    except Exception as e:
        logger.warning("Failed to open browser for %s: %s", path_or_url, e)
        return False


class DynamicPath(os.PathLike):
    def __init__(self, resolver):
        self._resolver = resolver

    def __fspath__(self) -> str:
        return str(self._resolver())

    def __str__(self) -> str:
        return str(self._resolver())

    def __repr__(self) -> str:
        return repr(self._resolver())

    def __eq__(self, other) -> bool:
        if isinstance(other, os.PathLike):
            return str(self) == os.fspath(other)
        if isinstance(other, str):
            return str(self) == other
        return False

    def __hash__(self) -> int:
        return hash(str(self))

    def __len__(self) -> int:
        return len(str(self))

    def __getitem__(self, index):
        return str(self)[index]

    def __add__(self, other) -> str:
        return str(self) + other

    def __radd__(self, other) -> str:
        return other + str(self)


def _dir_has_entries(path: Path) -> bool:
    try:
        return path.is_dir() and any(path.iterdir())
    except Exception:
        return False


def get_app_data_root() -> str:
    override_env = os.environ.get("TRUEHOUR_DATA_DIR")
    if override_env:
        new_path = Path(os.path.expanduser(override_env))
        new_path.mkdir(parents=True, exist_ok=True)
        return str(new_path)

    home = Path(os.path.expanduser("~"))

    if sys.platform == "win32":
        base_env = os.environ.get("LOCALAPPDATA")
        base = Path(base_env) if base_env else home
        new_path = base / "TrueHour"
    elif sys.platform == "darwin":
        mac_path = home / "Library" / "Application Support" / "TrueHour"
        legacy_home_path = home / "TrueHour"
        if not mac_path.exists() and _dir_has_entries(legacy_home_path):
            new_path = legacy_home_path
        else:
            new_path = mac_path
    else:
        xdg_env = os.environ.get("XDG_DATA_HOME")
        xdg_base = Path(os.path.expanduser(xdg_env)) if xdg_env else (home / ".local" / "share")
        posix_path = xdg_base / "TrueHour"
        legacy_home_path = home / "TrueHour"
        if not posix_path.exists() and _dir_has_entries(legacy_home_path):
            new_path = legacy_home_path
        else:
            new_path = posix_path

    new_path.mkdir(parents=True, exist_ok=True)
    return str(new_path)


_cached_app_data_dir = None
_cached_profiles_mtime = None
_legacy_checked = False


def invalidate_app_data_dir_cache():
    global _cached_app_data_dir, _cached_profiles_mtime
    _cached_app_data_dir = None
    _cached_profiles_mtime = None


def get_app_data_dir() -> str:
    global _cached_app_data_dir, _cached_profiles_mtime, _legacy_checked
    root_dir = Path(get_app_data_root())
    profiles_file = root_dir / "profiles.json"

    # Fast path: cache hit based on profiles.json modification time
    try:
        if _cached_app_data_dir is not None and profiles_file.exists():
            mtime = profiles_file.stat().st_mtime
            if mtime == _cached_profiles_mtime:
                return _cached_app_data_dir
    except Exception:
        pass

    # Ensure legacy migration from old FocusLog app to TrueHour root
    if not _legacy_checked:
        _legacy_checked = True
        old_path = root_dir.parent / "FocusLog"
        if old_path.exists() and not profiles_file.exists():
            for file in old_path.glob("*"):
                dest = root_dir / file.name
                if not dest.exists():
                    try:
                        if file.is_dir():
                            shutil.copytree(file, dest)
                        else:
                            shutil.copy2(file, dest)
                    except Exception:
                        pass

    # Load/Initialize profiles.json
    profiles_data = {"active_profile": "Default", "profiles": ["Default"]}
    mtime = 0.0
    if profiles_file.exists():
        try:
            mtime = profiles_file.stat().st_mtime
            with open(profiles_file, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                if (
                    isinstance(loaded, dict)
                    and "active_profile" in loaded
                    and "profiles" in loaded
                ):
                    profiles_data = loaded
        except Exception:
            pass
    else:
        # Create profiles.json on first run
        try:
            with open(profiles_file, "w", encoding="utf-8") as f:
                json.dump(profiles_data, f, indent=4)
            mtime = profiles_file.stat().st_mtime
        except Exception:
            pass

    active_profile = profiles_data.get("active_profile", "Default")
    profile_dir = root_dir / "profiles" / active_profile
    profile_dir.mkdir(parents=True, exist_ok=True)

    # ── Legacy Migration to 'Default' Profile ──
    # If legacy files exist in TrueHour root, move them into TrueHour/profiles/Default on first launch
    if active_profile == "Default" and not getattr(get_app_data_dir, "_default_migrated", False):
        setattr(get_app_data_dir, "_default_migrated", True)
        legacy_files = [
            "app_settings.json",
            "settings.json",
            "tags.json",
            "auto_excluded_apps.txt",
            "truehour.db",
        ]
        legacy_dirs = ["sessions", "autosave", "qr_codes"]

        # Check if legacy files exist in root
        has_legacy = any((root_dir / f).exists() for f in legacy_files + legacy_dirs)
        if has_legacy:
            for filename in legacy_files:
                src = root_dir / filename
                dst = profile_dir / filename
                if src.exists() and not dst.exists():
                    try:
                        shutil.move(str(src), str(dst))
                    except Exception:
                        pass
            for dirname in legacy_dirs:
                src = root_dir / dirname
                dst = profile_dir / dirname
                if src.exists() and not dst.exists():
                    try:
                        shutil.move(str(src), str(dst))
                    except Exception:
                        pass

    _cached_app_data_dir = str(profile_dir)
    _cached_profiles_mtime = mtime
    return _cached_app_data_dir


def open_file(path: str) -> bool:
    """Open a file or folder using the default system handler in a cross-platform manner."""
    if sys.platform == "win32":
        os.startfile(path)
        return True
    elif sys.platform == "darwin":
        target = (
            path
            if path.lower().startswith(("http://", "https://", "file://"))
            else os.path.abspath(path)
        )
        subprocess.Popen(["open", "--", target])
        return True
    else:
        subprocess.Popen(["xdg-open", path])
        return True


def send_to_trash(path: str) -> bool:
    """Move a file to the system's recycle bin/trash in a cross-platform manner."""
    if not os.path.exists(path):
        return False

    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes

            class SHFILEOPSTRUCTW(ctypes.Structure):
                _fields_ = [
                    ("hwnd", wintypes.HWND),
                    ("wFunc", wintypes.UINT),
                    ("pFrom", wintypes.LPCWSTR),
                    ("pTo", wintypes.LPCWSTR),
                    ("fFlags", wintypes.USHORT),
                    ("fAnyOperationsAborted", wintypes.BOOL),
                    ("hNameMappings", wintypes.LPVOID),
                    ("lpszProgressTitle", wintypes.LPCWSTR),
                ]

            FO_DELETE = 3
            FOF_ALLOWUNDO = 0x0040
            FOF_NOCONFIRMATION = 0x0010
            FOF_NOERRORUI = 0x0400

            abs_path = os.path.abspath(path)
            path_dn = abs_path + "\0\0"

            fileop = SHFILEOPSTRUCTW()
            fileop.hwnd = None
            fileop.wFunc = FO_DELETE
            fileop.pFrom = path_dn
            fileop.pTo = None
            fileop.fFlags = FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_NOERRORUI

            shell32 = ctypes.windll.shell32
            result = shell32.SHFileOperationW(ctypes.byref(fileop))
            if result == 0:
                return True
        except Exception as e:
            print(f"[TrueHour] Windows Recycle Bin failed: {e}")

    elif sys.platform == "darwin":
        try:
            from Foundation import NSFileManager, NSURL

            abs_path = os.path.abspath(path)
            url = NSURL.fileURLWithPath_(abs_path)
            fm = NSFileManager.defaultManager()
            result = fm.trashItemAtURL_resultingItemURL_error_(url, None, None)
            if isinstance(result, tuple):
                success = bool(result[0])
                error = result[2] if len(result) > 2 else None
            else:
                success = bool(result)
                error = None
            if success:
                return True
            logger.warning("macOS Trash failed for %s: %s", abs_path, error)
            return False
        except Exception as e:
            logger.warning("macOS Trash failed for %s: %s", path, e)
            return False

    # Cross-platform fallback
    elif sys.platform.startswith("linux"):
        # Try GNOME/Ubuntu standard 'gio trash'
        try:
            abs_path = os.path.abspath(path)
            res = subprocess.run(
                ["gio", "trash", abs_path], capture_output=True, text=True
            )
            if res.returncode == 0:
                return True
        except Exception:
            pass

        # Try 'trash-put' from trash-cli
        try:
            abs_path = os.path.abspath(path)
            res = subprocess.run(
                ["trash-put", abs_path], capture_output=True, text=True
            )
            if res.returncode == 0:
                return True
        except Exception:
            pass

        # Pure Python manual fallback: move to ~/.local/share/Trash/files/
        try:
            from datetime import datetime

            home = os.path.expanduser("~")
            trash_files_dir = os.path.join(home, ".local", "share", "Trash", "files")
            trash_info_dir = os.path.join(home, ".local", "share", "Trash", "info")
            os.makedirs(trash_files_dir, exist_ok=True)
            os.makedirs(trash_info_dir, exist_ok=True)

            base_name = os.path.basename(path)
            dest_path = os.path.join(trash_files_dir, base_name)

            # Avoid name collisions in trash
            counter = 1
            name_part, ext_part = os.path.splitext(base_name)
            while os.path.exists(dest_path):
                dest_path = os.path.join(
                    trash_files_dir, f"{name_part}_{counter}{ext_part}"
                )
                counter += 1

            shutil.move(path, dest_path)

            # Write .trashinfo metadata
            info_name = os.path.basename(dest_path) + ".trashinfo"
            info_path = os.path.join(trash_info_dir, info_name)
            deletion_date = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
            from urllib.parse import quote

            escaped_path = quote(os.path.abspath(path))
            with open(info_path, "w", encoding="utf-8") as infof:
                infof.write(
                    f"[Trash Info]\nPath={escaped_path}\nDeletionDate={deletion_date}\n"
                )
            return True
        except Exception as e:
            print(f"[TrueHour] Linux manual trash fallback failed: {e}")

    # Ultimate fallback (permanent deletion)
    try:
        if os.path.exists(path):
            os.remove(path)
            return True
    except Exception as e:
        print(f"[TrueHour] Permanent deletion fallback failed: {e}")
    return False
