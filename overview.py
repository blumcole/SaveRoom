"""The page with all information about one game."""

from html import escape

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QPushButton, QScrollArea, QTabWidget, QVBoxLayout, QWidget,
)

import background
from screenshots import UserScreenshotRow, ScreenshotRow


def make_text(game, info):
    """Create the text of the page as HTML."""
    # The rows of the table. Empty values are skipped.
    rows = {
        "Genre": game["genre"],
        "Theme": ", ".join(theme["name"] for theme in info.get("themes", [])),
        "Developer": game["developer"],
        "Publisher": game["publisher"],
        "Country of origin": game["country"],
        "How long to beat": f"{game['hours_to_beat']} hours" if game["hours_to_beat"] else "",
        "Status": game["status"],
    }

    # Loose games often have no store details. Use GameDB instead.
    if not rows["Genre"]:
        rows["Genre"] = ", ".join(genre["name"] for genre in info.get("genres", []))
    if not rows["Developer"]:
        rows["Developer"] = ", ".join(
            company["company"]["name"]
            for company in info.get("involved_companies", [])
            if company["developer"]
        )

    # Games can have several release dates. Show the first year.
    years = [release["y"] for release in info.get("release_dates", []) if release.get("y")]
    if years:
        rows["Released"] = str(min(years))
    if info.get("rating"):
        rows["Player score"] = f"{info['rating']:.0f} / 100"
    if info.get("aggregated_rating"):
        rows["Critic score"] = f"{info['aggregated_rating']:.0f} / 100"

    # The text comes from the internet, so escape it.
    text = "<table cellpadding='3'>"
    for name, value in rows.items():
        if value:
            text += f"<tr><td><b>{name}</b></td><td>{escape(value)}</td></tr>"
    text += "</table>"

    if info.get("summary"):
        text += f"<h3>About this game</h3><p>{make_paragraphs(info['summary'])}</p>"
    if info.get("storyline"):
        text += f"<h3>Story</h3><p>{make_paragraphs(info['storyline'])}</p>"

    videos = info.get("videos", [])[:5]
    if videos:
        text += "<h3>Videos</h3><ul>"
        for video in videos:
            name = video.get("title") or video.get("name") or "Video"
            text += f"<li>{make_link(video.get('url', ''), name)}</li>"
        text += "</ul>"

    if info.get("url"):
        text += f"<p><small>Source: {make_link(info['url'], 'IGDB')} via GameDB</small></p>"
    return text


def make_paragraphs(text):
    """Keep line breaks in HTML."""
    return escape(text).replace("\n", "<br>")


def make_link(url, name):
    """Create a clickable link."""
    if not url.startswith("https://"):
        return escape(name)
    return f'<a href="{escape(url)}">{escape(name)}</a>'


class OverviewPage(QWidget):
    # These signals tell the main window what to do.
    back = Signal()
    launch = Signal(object)
    rating_chosen = Signal(object, int)
    marked_beaten = Signal(object)

    def __init__(self, db):
        super().__init__()
        self.game = None
        self.loaders = []  # Threads that are still running

        back_button = QPushButton("← Back")
        back_button.setShortcut("Esc")
        back_button.clicked.connect(self.back)

        self.title = QLabel()
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        self.title.setStyleSheet("font-size: 22px; font-weight: bold;")

        play_button = QPushButton("▶ Play")
        play_button.clicked.connect(lambda: self.launch.emit(self.game))

        beaten_button = QPushButton("✓ Mark as beaten...")
        beaten_button.clicked.connect(lambda: self.marked_beaten.emit(self.game))

        self.star_buttons = []
        for star in range(1, 6):
            button = QPushButton()
            button.setFlat(True)  # No border, only the star
            button.setFixedWidth(28)
            button.setStyleSheet(
                "font-size: 20px; color: #f2a600; padding: 0;"
                "background: transparent; border: none;"
            )
            button.setToolTip(f"Rate {star} out of 5")
            button.clicked.connect(
                lambda _, star=star: self.rating_chosen.emit(self.game, star)
            )
            self.star_buttons.append(button)

        toolbar = QHBoxLayout()
        toolbar.addWidget(back_button)
        toolbar.addWidget(self.title, stretch=1)  # The title gets most of the space
        for button in self.star_buttons:
            toolbar.addWidget(button)
        toolbar.addWidget(beaten_button)
        toolbar.addWidget(play_button)

        self.cover = QLabel()
        self.cover.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.text = QLabel()
        self.text.setTextFormat(Qt.TextFormat.RichText)
        self.text.setWordWrap(True)
        self.text.setStyleSheet("font-size: 16px;")
        self.text.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.text.setOpenExternalLinks(True)
        self.text.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextBrowserInteraction  # Allows copying the text
        )

        # The cover and text share one scroll area, so they scroll together.
        middle = QHBoxLayout()
        middle.setContentsMargins(20, 20, 20, 20)
        middle.setSpacing(32)  # Between the cover and the text
        middle.addWidget(self.cover)
        middle.addWidget(self.text, stretch=1)
        content = QWidget()
        content.setLayout(middle)
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidget(content)
        self.scroll_area.setWidgetResizable(True)

        # Two tabs: screenshots from the internet and from the user.
        self.screenshots = ScreenshotRow()
        self.user_screenshots = UserScreenshotRow(db)
        add_button = QPushButton("+ Add screenshots...")
        add_button.clicked.connect(self.add_own)

        self.screenshot_tabs = QTabWidget()
        self.screenshot_tabs.addTab(self.screenshots, "Screenshots")
        self.screenshot_tabs.addTab(self.user_screenshots, "User screenshots")
        self.screenshot_tabs.setCornerWidget(add_button)  # To the right of the tabs
        self.screenshot_tabs.setFixedHeight(235)

        layout = QVBoxLayout()
        layout.addLayout(toolbar)
        layout.addWidget(self.scroll_area, stretch=1)
        layout.addWidget(self.screenshot_tabs)
        self.setLayout(layout)

    def load(self, game):
        """Show a game. What we know is shown right away, the rest follows."""
        self.game = game
        self.info = {}
        self.show_stars()
        self.title.setText(game["title"])
        self.text.setText(make_text(game, {}) + "<p>Loading information...</p>")
        self.scroll_area.verticalScrollBar().setValue(0)
        self.show_cover(game["cover"])
        self.screenshots.clear()
        self.user_screenshots.load(game["id"])
        self.screenshot_tabs.setCurrentIndex(0)

        # Stop loading the previous game.
        for loader in self.loaders:
            loader.requestInterruption()
        # Only keep threads that are still running. Python must not clean up a running
        # thread, because that crashes the app.
        self.loaders = [loader for loader in self.loaders if loader.isRunning()]

        loader = background.OverviewLoader(game)
        loader.info_ready.connect(self.show_info)
        loader.cover_ready.connect(self.show_cover_for)
        loader.screenshot_ready.connect(self.add_screenshot)
        self.loaders.append(loader)
        loader.start()

    # Every signal contains the id of the game. It is ignored if another game was
    # opened in the meantime.

    def show_info(self, game_id, info, message):
        """Add the information from GameDB to the text."""
        if game_id == self.game["id"]:
            self.info = info
            text = make_text(self.game, info)
            if message:
                text += f"<p><i>{escape(message)}</i></p>"
            self.text.setText(text)

    def show_stars(self):
        """Fill as many stars as the rating of the game."""
        rating = int(self.game["rating"] or 0)
        for number, button in enumerate(self.star_buttons):
            button.setText("★" if number < rating else "☆")

    def update_game(self, game):
        """The game was changed. Update the stars and text."""
        self.game = game
        self.show_stars()
        self.text.setText(make_text(game, self.info))

    def show_cover_for(self, game_id, path):
        """Show the GameDB cover if the game has none."""
        if game_id == self.game["id"]:
            self.show_cover(path)

    def add_screenshot(self, game_id, path):
        """Add a screenshot from the internet to the row."""
        if game_id == self.game["id"]:
            self.screenshots.add(path)

    def add_own(self):
        """Open the user screenshots tab and let the user choose files."""
        self.screenshot_tabs.setCurrentWidget(self.user_screenshots)
        self.user_screenshots.choose_files()

    def show_cover(self, path):
        """Show the cover on the left of the page."""
        pixmap = QPixmap(path) if path else QPixmap()
        if not pixmap.isNull():
            pixmap = pixmap.scaledToWidth(
                240, Qt.TransformationMode.SmoothTransformation
            )
        self.cover.setPixmap(pixmap)

    def stop(self):
        """Stop all threads before the app closes."""
        for loader in self.loaders:
            loader.requestInterruption()
            loader.wait()
