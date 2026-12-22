"""The dialog that picks a random game."""

import random

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

STEP_COUNT = 18  # The number of covers that pass by
STEP_TIME = 70  # In milliseconds


class RandomGameDialog(QDialog):
    """Suggests a game. Nothing starts until the user clicks Play."""

    def __init__(self, games, get_cover, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Random game")
        self.games = games
        self.get_cover = get_cover  # A function that returns the icon of a game
        self.game = None
        self.choice = ""  # Becomes "play" or "view"

        self.heading = QLabel()
        self.cover = QLabel()
        self.title = QLabel()
        self.title.setStyleSheet("font-size: 20px; font-weight: bold;")
        self.title.setWordWrap(True)
        self.title.setMinimumHeight(60)  # Prevents the window from jumping
        for label in (self.heading, self.cover, self.title):
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.play_button = QPushButton("▶ Play")
        self.play_button.clicked.connect(lambda: self.choose("play"))
        self.view_button = QPushButton("View details")
        self.view_button.clicked.connect(lambda: self.choose("view"))
        self.again_button = QPushButton("🎲 Pick another")
        self.again_button.clicked.connect(self.spin)
        close_button = QPushButton("Not now")
        close_button.clicked.connect(self.reject)

        buttons = QHBoxLayout()
        for button in (self.play_button, self.view_button, self.again_button, close_button):
            # Otherwise Enter could start a game by accident.
            button.setAutoDefault(False)
            buttons.addWidget(button)

        layout = QVBoxLayout(self)
        layout.addWidget(self.heading)
        layout.addWidget(self.cover)
        layout.addWidget(self.title)
        layout.addLayout(buttons)
        self.setMinimumWidth(480)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.next_game)
        self.spin()

    def spin(self):
        """Let the covers pass by."""
        self.heading.setText("Looking through your games...")
        self.set_buttons_enabled(False)
        self.steps_left = STEP_COUNT
        self.timer.start(STEP_TIME)

    def next_game(self):
        """Show another game. After the last step, that is the suggestion."""
        # Do not suggest the same game twice in a row, unless there is only one.
        others = [game for game in self.games if game != self.game]
        self.game = random.choice(others or self.games)
        self.cover.setPixmap(self.get_cover(self.game).pixmap(QSize(150, 225)))
        self.title.setText(self.game["title"])

        self.steps_left -= 1
        if self.steps_left <= 0:
            self.timer.stop()
            self.heading.setText("How about this one?")
            self.set_buttons_enabled(True)

    def set_buttons_enabled(self, enabled):
        """The game cannot be chosen while the covers pass by."""
        for button in (self.play_button, self.view_button, self.again_button):
            button.setEnabled(enabled)

    def choose(self, choice):
        """Remember the choice and close the window."""
        self.choice = choice
        self.accept()
