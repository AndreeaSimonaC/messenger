"""Manage Port2K graphical resources and application styling."""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QApplication, QLabel

ROOT_DIR = Path(__file__).resolve().parents[2]
ASSETS_DIR = ROOT_DIR / "assets"
BRANDING_DIR = ASSETS_DIR / "branding"
STYLE_PATH = Path(__file__).with_name("styles.qss")

ICON_PATH = BRANDING_DIR / "Port2K.png"
LOGO_PATH = BRANDING_DIR / "Port2KLogo.png"


def apply_theme(app: QApplication) -> None:
    """Apply the global stylesheet and application icon.

    Args:
        app: Qt application instance.

    Raises:
        OSError: If the stylesheet cannot be read.
    """
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE_PATH.read_text(encoding="utf-8"))
    app.setWindowIcon(QIcon(str(ICON_PATH)))


def create_logo(width: int = 240, height: int = 100) -> QLabel:
    """Create a centered label containing the Port2K logo.

    Args:
        width: Maximum logo width in pixels.
        height: Maximum logo height in pixels.

    Returns:
        Label displaying the scaled logo or fallback text.
    """
    label = QLabel()
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    label.setFixedHeight(height)

    pixmap = QPixmap(str(LOGO_PATH))

    if pixmap.isNull():
        label.setText("Port2K")
        label.setObjectName("logoFallback")
    else:
        label.setPixmap(pixmap.scaled(
            width, height,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        ))

    return label
