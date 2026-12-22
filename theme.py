"""Gives the app its lime color, in both light and dark mode."""

from PySide6.QtGui import QColor, QPalette

LIME = "#a3e635"
DARK_TEXT = "#1a2e05"  # Easy to read on lime
TINT = 0.04  # How much lime the backgrounds get: 0 is none, 1 is only lime

# Used for every button, so they all look the same.
STYLE = """
QPushButton {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #bef264, stop:1 #84cc16);
    color: #1a2e05; border: 1px solid #65a30d; border-radius: 6px; padding: 6px 14px;
}
QPushButton:hover { background: #d9f99d; }
QPushButton:pressed, QPushButton:checked { background: #84cc16; }
QPushButton:focus { border-color: #1a2e05; }
QPushButton:disabled { background: #8a8a8a; border-color: #8a8a8a; }
"""

# Extra for the most important buttons.
BIG_BUTTON = "font-size: 17px; font-weight: bold; padding: 12px 24px;"


def mix(color, other, amount):
    """Mix two colors. The amount says how much of the other color is used."""
    return QColor.fromRgbF(
        color.redF() * (1 - amount) + other.redF() * amount,
        color.greenF() * (1 - amount) + other.greenF() * amount,
        color.blueF() * (1 - amount) + other.blueF() * amount,
    )


def is_dark(palette):
    """Does the system use dark colors?"""
    return palette.color(QPalette.ColorRole.Window).lightness() < 128


def lime_palette(palette):
    """Return the colors of the system, with a touch of lime."""
    role = QPalette.ColorRole
    dark = is_dark(palette)
    lime = QColor(LIME)
    result = QPalette(palette)

    for background in (role.Window, role.Base, role.AlternateBase, role.Button):
        result.setColor(background, mix(palette.color(background), lime, TINT))

    # Selected items and links.
    result.setColor(role.Highlight, lime)
    result.setColor(role.HighlightedText, QColor(DARK_TEXT))
    result.setColor(role.Accent, lime if dark else QColor("#4d7c0f"))
    result.setColor(role.Link, QColor("#bef264" if dark else "#3f6212"))
    return result


def apply(app):
    """Give the whole app these colors."""
    app.setPalette(lime_palette(app.palette()))
    app.setStyleSheet(STYLE)
