"""Rows of screenshots and the window to view them."""

import shutil
import uuid
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QImageReader, QPixmap
from PySide6.QtWidgets import (
    QDialog, QFileDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QMenu, QMessageBox, QPushButton, QSizePolicy, QVBoxLayout,
)

import database

# User screenshots are copied here, so they keep working when the original is moved or
# deleted.
USER_FOLDER = database.DATA_FOLDER / "screenshots"


class Viewer(QDialog):
    """Shows large screenshots, with buttons to browse through them."""

    def __init__(self, parent, paths, number):
        super().__init__(parent)
        self.paths = paths
        self.number = number  # Position of the current screenshot
        self.resize(1280, 780)

        self.image_label = QLabel()
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        # Ignored: the image adapts to the window, not the other way around.
        self.image_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)

        previous_button = QPushButton("◀ Previous")
        previous_button.clicked.connect(lambda: self.step_by(-1))
        next_button = QPushButton("Next ▶")
        next_button.clicked.connect(lambda: self.step_by(1))
        for button in (previous_button, next_button):
            # Without focus on the buttons, the arrow keys go to this window.
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.setEnabled(len(paths) > 1)

        toolbar = QHBoxLayout()
        toolbar.addWidget(previous_button)
        toolbar.addStretch()
        toolbar.addWidget(next_button)

        layout = QVBoxLayout()
        layout.addWidget(self.image_label, stretch=1)
        layout.addLayout(toolbar)
        self.setLayout(layout)
        self.step_by(0)

    def step_by(self, step):
        """Move a number of screenshots forward or back."""
        # The modulo makes the last screenshot continue with the first.
        self.number = (self.number + step) % len(self.paths)
        self.setWindowTitle(f"Screenshot {self.number + 1} of {len(self.paths)}")
        self.original = QPixmap(self.paths[self.number])
        self.fit_image()

    def fit_image(self):
        """Make the image as large as the window allows."""
        if not self.original.isNull():
            self.image_label.setPixmap(self.original.scaled(
                self.image_label.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            ))

    # The functions below are called by Qt.

    def resizeEvent(self, event):
        """The window was resized."""
        super().resizeEvent(event)
        self.fit_image()

    def keyPressEvent(self, event):
        """A key was pressed."""
        if event.key() == Qt.Key.Key_Left:
            self.step_by(-1)
        elif event.key() in (Qt.Key.Key_Right, Qt.Key.Key_Space):
            self.step_by(1)
        else:
            super().keyPressEvent(event)  # For example Esc to close


class ScreenshotRow(QListWidget):
    """A row of small screenshots that scrolls sideways."""

    def __init__(self):
        super().__init__()
        self.setViewMode(QListWidget.ViewMode.IconMode)
        self.setMovement(QListWidget.Movement.Static)
        self.setWrapping(False)
        self.setIconSize(QSize(284, 160))
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.itemClicked.connect(self.open_viewer)

    def paths(self):
        """Return the files of all screenshots in this row."""
        return [
            self.item(number).data(Qt.ItemDataRole.UserRole)
            for number in range(self.count())
        ]

    def add(self, path):
        """Add a screenshot, unless it is already there."""
        pixmap = QPixmap(path)
        if pixmap.isNull() or path in self.paths():
            return
        thumbnail = pixmap.scaled(
            self.iconSize(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        item = QListWidgetItem(QIcon(thumbnail), "")
        item.setData(Qt.ItemDataRole.UserRole, path)
        self.addItem(item)

    def open_viewer(self, item):
        """Open the clicked screenshot in the viewer."""
        Viewer(self, self.paths(), self.row(item)).exec()


class UserScreenshotRow(ScreenshotRow):
    """The row with screenshots added by the user."""

    def __init__(self, db):
        super().__init__()
        self.db = db
        self.game_id = None
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self.show_menu)

    def load(self, game_id):
        """Show the user screenshots of a game."""
        self.game_id = game_id
        self.clear()
        for path in database.read_screenshots(self.db, game_id):
            self.add(path)

    def choose_files(self):
        """Let the user choose images and store a copy."""
        files, _ = QFileDialog.getOpenFileNames(
            self, "Choose your screenshots", str(Path.home()),
            "Images (*.png *.jpg *.jpeg *.webp *.bmp *.PNG *.JPG *.JPEG *.WEBP *.BMP)",
        )
        failed = []
        for file in files:
            if not self.save_copy(Path(file)):
                failed.append(file)
        if failed:
            QMessageBox.warning(
                self, "Add screenshots", "Could not add:\n" + "\n".join(failed)
            )

    def save_copy(self, file):
        """Copy a screenshot to our own folder. Returns True if it worked."""
        if not QImageReader(str(file)).canRead():
            return False  # Not an image

        # A unique name, so nothing is ever overwritten.
        copy = USER_FOLDER / f"{uuid.uuid4().hex}{file.suffix.lower()}"
        try:
            USER_FOLDER.mkdir(parents=True, exist_ok=True)
            shutil.copy(file, copy)
        except OSError:  # For example when the disk is full
            return False
        database.add_screenshot(self.db, self.game_id, str(copy))
        self.add(str(copy))
        return True

    def show_menu(self, position):
        """Context menu: remove a user screenshot."""
        item = self.itemAt(position)
        if item is None:
            return
        menu = QMenu(self)
        menu.addAction("Remove screenshot...", lambda: self.remove(item))
        menu.exec(self.viewport().mapToGlobal(position))

    def remove(self, item):
        """Delete our copy. The original file is not touched."""
        answer = QMessageBox.question(
            self, "Remove screenshot",
            "Remove this screenshot from SaveRoom?\n"
            "The copy in the app is deleted. Your original file is not touched.",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        path = item.data(Qt.ItemDataRole.UserRole)
        database.remove_screenshot(self.db, path)
        Path(path).unlink(missing_ok=True)
        self.takeItem(self.row(item))
