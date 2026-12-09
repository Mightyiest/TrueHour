"""
TrueHour — App info resolver.
Extracts friendly display names, bundle metadata, and icons from executables and macOS app bundles.
"""

import contextlib
import logging
import os
import platform
import plistlib
import sys
from functools import lru_cache

SYSTEM = platform.system()

if SYSTEM == "Windows":
    import win32gui
    import win32ui
    import win32api
    import win32con
    import win32process

from config import get_app_data_dir, DynamicPath

# Configure logging for security events
logger = logging.getLogger(__name__)
logger.setLevel(logging.WARNING)
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    )
    logger.addHandler(handler)

_name_cache = {}
OVERRIDES_FILE = DynamicPath(
    lambda: os.path.join(get_app_data_dir(), "name_overrides.txt")
)
_NAME_OVERRIDES = {}
_name_overrides_loaded = False
_appkit_missing_logged = False

_KNOWN_BUNDLE_VENDORS = {
    "adobe": "Adobe",
    "jetbrains": "JetBrains",
    "microsoft": "Microsoft",
    "apple": "Apple",
    "autodesk": "Autodesk",
    "github": "GitHub",
    "figma": "Figma",
    "google": "Google",
    "mozilla": "Mozilla",
    "tinyspeck": "Slack",
    "hnc": "Discord",
    "zoom": "Zoom",
    "atlassian": "Atlassian",
    "notion": "Notion",
    "obsidian": "Obsidian",
    "docker": "Docker",
    "sublimetext": "Sublime HQ",
    "blenderfoundation": "Blender",
}


@contextlib.contextmanager
def _autorelease_pool():
    """Wrap PyObjC/AppKit calls in an NSAutoreleasePool when available on macOS."""
    try:
        # pyrefly: ignore [missing-import]
        import objc

        if hasattr(objc, "autorelease_pool"):
            with objc.autorelease_pool():
                yield
            return
    except Exception:
        pass
    yield


def _is_macos_screen_locked() -> bool:
    """Return True if the macOS desktop session is currently locked."""
    try:
        # pyrefly: ignore [missing-import]
        from Quartz import CGSessionCopyCurrentDictionary

        session_dict = CGSessionCopyCurrentDictionary()
        if session_dict and bool(session_dict.get("CGSSessionScreenIsLocked", False)):
            return True
    except Exception:
        pass
    return False


def _get_macos_bundle_path(exe_path: str) -> str:
    """Resolve an executable or bundle path to its enclosing .app bundle directory."""
    if not exe_path:
        return ""
    cleaned = exe_path.rstrip("/\\")
    if cleaned.lower().endswith(".app"):
        return cleaned
    parts = cleaned.split("/")
    for idx, part in enumerate(parts):
        if part.lower().endswith(".app"):
            return "/".join(parts[: idx + 1])
    return ""


@lru_cache(maxsize=512)
def _read_macos_info_plist(exe_path: str) -> dict:
    """Read Contents/Info.plist for a macOS .app bundle using stdlib plistlib."""
    bundle_path = _get_macos_bundle_path(exe_path)
    if not bundle_path:
        return {}
    plist_path = os.path.join(bundle_path, "Contents", "Info.plist")
    if not os.path.isfile(plist_path):
        return {}
    try:
        with open(plist_path, "rb") as f:
            data = plistlib.load(f)
            return data if isinstance(data, dict) else {}
    except Exception as e:
        logger.debug(f"Failed to parse Info.plist for {exe_path}: {e}")
        return {}


def _extract_vendor_from_bundle_id(bundle_id: str):
    """Extract a readable company/vendor name from a reverse-DNS CFBundleIdentifier."""
    if not bundle_id or not isinstance(bundle_id, str):
        return None
    parts = [p.strip().lower() for p in bundle_id.split(".") if p.strip()]
    if len(parts) < 2:
        return None
    # Typical format: com.adobe.Photoshop, io.github.foo, org.mozilla.firefox
    vendor_token = parts[1]
    if vendor_token in _KNOWN_BUNDLE_VENDORS:
        return _KNOWN_BUNDLE_VENDORS[vendor_token]
    # Handle 3-part country TLDs like co.uk.vendor.app
    if vendor_token in ("co", "org", "com", "net") and len(parts) >= 3:
        vendor_token = parts[2]
        if vendor_token in _KNOWN_BUNDLE_VENDORS:
            return _KNOWN_BUNDLE_VENDORS[vendor_token]
    return vendor_token.replace("-", " ").replace("_", " ").title()


def _format_macos_category(cat_type: str):
    """Convert 'public.app-category.developer-tools' -> 'developer-tools'."""
    if not cat_type or not isinstance(cat_type, str):
        return None
    cleaned = cat_type.strip().lower()
    prefix = "public.app-category."
    if cleaned.startswith(prefix):
        cleaned = cleaned[len(prefix) :]
    return cleaned or None


def _get_self_macos_path(active_app) -> str:
    """Return the real .app bundle or executable path for our own macOS process."""
    try:
        bundle_url = active_app.bundleURL()
        if bundle_url is not None:
            path = bundle_url.path()
            if path:
                return str(path)
    except Exception:
        pass
    try:
        if getattr(sys, "frozen", False):
            # pyrefly: ignore [missing-import]
            from Foundation import NSBundle

            bundle_path = NSBundle.mainBundle().bundlePath()
            if bundle_path:
                return str(bundle_path)
    except Exception:
        pass
    try:
        exe_url = active_app.executableURL()
        if exe_url is not None:
            path = exe_url.path()
            if path:
                return str(path)
    except Exception:
        pass
    return sys.executable or ""


def _load_name_overrides(force=True):
    global _name_overrides_loaded
    if _name_overrides_loaded and not force:
        return
    _NAME_OVERRIDES.clear()
    _name_cache.clear()
    if not os.path.exists(OVERRIDES_FILE):
        try:
            override_dir = os.path.dirname(OVERRIDES_FILE)
            if override_dir:
                os.makedirs(override_dir, exist_ok=True)
            with open(OVERRIDES_FILE, "w", encoding="utf-8") as f:
                f.write(
                    "# Add your custom app name overrides here. Format: appname=Friendly Name\n"
                )
                f.write(
                    "# Examples: chrome=Google Chrome  |  code=VS Code  |  com.microsoft.vscode=VS Code\n"
                )
        except OSError as e:
            logger.warning(f"Failed to create name overrides file: {e}")
    else:
        try:
            with open(OVERRIDES_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and "=" in line and not line.startswith("#"):
                        k, v = line.split("=", 1)
                        _NAME_OVERRIDES[k.strip().lower()] = v.strip()
        except (OSError, IOError) as e:
            logger.warning(f"Failed to read name overrides file: {e}")
    _name_overrides_loaded = True


def get_foreground_app_info():
    """Return (friendly_name, exe_path) for the current foreground window."""
    global _appkit_missing_logged
    _load_name_overrides(force=False)
    if SYSTEM == "Darwin":
        # macOS Implementation using native AppKit (frontmostApplication)
        try:
            with _autorelease_pool():
                if _is_macos_screen_locked():
                    return "[Idle]", ""

                try:
                    # pyrefly: ignore [missing-import]
                    from AppKit import NSWorkspace
                except ImportError as e:
                    if not _appkit_missing_logged:
                        _appkit_missing_logged = True
                        logger.warning(
                            f"PyObjC AppKit unavailable on macOS; foreground tracking disabled: {e}"
                        )
                    return "[Idle]", ""

                active_app = NSWorkspace.sharedWorkspace().frontmostApplication()
                if not active_app:
                    return "[Idle]", ""

                # Resolve bundle path (preferred for .app bundles) or executable path
                exe_path = ""
                try:
                    bundle_url = active_app.bundleURL()
                    if bundle_url is not None and bundle_url.path():
                        exe_path = str(bundle_url.path())
                except Exception:
                    pass
                if not exe_path:
                    try:
                        exe_url = active_app.executableURL()
                        if exe_url is not None and exe_url.path():
                            exe_path = str(exe_url.path())
                    except Exception:
                        pass

                # Check if active app is our own process
                try:
                    if active_app.processIdentifier() == os.getpid():
                        return "TrueHour", _get_self_macos_path(active_app)
                except Exception:
                    pass

                raw_name = active_app.localizedName()
                friendly = str(raw_name).strip() if raw_name else "[Idle]"
                if not friendly:
                    friendly = "[Idle]"

                bundle_id = ""
                try:
                    bid = active_app.bundleIdentifier()
                    if bid:
                        bundle_id = str(bid).strip().lower()
                except Exception:
                    pass

                # Match against name overrides: friendly name, .app-stripped bundle basename, raw basename, or bundle ID
                override_keys = [friendly.lower()]
                if exe_path:
                    base = os.path.basename(exe_path.rstrip("/\\")).lower()
                    if base.endswith(".app"):
                        override_keys.append(base[:-4])
                    if base:
                        override_keys.append(base)
                if bundle_id:
                    override_keys.append(bundle_id)

                for key in override_keys:
                    if key in _NAME_OVERRIDES:
                        friendly = _NAME_OVERRIDES[key]
                        break

                return friendly, exe_path
        except Exception as e:
            logger.warning(f"Error getting foreground app info on macOS: {e}")
            return "[Idle]", ""

    if SYSTEM != "Windows":
        return "[Idle]", ""

    # Windows Implementation
    try:
        hwnd = win32gui.GetForegroundWindow()
        if not hwnd:
            return "[Idle]", ""
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        if pid <= 0:
            return "[Idle]", ""

        # Check if the foreground window belongs to our own TrueHour process
        if pid == os.getpid():
            return "TrueHour", "truehour.exe"

        try:
            import psutil

            proc = psutil.Process(pid)
            try:
                base = proc.name()
                if base.lower().endswith(".exe"):
                    base = base[:-4]
            except Exception:
                base = ""

            try:
                exe_path = proc.exe()
            except (psutil.AccessDenied, psutil.NoSuchProcess, Exception):
                exe_path = ""

            if exe_path:
                friendly = resolve_name(exe_path, base)
                return friendly, exe_path
            elif base:
                friendly = resolve_name("", base)
                return friendly, ""
            return "[Protected System App]", ""
        except (psutil.AccessDenied, psutil.NoSuchProcess):
            return "[Protected System App]", ""
    except Exception as e:
        logger.warning(f"Error getting foreground app info: {e}")
        return "[Idle]", ""


def resolve_name(exe_path, base_name):
    _load_name_overrides(force=False)
    if exe_path in _name_cache:
        return _name_cache[exe_path]
    friendly = None
    key = base_name.lower()
    if key in _NAME_OVERRIDES:
        friendly = _NAME_OVERRIDES[key]
    if not friendly:
        friendly = _get_file_description(exe_path)
    if not friendly:
        friendly = base_name.replace("_", " ").replace("-", " ").title()
    if len(_name_cache) >= 500:
        try:
            del _name_cache[next(iter(_name_cache))]
        except Exception:
            _name_cache.clear()
    _name_cache[exe_path] = friendly
    return friendly


@lru_cache(maxsize=512)
def get_bundle_category(exe_path):
    """Extract normalized LSApplicationCategoryType from a macOS .app bundle Info.plist."""
    if SYSTEM != "Darwin" or not exe_path:
        return None
    plist = _read_macos_info_plist(exe_path)
    return _format_macos_category(plist.get("LSApplicationCategoryType", ""))


@lru_cache(maxsize=512)
def _get_file_description(exe_path):
    """Extract FileDescription from an executable's version info or macOS Info.plist."""
    if SYSTEM == "Darwin":
        if not exe_path:
            return None
        plist = _read_macos_info_plist(exe_path)
        for key in ("CFBundleDisplayName", "CFBundleName", "CFBundleGetInfoString"):
            val = plist.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
        cat = _format_macos_category(plist.get("LSApplicationCategoryType", ""))
        if cat:
            return cat.replace("-", " ")
        return None
    if SYSTEM != "Windows":
        return None
    try:
        lang, codepage = win32api.GetFileVersionInfo(
            exe_path, "\\VarFileInfo\\Translation"
        )[0]
        path = f"\\StringFileInfo\\{lang:04X}{codepage:04X}\\FileDescription"
        desc = win32api.GetFileVersionInfo(exe_path, path)
        if desc and desc.strip():
            return desc.strip()
    except Exception as e:
        logger.debug(f"Failed to get file description for {exe_path}: {e}")
    return None


@lru_cache(maxsize=512)
def get_company_name(exe_path):
    """Extract CompanyName from an executable's version info or macOS Info.plist."""
    if SYSTEM == "Darwin":
        if not exe_path:
            return None
        plist = _read_macos_info_plist(exe_path)
        vendor = _extract_vendor_from_bundle_id(plist.get("CFBundleIdentifier", ""))
        if vendor:
            return vendor
        copyright_str = plist.get("NSHumanReadableCopyright")
        if isinstance(copyright_str, str) and copyright_str.strip():
            return copyright_str.strip()
        return None
    if SYSTEM != "Windows":
        return None
    try:
        lang, codepage = win32api.GetFileVersionInfo(
            exe_path, "\\VarFileInfo\\Translation"
        )[0]
        path = f"\\StringFileInfo\\{lang:04X}{codepage:04X}\\CompanyName"
        desc = win32api.GetFileVersionInfo(exe_path, path)
        if desc and desc.strip():
            return desc.strip()
    except Exception as e:
        logger.debug(f"Failed to get company name for {exe_path}: {e}")
    return None


@lru_cache(maxsize=512)
def get_product_name(exe_path):
    """Extract ProductName from an executable's version info or macOS Info.plist."""
    if SYSTEM == "Darwin":
        if not exe_path:
            return None
        plist = _read_macos_info_plist(exe_path)
        for key in ("CFBundleDisplayName", "CFBundleName"):
            val = plist.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
        cat = _format_macos_category(plist.get("LSApplicationCategoryType", ""))
        if cat:
            return cat.replace("-", " ")
        return None
    if SYSTEM != "Windows":
        return None
    try:
        lang, codepage = win32api.GetFileVersionInfo(
            exe_path, "\\VarFileInfo\\Translation"
        )[0]
        path = f"\\StringFileInfo\\{lang:04X}{codepage:04X}\\ProductName"
        desc = win32api.GetFileVersionInfo(exe_path, path)
        if desc and desc.strip():
            return desc.strip()
    except Exception as e:
        logger.debug(f"Failed to get product name for {exe_path}: {e}")
    return None


@lru_cache(maxsize=512)
def get_icon_image(exe_path: str, size: int = 16):
    if not exe_path:
        return None
    return _extract_icon(exe_path, size)


def _extract_icon(exe_path, size=16):
    try:
        from PIL import Image
    except ImportError:
        return None

    if SYSTEM == "Darwin":
        # macOS Icon Extraction using native Cocoa / AppKit
        if not exe_path or not os.path.exists(exe_path):
            return None
        try:
            with _autorelease_pool():
                # pyrefly: ignore [missing-import]
                from AppKit import NSWorkspace
                import io

                workspace = NSWorkspace.sharedWorkspace()
                ns_image = workspace.iconForFile_(exe_path)
                if ns_image:
                    tiff_data = ns_image.TIFFRepresentation()
                    if not tiff_data:
                        return None
                    img = Image.open(io.BytesIO(bytes(tiff_data))).convert("RGBA")
                    resampler = getattr(Image, "Resampling", Image).LANCZOS
                    return img.resize((size, size), resampler)
        except Exception as e:
            logger.debug(f"Failed to extract icon from {exe_path} on macOS: {e}")
            return None
        return None

    if SYSTEM != "Windows":
        return None

    # Windows Icon Extraction
    large_icons, small_icons = [], []
    screen_dc = None
    mem_dc = None
    bmp = None
    old_bmp = None
    try:
        large_icons, small_icons = win32gui.ExtractIconEx(exe_path, 0, 1)
        if not small_icons and not large_icons:
            return None
        hicon = small_icons[0] if small_icons else large_icons[0]
        screen_dc = win32gui.GetDC(0)
        hdc = win32ui.CreateDCFromHandle(screen_dc)
        mem_dc = hdc.CreateCompatibleDC()
        bmp = win32ui.CreateBitmap()
        bmp.CreateCompatibleBitmap(hdc, size, size)
        old_bmp = mem_dc.SelectObject(bmp)

        brush = win32gui.GetSysColorBrush(win32con.COLOR_WINDOW)
        win32gui.FillRect(mem_dc.GetHandleOutput(), (0, 0, size, size), brush)
        win32gui.DrawIconEx(
            mem_dc.GetHandleOutput(),
            0,
            0,
            hicon,
            size,
            size,
            0,
            None,
            win32con.DI_NORMAL,
        )

        bmp_info = bmp.GetInfo()
        bmp_bits = bmp.GetBitmapBits()
        img = Image.frombuffer(
            "RGBA",
            (bmp_info["bmWidth"], bmp_info["bmHeight"]),
            bmp_bits,
            "raw",
            "BGRA",
            0,
            1,
        )

        # Handle Pillow deprecation
        resampler = getattr(Image, "Resampling", Image).LANCZOS
        return img.resize((size, size), resampler)
    except Exception as e:
        logger.debug(f"Failed to extract icon from {exe_path}: {e}")
        return None
    finally:
        if mem_dc:
            if old_bmp:
                try:
                    mem_dc.SelectObject(old_bmp)
                except Exception:
                    pass
            try:
                mem_dc.DeleteDC()
            except Exception:
                pass
        if bmp:
            try:
                win32gui.DeleteObject(bmp.GetHandle())
            except Exception:
                pass
        if screen_dc:
            try:
                win32gui.ReleaseDC(0, screen_dc)
            except Exception:
                pass
        for icon in large_icons:
            try:
                win32gui.DestroyIcon(icon)
            except Exception:
                pass
        for icon in small_icons:
            try:
                win32gui.DestroyIcon(icon)
            except Exception:
                pass
