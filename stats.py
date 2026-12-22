"""The page with charts about the games."""

from collections import Counter

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QLabel, QScrollArea, QVBoxLayout, QWidget,
)

import database
from charts import BarChart, PieChart

# Steam and GOG sometimes use different names for the same genre.
SAME_GENRE = {"Role-playing": "RPG"}

# Store labels that are not genres.
NOT_A_GENRE = ("", "FPP", "TPP", "Early Access", "Free To Play")

MAX_WEDGES = 6  # More wedges make a pie chart unreadable


def count_genres(games):
    """Count the games per genre, largest genre first."""
    counter = Counter()
    for game in games:
        # The set counts every genre once per game.
        genres = {SAME_GENRE.get(genre, genre) for genre in game["genre"].split(", ")}
        counter.update(genre for genre in genres if genre not in NOT_A_GENRE)
    return sorted(counter.items(), key=lambda pair: (-pair[1], pair[0]))


def merge_small(data):
    """Keep the largest and combine the rest as "Other"."""
    if len(data) <= MAX_WEDGES:
        return data
    rest = sum(count for _, count in data[MAX_WEDGES:])
    return data[:MAX_WEDGES] + [("Other", rest)]


class StatsPage(QScrollArea):
    def __init__(self, db, statuses):
        super().__init__()
        self.db = db
        self.statuses = statuses

        heading = QLabel("Statistics")
        heading.setStyleSheet("font-size: 22px; font-weight: bold;")
        self.summary = QLabel()

        self.genre_pie = PieChart("Genres", "Share of all genre labels")
        self.status_pie = PieChart("Status", "How far you are with your games")
        self.genre_bars = BarChart(
            "Games per genre", "A game with several genres counts for each of them"
        )
        self.rating_bars = BarChart("Your ratings", "Number of games per rating")
        self.year_bars = BarChart("Games beaten", "Number of games per year")

        grid = QGridLayout()
        grid.addWidget(self.genre_pie, 0, 0)
        grid.addWidget(self.status_pie, 0, 1)
        # AlignTop: stay at the top if the neighbor is taller.
        grid.addWidget(self.rating_bars, 1, 0, Qt.AlignmentFlag.AlignTop)
        grid.addWidget(self.year_bars, 1, 1, Qt.AlignmentFlag.AlignTop)
        grid.addWidget(self.genre_bars, 2, 0, 1, 2)
        grid.setSpacing(12)

        layout = QVBoxLayout()
        layout.addWidget(heading)
        layout.addWidget(self.summary)
        layout.addLayout(grid)
        layout.addStretch()

        content = QWidget()
        content.setLayout(layout)
        self.setWidget(content)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)

    def refresh(self):
        """Recalculate everything and draw the charts."""
        games = database.find_games(self.db)
        beaten = database.read_beaten(self.db)

        genres = count_genres(games)
        self.genre_pie.set_data(merge_small(genres))
        self.genre_bars.set_data(genres)

        by_status = Counter(game["status"] for game in games)
        self.status_pie.set_data([(name, by_status[name]) for name in self.statuses])

        ratings = [int(game["rating"]) for game in games if game["rating"]]
        by_rating = Counter(ratings)
        self.rating_bars.set_data(
            [("★" * stars, by_rating[stars]) for stars in (5, 4, 3, 2, 1)]
        )

        by_year = Counter(game["year"] for game in beaten)
        self.year_bars.set_data(
            [(str(year), by_year[year]) for year in sorted(by_year, reverse=True)]
        )

        text = f"{len(games)} games installed  ·  {len(beaten)} beaten"
        if ratings:
            text += f"  ·  {sum(ratings) / len(ratings):.1f} average rating"
        self.summary.setText(text)
