"""Loads covers and details in the background, so the window stays responsive."""

import requests
from PySide6.QtCore import QThread, Signal

import covers
import database
import details
import gamedb


class DetailsLoader(QThread):
    # A thread must not touch the window itself, so it sends signals instead.
    progress = Signal(str)
    covers_ready = Signal()
    done = Signal(int)

    def run(self):
        """Runs in the thread after .start() is called."""
        # Every thread needs its own database connection.
        db = database.open_database()
        tried = set()
        succeeded = 0

        while not self.isInterruptionRequested():
            self.fetch_covers(db)  # First, because covers are the most visible
            games = database.find_without_details(db)
            remaining = [game for game in games if game["id"] not in tried]
            if not remaining:
                break

            game = remaining[0]
            tried.add(game["id"])
            self.progress.emit(
                f"Loading details: {game['title']} ({len(remaining)} left)"
            )
            try:
                database.save_details(db, game["id"], details.find_details(game))
                succeeded += 1
            except requests.RequestException:
                pass  # Not a problem: it is tried again at the next start

            # Steam limits the number of requests, so wait a second between games.
            self.msleep(1000)

        db.close()
        self.done.emit(succeeded)

    def fetch_covers(self, db):
        """Download all covers that are not on disk yet."""
        games = database.find_without_cover(db)
        for number, game in enumerate(games, start=1):
            if self.isInterruptionRequested():
                return
            self.progress.emit(f"Downloading covers: {number} of {len(games)}")
            # If the download fails, the cover becomes empty and is shown in gray.
            database.update_cover(db, game["id"], covers.download_cover(game))
        if games:
            self.covers_ready.emit()


class OverviewLoader(QThread):
    """Loads the text and screenshots for the overview page."""

    # The first value of each signal is the id of the game in our database.
    info_ready = Signal(int, object, str)
    cover_ready = Signal(int, str)
    screenshot_ready = Signal(int, str)

    def __init__(self, game):
        super().__init__()
        self.game = game

    def run(self):
        game_id = self.game["id"]
        try:
            gamedb_id = self.game["gamedb_id"] or gamedb.find_id(self.game)
            if not gamedb_id:
                self.info_ready.emit(game_id, {}, "This game is not in GameDB.")
                return
            info = gamedb.fetch_info(gamedb_id)
        except requests.RequestException:
            self.info_ready.emit(game_id, {}, "No information. GameDB could not be reached.")
            return
        # Show the text right away, before downloading the images.
        self.info_ready.emit(game_id, info, "")

        if not self.game["gamedb_id"]:
            db = database.open_database()
            database.save_gamedb_id(db, game_id, gamedb_id)
            db.close()

        if not self.game["cover"] and info.get("cover"):
            self.send_image(self.cover_ready, info["cover"]["url"], "t_cover_big")

        for screenshot in info.get("screenshots", [])[:gamedb.MAX_SCREENSHOTS]:
            if self.isInterruptionRequested():
                return
            self.send_image(self.screenshot_ready, screenshot["url"], "t_720p")

    def send_image(self, signal, url, size):
        """Download an image and send its path to the page."""
        try:
            path = gamedb.fetch_image(url, size)
        except requests.RequestException:
            return  # One missing image is not a problem
        if path:
            signal.emit(self.game["id"], path)
