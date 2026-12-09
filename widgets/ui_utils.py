"""
TrueHour — UI Utility Functions
Contains window layout and centering helpers.
"""

from PyQt6.QtWidgets import QApplication


def center_window(win, width: int, height: int):
    """Center a QWidget/QDialog on the primary screen's available geometry."""
    primary = QApplication.primaryScreen()
    if primary is None:
        win.resize(width, height)
        return
    screen = primary.availableGeometry()
    clamped_w = min(width, max(320, screen.width() - 40))
    clamped_h = min(height, max(240, screen.height() - 40))
    win.resize(clamped_w, clamped_h)
    x = screen.x() + (screen.width() - clamped_w) // 2
    y = screen.y() + (screen.height() - clamped_h) // 2
    win.move(x, y)
