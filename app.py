"""The main window of SaveRoom."""

import sys
from datetime import date

from PySide6.QtCore import QSettings, QSize, QStandardPaths, Qt, QUrl, QUrlQuery
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QImageReader, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QFileDialog, QHBoxLayout,
    QInputDialog, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu,
    QMessageBox, QPushButton, QStackedWidget, QTabBar, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

import background
import database
import heroic
import importer
import overview
import launch
import stats
import stars
import beaten
import welcome
import random_game

COVER_SIZE = QSize(150, 225)  # In pixels
STATUSES = ["To play", "Playing", "Completed", "Dropped", "No status"]

# Name in the database: name on screen.
STORES = {
    "steam": "Steam",
    "gog": "GOG",
    "epic": "Epic Games",
    "amazon": "Amazon Games",
    "lutris": "Lutris",
    "bottles": "Bottles",
    "other": "Other",
}

# The pages in the sidebar, in the order they are shown.
PAGES = ["Welcome", "Library", "Games beaten", "Statistics"]

# The eye-catching button above the library.
BUTTON_STYLE = """
QPushButton {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #6d28d9, stop:1 #be185d);
    color: white; font-size: 17px; font-weight: bold;
    border: none; border-radius: 8px; padding: 12px;
}
QPushButton:hover { background: #7c3aed; }
QPushButton:pressed { background: #5b21b6; }
QPushButton:disabled { background: #777777; }
"""

# The columns of the list view. Name in the database: column header.
COLUMNS = {
    "title": "Name",
    "rating": "Rating",
    "genre": "Genre",
    "publisher": "Publisher",
    "developer": "Developer",
    "country": "Country of origin",
    "hours_to_beat": "How long to beat (hours)",
}


def load_cover(file):
    """Create an icon from an image file, or a gray one if there is no image."""
    pixmap = QPixmap()

    if file:
        # Scaling while reading is faster and uses less memory.
        reader = QImageReader(file)
        reader.setScaledSize(COVER_SIZE)
        pixmap = QPixmap.fromImageReader(reader)

    if pixmap.isNull():  # No cover, or the file is damaged
        pixmap = QPixmap(COVER_SIZE)
        pixmap.fill(QColor("#444444"))
    return QIcon(pixmap)


class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()
        self.setWindowTitle("SaveRoom")
        self.resize(1100, 750)

        self.db = database.open_database()
        self.covers = {}  # Covers that are already loaded

        self.settings = QSettings("saveroom", "saveroom")

        self.loader = background.DetailsLoader()
        self.loader.progress.connect(self.statusBar().showMessage)
        self.loader.covers_ready.connect(self.refresh)
        self.loader.done.connect(self.details_ready)

        self.create_menu()
        self.create_widgets()
        self.scan()

        # Start on the welcome page, unless the user turned that off.
        if not self.settings.value("welcome_at_startup", True, type=bool):
            self.show_library()

    # ---------- Building the window ----------

    def create_menu(self):
        """Create the Locations menu."""
        menu = self.menuBar().addMenu("Locations")
        menu.addAction("Add folder...", self.add_folder)
        menu.addAction("Scan again", self.scan)
        menu.addSeparator()

        # Fill this submenu when it opens, so it is always up to date.
        self.remove_menu = menu.addMenu("Remove folder from list")
        self.remove_menu.aboutToShow.connect(self.fill_remove_menu)

    def create_widgets(self):
        """Create all parts of the window."""
        self.random_button = QPushButton("🎲  Pick a random game for me")
        self.random_button.setStyleSheet(BUTTON_STYLE)
        self.random_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.random_button.clicked.connect(self.pick_random)

        # The first tab shows everything, followed by one tab per status.
        self.tabs = QTabBar()
        self.tabs.addTab("All")
        for status in STATUSES:
            self.tabs.addTab(status)
        self.tabs.currentChanged.connect(self.show_games)

        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Search...")
        self.search_box.setClearButtonEnabled(True)
        self.search_box.textChanged.connect(self.show_games)

        # Each item has a label and a value. An empty value means: no filter.
        self.store_filter = QComboBox()
        self.store_filter.addItem("All stores", "")
        for store, name in STORES.items():
            self.store_filter.addItem(name, store)
        self.store_filter.currentIndexChanged.connect(self.show_games)

        # On = list view, off = covers.
        self.list_button = QPushButton("List view")
        self.list_button.setCheckable(True)
        self.list_button.setChecked(self.settings.value("list_view", False, type=bool))
        self.list_button.toggled.connect(self.switch_view)

        self.create_cover_view()
        self.create_list_view()

        # 0 = covers, 1 = list
        self.view_stack = QStackedWidget()
        self.view_stack.addWidget(self.cover_list)
        self.view_stack.addWidget(self.table)
        self.view_stack.setCurrentIndex(int(self.list_button.isChecked()))

        toolbar = QHBoxLayout()
        toolbar.addWidget(self.search_box)
        toolbar.addWidget(self.store_filter)
        toolbar.addWidget(self.list_button)

        layout = QVBoxLayout()
        layout.addWidget(self.random_button)
        layout.addWidget(self.tabs)
        layout.addLayout(toolbar)
        layout.addWidget(self.view_stack)

        library = QWidget()
        library.setLayout(layout)

        self.overview = overview.OverviewPage(self.db)
        self.overview.back.connect(self.show_library)
        self.overview.launch.connect(self.start_game)

        self.overview.rating_chosen.connect(self.set_rating)
        self.overview.marked_beaten.connect(self.mark_beaten)

        self.beaten = beaten.BeatenPage(self.db)
        self.stats = stats.StatsPage(self.db, STATUSES)

        self.welcome = welcome.WelcomePage(
            self.settings.value("welcome_at_startup", True, type=bool)
        )
        self.welcome.launcher_toggled.connect(self.link_launcher)
        self.welcome.add_folder_clicked.connect(self.add_folder)
        self.welcome.remove_folder_clicked.connect(self.remove_folder)
        self.welcome.open_library.connect(self.show_library)
        self.welcome.startup_toggled.connect(
            lambda enabled: self.settings.setValue("welcome_at_startup", enabled)
        )

        self.pages = QStackedWidget()
        self.library = library
        for page in (self.welcome, library, self.overview,
                       self.beaten, self.stats):
            self.pages.addWidget(page)

        self.sidebar = QListWidget()
        self.sidebar.addItems(PAGES)
        self.sidebar.setFixedWidth(150)
        self.sidebar.setStyleSheet("QListWidget::item { padding: 8px; }")
        self.sidebar.setCurrentRow(0)
        self.sidebar.itemClicked.connect(self.choose_page)
        self.sidebar.itemActivated.connect(self.choose_page)  # Enter key

        everything = QHBoxLayout()
        everything.addWidget(self.sidebar)
        everything.addWidget(self.pages, stretch=1)
        content = QWidget()
        content.setLayout(everything)
        self.setCentralWidget(content)

    def choose_page(self):
        """Show the page that was clicked in the sidebar."""
        name = PAGES[self.sidebar.currentRow()]
        if name == "Welcome":
            self.pages.setCurrentWidget(self.welcome)
        elif name == "Library":
            self.show_library()
        elif name == "Games beaten":
            self.beaten.refresh()
            self.pages.setCurrentWidget(self.beaten)
        else:
            self.stats.refresh()
            self.pages.setCurrentWidget(self.stats)

    def create_cover_view(self):
        """Create the grid with covers."""
        self.cover_list = QListWidget()
        self.cover_list.setViewMode(QListWidget.ViewMode.IconMode)
        self.cover_list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.cover_list.setMovement(QListWidget.Movement.Static)
        self.cover_list.setIconSize(COVER_SIZE)
        self.cover_list.setGridSize(QSize(175, 310))
        self.cover_list.setWordWrap(True)
        self.cover_list.setUniformItemSizes(True)  # Faster with many games

        self.stars = stars.StarDelegate(self.cover_list)
        self.cover_list.setItemDelegate(self.stars)
        # Queued: wait until Qt has handled the click. Otherwise the list is refreshed
        # while Qt is still using it.
        self.stars.chosen.connect(
            self.on_star_clicked, Qt.ConnectionType.QueuedConnection
        )
        self.connect_mouse(self.cover_list)

    def create_list_view(self):
        """Create the table with details."""
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(list(COLUMNS.values()))
        self.table.verticalHeader().hide()
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)

        self.table.setSortingEnabled(True)
        self.table.sortByColumn(0, Qt.SortOrder.AscendingOrder)

        for number, width in enumerate([220, 90, 160, 150, 150, 130, 150]):
            self.table.setColumnWidth(number, width)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.connect_mouse(self.table)

    def connect_mouse(self, view):
        """Give both views the same double-click and right-click behavior."""
        view.itemDoubleClicked.connect(self.on_double_click)
        view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        view.customContextMenuRequested.connect(
            lambda position: self.show_menu(view, position)
        )

    def on_double_click(self, item):
        """Open the overview, unless the stars were clicked."""
        if self.view_stack.currentWidget() == self.cover_list and self.stars.clicked_on_stars:
            return
        self.show_overview(item.data(Qt.ItemDataRole.UserRole))

    def switch_view(self, list_on):
        """Switch between covers and list, and remember the choice."""
        self.view_stack.setCurrentIndex(int(list_on))
        self.settings.setValue("list_view", list_on)
        self.show_games()

    # ---------- Launchers and locations ----------

    def is_linked(self, name):
        """Should the games of this launcher be shown? Yes by default."""
        return self.settings.value(f"launcher_{name}", True, type=bool)

    def link_launcher(self, name, enabled):
        """Link or unlink a launcher."""
        self.settings.setValue(f"launcher_{name}", enabled)
        self.scan()

    def scan(self):
        """Search for installed games again."""
        chosen = [name for name in importer.LAUNCHERS if self.is_linked(name)]
        counts = importer.import_all(self.db, chosen)

        self.welcome.refresh(
            [(name, launcher.is_available(), name in chosen, counts.get(name, 0))
             for name, launcher in importer.LAUNCHERS.items()],
            [(path, counts[path]) for path in database.read_locations(self.db)],
        )
        self.show_games()
        self.loader.start()  # Does nothing if it is already running

    def add_folder(self):
        """Let the user choose a folder and scan it right away."""
        path = QFileDialog.getExistingDirectory(self, "Choose the folder that contains your games")
        if not path:
            return

        count_before = len(database.find_games(self.db))
        database.add_location(self.db, path)
        self.scan()
        new = len(database.find_games(self.db)) - count_before
        self.statusBar().showMessage(f"{new} new games found in {path}")

    def fill_remove_menu(self):
        """List all chosen folders in the submenu."""
        self.remove_menu.clear()
        locations = database.read_locations(self.db)
        if not locations:
            self.remove_menu.addAction("No folders yet").setEnabled(False)
        for path in locations:
            action = self.remove_menu.addAction(path)
            # path=path makes each lambda remember its own folder.
            action.triggered.connect(lambda _, path=path: self.remove_folder(path))

    def remove_folder(self, path):
        """Remove a folder from the list. The games stay on disk."""
        database.remove_location(self.db, path)
        self.scan()

    # ---------- Loading details ----------

    def details_ready(self, count):
        """Refresh the window when new details were loaded."""
        if count:
            self.show_games()
            self.statusBar().showMessage(f"Loaded details for {count} games")
        # Nothing loaded: only replace the progress message.
        elif self.statusBar().currentMessage().startswith("Loading details"):
            self.statusBar().showMessage("Could not load details")

    def closeEvent(self, event):
        """Called by Qt when the window is closed."""
        # Hide the window right away. The thread may need a few seconds to finish its
        # current game.
        self.hide()
        self.overview.stop()
        self.loader.requestInterruption()
        self.loader.wait()
        event.accept()

    # ---------- Games ----------

    def show_games(self):
        """Show the games that match the filters."""
        # Get the games of all tabs first, so they can be counted.
        all_games = database.find_games(
            self.db,
            search_text=self.search_box.text(),
            store=self.store_filter.currentData(),
        )

        self.tabs.setTabText(0, f"All ({len(all_games)})")
        for number, status in enumerate(STATUSES, start=1):
            count = len([game for game in all_games if game["status"] == status])
            self.tabs.setTabText(number, f"{status} ({count})")

        # Tab 0 is "All", so the other tabs are one position ahead of STATUSES.
        games = all_games
        current_tab = self.tabs.currentIndex()
        if current_tab > 0:
            status = STATUSES[current_tab - 1]
            games = [game for game in all_games if game["status"] == status]

        # Only fill the view that is visible.
        if self.list_button.isChecked():
            self.fill_table(games)
        else:
            self.fill_covers(games)
        self.statusBar().showMessage(f"{len(games)} games")

    def refresh(self):
        """Show the games again, but keep the scroll position."""
        view = self.view_stack.currentWidget()
        scroll_position = view.verticalScrollBar().value()
        self.show_games()
        view.doItemsLayout()  # Makes sure the list knows its new height
        view.verticalScrollBar().setValue(scroll_position)

    def get_cover(self, game):
        """Return the cover of a game as an icon."""
        # Load each cover only once. This keeps searching fast.
        if game["cover"] not in self.covers:
            self.covers[game["cover"]] = load_cover(game["cover"])
        return self.covers[game["cover"]]

    def fill_covers(self, games):
        """Show the games in the cover grid."""
        self.cover_list.clear()
        for game in games:
            item = QListWidgetItem(self.get_cover(game), game["title"])
            item.setToolTip(
                f"{game['title']}\n"
                f"Store: {STORES[game['store']]}\n"
                f"Status: {game['status']}"
            )
            # Store the game in the item, so we know later which game was clicked.
            item.setData(Qt.ItemDataRole.UserRole, dict(game))
            self.cover_list.addItem(item)

    def fill_table(self, games):
        """Show the games in the table."""
        # Sorting while filling would move the rows around.
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(games))

        for row, game in enumerate(games):
            for number, column in enumerate(COLUMNS):
                value = game[column]
                if column == "rating":
                    value = stars.as_text(value)
                item = QTableWidgetItem()
                if column == "hours_to_beat" and value:
                    # Store it as a number, so 9 is sorted before 10.
                    item.setData(Qt.ItemDataRole.DisplayRole, float(value))
                else:
                    item.setText(value)
                item.setToolTip(value)  # In case the text does not fit
                item.setData(Qt.ItemDataRole.UserRole, dict(game))
                self.table.setItem(row, number, item)

        self.table.setSortingEnabled(True)

    def show_overview(self, game):
        """Open the page about one game."""
        self.overview.load(game)
        self.pages.setCurrentWidget(self.overview)

    def show_library(self):
        """Go back to the library."""
        self.sidebar.setCurrentRow(PAGES.index("Library"))
        self.pages.setCurrentWidget(self.library)

    def on_star_clicked(self, index, star):
        """A star below a cover was clicked."""
        game = index.data(Qt.ItemDataRole.UserRole)
        if game:
            self.set_rating(game, star)

    def set_rating(self, game, star):
        """Save the rating. Clicking the same star again removes it."""
        if str(star) == game["rating"]:
            star = 0
        database.update_rating(self.db, game["id"], star)
        self.on_game_changed(game["id"])

    def mark_beaten(self, game):
        """Ask for the year and add the game to Games beaten."""
        this_year = date.today().year
        year, chosen = QInputDialog.getInt(
            self, "Mark as beaten", f"In which year did you beat {game['title']}?",
            this_year, beaten.FIRST_YEAR, this_year,
        )
        if chosen:
            database.add_beaten(self.db, game["title"], year)
            database.update_status(self.db, game["id"], "Completed")
            self.on_game_changed(game["id"])
            self.statusBar().showMessage(f"{game['title']} added to {year}")

    def on_game_changed(self, game_id):
        """Refresh the list, and the overview if it shows this game."""
        self.refresh()
        if self.overview.game and self.overview.game["id"] == game_id:
            self.overview.update_game(database.read_game(self.db, game_id))

    def pick_random(self):
        """Suggest a random installed game. The user decides what happens next."""
        games = [dict(game) for game in database.find_games(self.db)]
        if not games:
            self.statusBar().showMessage("No games yet. Add a launcher or folder first.")
            return

        window = random_game.RandomGameDialog(games, self.get_cover, self)
        window.exec()
        if window.choice == "play":
            self.start_game(window.game)
        elif window.choice == "view":
            self.show_overview(window.game)

    def start_game(self, game):
        """Start a game."""
        if launch.uses_launcher(game):
            if game["store"] == "gog" and heroic.is_incomplete(game["store_id"]):
                answer = QMessageBox.question(
                    self, "Download not finished",
                    f"Heroic has not finished downloading {game['title']}.\n"
                    "Finish or repair the installation in Heroic first.\n\n"
                    "Try to start it anyway?",
                )
                if answer != QMessageBox.StandardButton.Yes:
                    return
            error = launch.start_via_launcher(game)
        else:
            # Ask for the program if we do not know which one to start.
            if not launch.pick_executable(game) and not self.ask_executable(game):
                return
            error = launch.start_program(game)

        self.statusBar().showMessage(error or f"{game['title']} is starting...")

    def ask_executable(self, game):
        """Let the user choose the program of a game."""
        path, _ = QFileDialog.getOpenFileName(
            self, f"Choose the program for {game['title']}", game["working_dir"],
            "Programs (*.exe *.EXE *.sh)",
        )
        if not path:
            return False
        database.update_executable(self.db, game["id"], path)
        game["custom_executable"] = path
        return True

    def show_menu(self, view, position):
        """Show the context menu."""
        item = view.itemAt(position)
        if item is None:
            return  # The click was not on a game
        game = item.data(Qt.ItemDataRole.UserRole)

        menu = QMenu(self)
        menu.addAction("Play", lambda: self.start_game(game))
        menu.addAction("Overview", lambda: self.show_overview(game))
        if game["store"] != "steam":
            menu.addAction("Choose program...", lambda: self.choose_other_executable(game))
        menu.addAction("Mark as beaten...", lambda: self.mark_beaten(game))

        ratingmenu = menu.addMenu("Rate")
        for star in range(1, stars.STAR_COUNT + 1):
            action = ratingmenu.addAction("★" * star)
            action.setCheckable(True)
            action.setChecked(str(star) == game["rating"])
            action.triggered.connect(lambda _, star=star: self.set_rating(game, star))

        menu.addSeparator()
        menu.addAction("Search on HowLongToBeat", lambda: self.open_hltb(game))
        menu.addAction("Set time to beat...", lambda: self.ask_hours_to_beat(game))
        menu.addSeparator()
        for status in STATUSES:
            action = menu.addAction(status)
            action.setCheckable(True)  # Check mark for the current status
            action.setChecked(status == game["status"])
            action.triggered.connect(
                lambda _, status=status: self.update_status(game, status)
            )
        menu.exec(view.viewport().mapToGlobal(position))

    def choose_other_executable(self, game):
        """Let the user choose another program."""
        if self.ask_executable(game):
            self.show_games()

    def open_hltb(self, game):
        """Search for the game on HowLongToBeat in the browser."""
        url = QUrl("https://howlongtobeat.com/")
        query = QUrlQuery()
        query.addQueryItem("q", game["title"])
        url.setQuery(query)
        QDesktopServices.openUrl(url)

    def ask_hours_to_beat(self, game):
        """Let the user enter how many hours it takes to beat the game."""
        hours, chosen = QInputDialog.getDouble(
            self, "How long to beat", f"Hours to beat {game['title']} (0 = empty):",
            float(game["hours_to_beat"] or 0), 0, 9999, 1,
        )
        if chosen:
            # 0 is stored as an empty text.
            database.update_hours_to_beat(self.db, game["id"], str(hours) if hours else "")
            self.refresh()

    def update_status(self, game, status):
        """Give the game another status."""
        database.update_status(self.db, game["id"], status)
        self.refresh()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("SaveRoom")
    # Link the window to its menu shortcut, which only exists after install.sh.
    if QStandardPaths.locate(
        QStandardPaths.StandardLocation.ApplicationsLocation, "saveroom.desktop"
    ):
        app.setDesktopFileName("saveroom")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
