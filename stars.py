"""Draws five stars below every cover and handles clicks on them."""

from PySide6.QtCore import QEvent, QModelIndex, QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QStyledItemDelegate, QStyleOptionViewItem

STAR_COUNT = 5
STAR_WIDTH = 24
BAR_HEIGHT = 28


def as_text(rating):
    """Turn "3" into ★★★. No rating gives an empty text."""
    return "★" * int(rating or 0)


# A delegate decides how Qt draws the items of a list. This avoids creating five
# buttons for every game.
class StarDelegate(QStyledItemDelegate):
    chosen = Signal(QModelIndex, int)  # Which game, and how many stars

    def __init__(self, parent):
        super().__init__(parent)
        self.clicked_on_stars = False  # Was the last click on the stars?
        self.waiting_for_release = False

    def sizeHint(self, option, index):
        """The size of one item: cover, two lines of text and the stars."""
        return QSize(170, 300)

    def star_boxes(self, box):
        """Return the rectangle of every star."""
        left = box.center().x() - STAR_COUNT * STAR_WIDTH // 2
        top = box.bottom() - BAR_HEIGHT
        return [
            QRect(left + number * STAR_WIDTH, top, STAR_WIDTH, BAR_HEIGHT)
            for number in range(STAR_COUNT)
        ]

    def paint(self, painter, option, index):
        """Draw an item. Called by Qt for every visible item."""
        # Let Qt draw the cover and title, but leave room at the bottom.
        smaller = QStyleOptionViewItem(option)
        smaller.rect = option.rect.adjusted(0, 0, 0, -BAR_HEIGHT)
        super().paint(painter, smaller, index)

        rating = int(index.data(Qt.ItemDataRole.UserRole)["rating"] or 0)
        painter.save()
        font = painter.font()
        font.setPixelSize(20)
        painter.setFont(font)
        for number, box in enumerate(self.star_boxes(option.rect)):
            filled = number < rating
            painter.setPen(QColor("#f2a600" if filled else "#8a8a8a"))
            painter.drawText(
                box, Qt.AlignmentFlag.AlignCenter, "★" if filled else "☆"
            )
        painter.restore()

    def editorEvent(self, event, model, option, index):
        """Called by Qt for mouse events on an item."""
        kind = event.type()
        if kind not in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease):
            return False
        if event.button() != Qt.MouseButton.LeftButton:
            return False

        # The star below the mouse. 0 means none.
        star = 0
        for number, box in enumerate(self.star_boxes(option.rect), start=1):
            if box.contains(event.position().toPoint()):
                star = number

        if kind == QEvent.Type.MouseButtonPress:
            self.clicked_on_stars = star > 0
            self.waiting_for_release = star > 0
        elif star and self.waiting_for_release:
            self.waiting_for_release = False
            self.chosen.emit(index, star)
        return star > 0
