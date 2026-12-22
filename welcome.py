"""The welcome page: introduction, linking launchers and choosing folders."""

import shutil

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QVBoxLayout, QWidget,
)

INTRO = (
    "SaveRoom brings the games installed on your computer together in one place. "
    "It finds them, shows what they are about and starts them for you. "
    "You do not need an account."
)

FEATURES = {
    "🎮  One library": "Games from different launchers and your own folders, as covers or as a list.",
    "📖  Game pages": "Descriptions, scores and screenshots. You can add your own screenshots too.",
    "⭐  Track and rate": "Mark what you want to play, are playing or have finished, and give up to 5 stars.",
    "🏆  Games beaten": "Keep a list of the games you finished each year.",
    "📊  Statistics": "See your collection in charts, by genre, status and more.",
    "🎲  Random game": "Can't decide? Let SaveRoom suggest something to play.",
}

# What each launcher adds.
DESCRIPTIONS = {
    "Steam": "Your Steam games",
    "Heroic": "GOG, Epic Games, Amazon Games and games you added yourself",
    "Lutris": "Everything installed through Lutris",
    "Bottles": "Programs you added to your Bottles library",
}


class WelcomePage(QWidget):
    # The page changes nothing itself. It tells the main window what to do.
    launcher_toggled = Signal(str, bool)
    add_folder_clicked = Signal()
    remove_folder_clicked = Signal(str)
    open_library = Signal()
    startup_toggled = Signal(bool)

    def __init__(self, show_at_startup):
        super().__init__()

        title = QLabel("Welcome to SaveRoom")
        title.setStyleSheet("font-size: 28px; font-weight: bold;")
        intro = QLabel(INTRO)
        intro.setWordWrap(True)

        # These two boxes are filled by refresh(), because their content can change.
        self.launcher_box = QVBoxLayout()
        self.folder_box = QVBoxLayout()

        self.umu_message = QLabel(
            "To play Windows games from your own folders, install umu-launcher. "
            "Games from a launcher work without it."
        )
        self.umu_message.setWordWrap(True)

        add_button = QPushButton("+ Add folder...")
        add_button.clicked.connect(self.add_folder_clicked)
        folder_layout = QVBoxLayout()
        folder_layout.addLayout(self.folder_box)
        folder_layout.addWidget(add_button, alignment=Qt.AlignmentFlag.AlignLeft)
        folder_layout.addWidget(self.umu_message)

        start_button = QPushButton("Go to my library  →")
        start_button.setStyleSheet("font-size: 16px; font-weight: bold; padding: 10px 24px;")
        start_button.clicked.connect(self.open_library)

        startup_checkbox = QCheckBox("Show this page when SaveRoom starts")
        startup_checkbox.setChecked(show_at_startup)
        startup_checkbox.toggled.connect(self.startup_toggled)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setSpacing(14)
        layout.addWidget(title)
        layout.addWidget(intro)
        layout.addWidget(self.make_group("What you can do", self.make_features()))
        layout.addWidget(self.make_group("1. Link your launchers", self.launcher_box))
        layout.addWidget(self.make_group("2. Add your own game folders (optional)", folder_layout))
        layout.addWidget(start_button, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(startup_checkbox)
        layout.addStretch()  # Fill the empty space at the bottom

        # The page can scroll in a small window.
        scroll_area = QScrollArea()
        scroll_area.setWidget(content)
        scroll_area.setWidgetResizable(True)
        outer_layout = QVBoxLayout(self)
        outer_layout.addWidget(scroll_area)

    def make_group(self, title, layout):
        """Create a frame with a title."""
        box = QGroupBox(title)
        box.setLayout(layout)
        return box

    def make_features(self):
        """Show the features in two columns."""
        grid = QGridLayout()
        for number, (name, description) in enumerate(FEATURES.items()):
            text = QLabel(f"<b>{name}</b><br>{description}")
            text.setWordWrap(True)
            grid.addWidget(text, number // 2, number % 2)
        return grid

    def refresh(self, launchers, folders):
        """Show the launchers and folders again.

        launchers: a list of (name, is available, is linked, number of games)
        folders:   a list of (path, number of games)
        """
        self.clear_box(self.launcher_box)
        for name, available, linked, count in launchers:
            if not available:
                state = "No library found"
            elif linked:
                state = f"✓ Linked, {count} games"
            else:
                state = "Not linked"

            checkbox = QCheckBox(name)
            checkbox.setChecked(available and linked)
            checkbox.setEnabled(available)
            checkbox.setMinimumWidth(110)
            checkbox.toggled.connect(
                lambda enabled, name=name: self.launcher_toggled.emit(name, enabled)
            )
            self.add_row(self.launcher_box, checkbox, DESCRIPTIONS.get(name, ""), QLabel(state))

        self.clear_box(self.folder_box)
        if not folders:
            self.folder_box.addWidget(QLabel("No folders yet."))
        for path, count in folders:
            button = QPushButton("Remove")
            button.setToolTip("Remove this folder from the list. Your games stay on your disk.")
            button.clicked.connect(lambda _, path=path: self.remove_folder_clicked.emit(path))
            self.add_row(self.folder_box, QLabel(f"📁  {path}"), f"{count} additional games", button)

        self.umu_message.setVisible(shutil.which("umu-run") is None)

    def add_row(self, box, left, text, right):
        """Add a line with three parts to a box."""
        middle = QLabel(text)
        middle.setWordWrap(True)
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(left)
        layout.addWidget(middle, stretch=1)
        layout.addWidget(right)
        box.addWidget(row)

    def clear_box(self, box):
        """Remove everything from a box."""
        while box.count():
            widget = box.takeAt(0).widget()
            widget.hide()
            # deleteLater waits until Qt has handled the click on this widget.
            widget.deleteLater()
