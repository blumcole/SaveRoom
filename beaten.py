"""The page with the games beaten per year."""

from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCompleter, QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton, QSpinBox,
    QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

import database

FIRST_YEAR = 1970


class BeatenPage(QWidget):
    def __init__(self, db):
        super().__init__()
        self.db = db

        heading = QLabel("Games beaten")
        heading.setStyleSheet("font-size: 22px; font-weight: bold;")

        # Any title is allowed, including console games.
        self.title_box = QLineEdit()
        self.title_box.setPlaceholderText("Name of the game...")
        self.title_box.returnPressed.connect(self.add)

        self.year_box = QSpinBox()
        self.year_box.setRange(FIRST_YEAR, date.today().year)
        self.year_box.setValue(date.today().year)

        button = QPushButton("Add")
        button.clicked.connect(self.add)

        toolbar = QHBoxLayout()
        toolbar.addWidget(self.title_box, stretch=1)
        toolbar.addWidget(self.year_box)
        toolbar.addWidget(button)

        self.message = QLabel()

        # The tree shows the games below their year.
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.show_menu)

        layout = QVBoxLayout()
        layout.addWidget(heading)
        layout.addLayout(toolbar)
        layout.addWidget(self.message)
        layout.addWidget(self.tree)
        self.setLayout(layout)

    def refresh(self):
        """Read everything from the database again."""
        # Suggest titles from the library while typing.
        suggestions = QCompleter(database.read_titles(self.db), self)
        suggestions.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        suggestions.setFilterMode(Qt.MatchFlag.MatchContains)
        self.title_box.setCompleter(suggestions)

        # Group the games by year: {2026: [game, game], 2025: [game]}
        by_year = {}
        for game in database.read_beaten(self.db):
            by_year.setdefault(game["year"], []).append(game)

        self.tree.clear()
        for year, games in by_year.items():
            word = "game" if len(games) == 1 else "games"
            branch = QTreeWidgetItem([f"{year}  ({len(games)} {word})"])
            font = branch.font(0)
            font.setBold(True)
            branch.setFont(0, font)
            for game in games:
                leaf = QTreeWidgetItem([game["title"]])
                leaf.setData(0, Qt.ItemDataRole.UserRole, game["id"])
                branch.addChild(leaf)
            self.tree.addTopLevelItem(branch)
            branch.setExpanded(True)

        total = sum(len(games) for games in by_year.values())
        self.message.setText(
            f"{total} in total" if total else "Nothing here yet. Add your first game!"
        )

    def add(self):
        """Save the game that was entered."""
        title = self.title_box.text().strip()
        if not title:
            return
        year = self.year_box.value()
        new = database.add_beaten(self.db, title, year)
        self.title_box.clear()
        self.refresh()
        if not new:
            self.message.setText(f"{title} is already in {year}")

    def show_menu(self, position):
        """Context menu: remove a game from the year."""
        item = self.tree.itemAt(position)
        # A year has no parent item, a game does.
        if item is None or item.parent() is None:
            return
        number = item.data(0, Qt.ItemDataRole.UserRole)
        menu = QMenu(self)
        menu.addAction("Remove from this year", lambda: self.remove(number))
        menu.exec(self.tree.viewport().mapToGlobal(position))

    def remove(self, number):
        """Remove a game from the list."""
        database.remove_beaten(self.db, number)
        self.refresh()
