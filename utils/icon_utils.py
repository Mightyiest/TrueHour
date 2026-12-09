"""
TrueHour — Icon Utility Functions
Native executable/app-bundle icon extraction and PIL image conversion.
"""

import io
import logging
import os
import sys
from PyQt6.QtCore import QFileInfo, QSize, Qt
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import QFileIconProvider

logger = logging.getLogger(__name__)

_ICON_PROVIDER = None


def _normalize_icon_path(exe_path: str) -> str:
    """Normalize executable path; on macOS walk inner .app/Contents/... paths up to the .app bundle."""
    if not exe_path:
        return ""
    cleaned = exe_path.rstrip("/\\")
    if not cleaned:
        return ""
    if sys.platform == "darwin":
        parts = cleaned.split("/")
        for idx, part in enumerate(parts):
            if part.lower().endswith(".app"):
                bundle_path = "/".join(parts[: idx + 1])
                if bundle_path and os.path.exists(bundle_path):
                    return bundle_path
                break
    return cleaned


def pil_to_pixmap(pil_img):
    """Convert a PIL Image safely to a QPixmap for PyQt6 icon rendering using QImage.fromData."""
    if not pil_img or not hasattr(pil_img, "save"):
        return None
    try:
        try:
            from PIL import Image as _PILImage  # noqa: F401
        except ImportError:
            # PIL is optional; only fail if the object cannot serialize as PNG
            pass
        img_to_save = pil_img
        if (
            hasattr(pil_img, "mode")
            and pil_img.mode not in ("RGB", "RGBA", "L", "LA", "P")
            and hasattr(pil_img, "convert")
        ):
            img_to_save = pil_img.convert("RGBA")
        byte_arr = io.BytesIO()
        img_to_save.save(byte_arr, format="PNG")
        png_bytes = byte_arr.getvalue()
        qim = QImage.fromData(png_bytes)
        if qim.isNull():
            return None
        return QPixmap.fromImage(qim)
    except Exception as e:
        logger.debug("pil_to_pixmap failed: %s", e)
        return None


def get_native_icon_pixmap(exe_path: str, size: int = 16):
    """Retrieve the native system icon for a file/bundle path using a shared QFileIconProvider."""
    global _ICON_PROVIDER
    resolved_path = _normalize_icon_path(exe_path)
    if not resolved_path or not os.path.exists(resolved_path):
        return None
    try:
        if _ICON_PROVIDER is None:
            _ICON_PROVIDER = QFileIconProvider()
        file_info = QFileInfo(resolved_path)
        icon = _ICON_PROVIDER.icon(file_info)
        if icon and not icon.isNull():
            target_size = max(16, size)
            if sys.platform == "darwin":
                # Render crisp 2x Retina physical pixmap and mark DPR=2.0 so logical size stays target_size
                physical_size = target_size * 2
                raw_pix = icon.pixmap(QSize(physical_size, physical_size))
                if not raw_pix.isNull():
                    scaled = raw_pix.scaled(
                        physical_size,
                        physical_size,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                    scaled.setDevicePixelRatio(2.0)
                    return scaled
            else:
                # Request high-res base then scale smoothly to prevent 32px Windows crop
                raw_pix = icon.pixmap(
                    QSize(max(32, target_size * 2), max(32, target_size * 2))
                )
                if not raw_pix.isNull():
                    return raw_pix.scaled(
                        target_size,
                        target_size,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
    except Exception as e:
        logger.debug("Failed to get native icon for %s: %s", exe_path, e)
    return None
