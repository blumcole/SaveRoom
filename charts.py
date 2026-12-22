"""Draws a pie chart and a bar chart.

These two charts are simple enough to draw with QPainter, which avoids a large
chart library.
"""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget

import theme

# These colors are easy to tell apart when next to each other, also for color-blind
# people. Do not change their order.
COLORS_LIGHT = ["#257de0", "#f47230", "#00b894", "#f2a600",
                "#ee7fac", "#008a17", "#6a4ce2"]
COLORS_DARK = ["#338ced", "#e76624", "#00a888", "#d28e05",
               "#e24d8b", "#0aac23", "#9887ef"]
BAR_LIGHT = "#5f9410"
BAR_DARK = "#a3e635"
NEUTRAL_COLOR = "#8a8a8a"
NEUTRAL = ("Other", "No status")  # Shown in gray


class Chart(QWidget):
    """What both charts share: title, background and tooltips."""

    def __init__(self, title, description=""):
        super().__init__()
        self.title = title
        self.description = description
        self.data = []  # A list of (name, count)
        self.shapes = []  # A list of (shape, text) for the tooltips
        self.setMouseTracking(True)  # Follow the mouse without a pressed button
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_data(self, data):
        """Give the chart new data."""
        self.data = data
        self.setFixedHeight(self.chart_height())
        self.update()

    def paintEvent(self, event):
        """Called by Qt when the chart has to be drawn."""
        self.dark = theme.is_dark(self.palette())
        self.colors = COLORS_DARK if self.dark else COLORS_LIGHT
        self.surface = QColor("#191d12" if self.dark else "#fbfef4")
        self.ink = QColor("#efefef" if self.dark else "#191919")
        self.muted_ink = QColor("#9c9c9c" if self.dark else "#666666")
        self.shapes = []

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self.surface)
        painter.drawRoundedRect(self.rect(), 8, 8)

        font = painter.font()
        font.setBold(True)
        painter.setFont(font)
        self.write_text(painter, QRectF(16, 10, self.width() - 32, 24), self.title, self.ink)
        font.setBold(False)
        painter.setFont(font)
        self.write_text(
            painter, QRectF(16, 32, self.width() - 32, 20), self.description, self.muted_ink
        )

        if any(count for _, count in self.data):
            self.draw(painter)
        else:
            self.write_text(
                painter, QRectF(16, 60, self.width() - 32, 24), "No data yet",
                self.muted_ink,
            )
        painter.end()

    def write_text(self, painter, box, text, color, right=False):
        """Write text in a box. Text that is too long ends with an ellipsis."""
        text = painter.fontMetrics().elidedText(
            text, Qt.TextElideMode.ElideRight, int(box.width())
        )
        side = Qt.AlignmentFlag.AlignRight if right else Qt.AlignmentFlag.AlignLeft
        painter.setPen(color)
        painter.drawText(box, side | Qt.AlignmentFlag.AlignVCenter, text)

    def mouseMoveEvent(self, event):
        """Show a tooltip when the mouse is over a bar or wedge."""
        for shape, text in self.shapes:
            if shape.contains(event.position()):
                QToolTip.showText(event.globalPosition().toPoint(), text, self)
                return
        QToolTip.hideText()


class PieChart(Chart):
    """A pie chart with a legend next to it."""

    def chart_height(self):
        return 290

    def draw(self, painter):
        total = sum(count for _, count in self.data)
        circle = QRectF(16, 64, 210, 210)
        angle = 90  # Start at the top

        for number, (name, count) in enumerate(self.data):
            if name in NEUTRAL:
                color = QColor(NEUTRAL_COLOR)
            else:
                color = QColor(self.colors[number])

            if count:
                # Negative means clockwise.
                sweep = -360 * count / total
                wedge = QPainterPath()
                if count == total:
                    wedge.addEllipse(circle)  # A single part is the whole pie
                else:
                    wedge.moveTo(circle.center())
                    wedge.arcTo(circle, angle, sweep)
                    wedge.closeSubpath()
                angle += sweep

                # An edge in the background color separates the wedges.
                painter.setPen(QPen(self.surface, 2))
                painter.setBrush(color)
                painter.drawPath(wedge)
                self.shapes.append((wedge, f"{name}: {count} ({count / total:.0%})"))

            # The legend: a colored square with the name and count.
            top = 72 + number * 25
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            painter.drawRoundedRect(QRectF(250, top + 5, 12, 12), 3, 3)
            width = max(self.width() - 270 - 100, 20)
            self.write_text(painter, QRectF(270, top, width, 22), name, self.ink)
            self.write_text(
                painter, QRectF(self.width() - 100, top, 84, 22),
                f"{count} ({count / total:.0%})", self.muted_ink, right=True,
            )


class BarChart(Chart):
    """A horizontal bar chart, useful for comparing counts."""

    def chart_height(self):
        return 72 + max(len(self.data), 1) * 28

    def draw(self, painter):
        highest = max(count for _, count in self.data)
        left = 170  # The bars start here. The names are to the left
        space = max(self.width() - left - 60, 10)

        for number, (name, count) in enumerate(self.data):
            top = 60 + number * 28
            self.write_text(painter, QRectF(16, top, left - 28, 22), name, self.ink)

            width = space * count / highest
            if count:
                bar = QRectF(left, top + 3, width, 16)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(BAR_DARK if self.dark else BAR_LIGHT))
                painter.drawRoundedRect(bar, 4, 4)
                self.shapes.append((bar, f"{name}: {count}"))
            self.write_text(
                painter, QRectF(left + width + 8, top, 50, 22),
                str(count), self.muted_ink,
            )
