from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QVBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QHBoxLayout,
)
from PyQt6.QtCore import Qt, QTimer
from theme import get_qss_style, get_dark_palette, get_light_palette, QSS_FONT_FAMILY


class LoadingDialog(QDialog):
    """
    Elegant, frameless loading overlay following the modern Fluent Design system.
    """

    def __init__(
        self,
        message="Generating Report...",
        parent=None,
        is_dark=False,
        can_cancel=True,
        worker=None,
    ):
        super().__init__(parent)
        self.setWindowTitle("Processing")
        self.setFixedSize(300, 140)

        # Frameless native UI look
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)

        # Robust theme detection
        self.theme_style = "light"
        if parent:
            if hasattr(parent, "theme_style"):
                self.theme_style = parent.theme_style
            elif hasattr(parent, "settings") and isinstance(parent.settings, dict):
                self.theme_style = parent.settings.get(
                    "theme_style",
                    "modern-dark"
                    if parent.settings.get("dark_mode", False)
                    else "light",
                )
            elif hasattr(parent, "dark_mode"):
                self.theme_style = "modern-dark" if parent.dark_mode else "light"

        if is_dark is not None and is_dark is not False:
            if isinstance(is_dark, str):
                self.theme_style = is_dark
            else:
                self.theme_style = "modern-dark" if is_dark else "light"

        is_dark_bool = self.theme_style in ["modern-dark", "classic-dark"]

        # Styling Setup
        self.setObjectName("LoadingDialog")
        if self.theme_style == "classic-dark":
            border_hex = "#333333"
        elif self.theme_style == "modern-dark":
            border_hex = "#2A2A35"
        else:
            border_hex = "#CBD5E1"
        border_qss = f"\nQDialog#LoadingDialog {{ border: 1px solid {border_hex}; border-radius: 8px; }}\n"
        self.setStyleSheet(get_qss_style(self.theme_style) + border_qss)
        self.setPalette(
            get_dark_palette(self.theme_style) if is_dark_bool else get_light_palette()
        )

        self.worker = worker
        self.compiled_report = None
        self.error_message = None
        self._start_timer = QTimer(self)
        self._start_timer.setSingleShot(True)
        self._start_timer.timeout.connect(self._start_worker)
        if self.worker:
            self.worker.status_changed.connect(self.update_status)
            self.worker.finished.connect(self._on_worker_finished)
            self.worker.error.connect(self._on_worker_error)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        # Message Label
        self.label = QLabel(message, self)
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setStyleSheet(
            f"font-family: {QSS_FONT_FAMILY}; font-size: 13px; font-weight: 600; border: none;"
        )
        layout.addWidget(self.label)

        # Infinite Animated Progress Bar
        self.progress = QProgressBar(self)
        self.progress.setRange(0, 0)  # Infinite state
        self.progress.setFixedHeight(6)

        # Apply specific accent colors
        if self.theme_style == "classic-dark":
            accent = "#d1d5db"
            bg_bar = "#333333"
        elif self.theme_style == "modern-dark":
            accent = "#2563EB"
            bg_bar = "#232329"
        else:  # light
            accent = "#0078D4"
            bg_bar = "#E2E8F0"
        self.progress.setStyleSheet(f"""
            QProgressBar {{
                border: none;
                border-radius: 3px;
                background-color: {bg_bar};
            }}
            QProgressBar::chunk {{
                background-color: {accent};
                border-radius: 3px;
            }}
        """)
        layout.addWidget(self.progress)

        # Cancel option
        self.was_cancelled = False
        if can_cancel:
            btn_layout = QHBoxLayout()
            btn_layout.addStretch()
            self.cancel_btn = QPushButton("Cancel", self)
            self.cancel_btn.setObjectName("NormalButton")
            self.cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self.cancel_btn.clicked.connect(self._on_cancel)
            btn_layout.addWidget(self.cancel_btn)
            btn_layout.addStretch()
            layout.addLayout(btn_layout)

    def _on_cancel(self):
        self.reject()

    def update_status(self, percent, text=None):
        """Thread-safe update of the status message label and progress percentage."""
        if isinstance(percent, str):
            text = percent
            percent = -1

        if text:
            self.label.setText(text)

        if percent >= 0:
            self.progress.setRange(0, 100)
            self.progress.setValue(percent)
        else:
            self.progress.setRange(0, 0)  # Indeterminate state

    def showEvent(self, event):
        super().showEvent(event)
        parent = self.parentWidget()
        primary = QApplication.primaryScreen()
        avail = primary.availableGeometry() if primary else None
        if parent is not None and parent.isVisible():
            center = parent.frameGeometry().center()
            x = center.x() - self.width() // 2
            y = center.y() - self.height() // 2
            if avail is not None:
                x = max(avail.x(), min(x, avail.x() + avail.width() - self.width()))
                y = max(avail.y(), min(y, avail.y() + avail.height() - self.height()))
            self.move(x, y)
        elif avail is not None:
            x = avail.x() + (avail.width() - self.width()) // 2
            y = avail.y() + (avail.height() - self.height()) // 2
            self.move(x, y)
        if self.worker and not self.worker.isRunning():
            self._start_timer.start(300)

    def _start_worker(self):
        if not self.was_cancelled and self.worker and not self.worker.isRunning():
            self.worker.start()

    def reject(self):
        self.was_cancelled = True
        if hasattr(self, "_start_timer") and self._start_timer.isActive():
            self._start_timer.stop()
        if self.worker:
            try:
                self.worker.status_changed.disconnect(self.update_status)
            except Exception:
                pass
            try:
                self.worker.finished.disconnect(self._on_worker_finished)
            except Exception:
                pass
            try:
                self.worker.error.disconnect(self._on_worker_error)
            except Exception:
                pass
        super().reject()

    def closeEvent(self, event):
        self.reject()
        super().closeEvent(event)

    def _on_worker_finished(self, report):
        self.compiled_report = report
        self.accept()

    def _on_worker_error(self, err_msg):
        self.error_message = err_msg
        self.reject()
