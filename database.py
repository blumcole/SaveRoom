"""Stores games and locations in an SQLite database and finds them again."""

import os
import sqlite3
from pathlib import Path

# Follow the XDG standard, so the user can choose another location for all app data.
DATA_HOME = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share"
DATA_FOLDER = Path(DATA_HOME) / "saveroom"
DATABASE = DATA_FOLDER / "games.db"

# UNIQUE: the same game from the same store can only be stored once.
CREATE_GAMES = """
CREATE TABLE IF NOT EXISTS games (
    id        INTEGER PRIMARY KEY,
    store     TEXT NOT NULL,
    store_id  TEXT NOT NULL,
    title     TEXT NOT NULL,
    installed INTEGER NOT NULL DEFAULT 0,
    cover     TEXT NOT NULL DEFAULT '',
    status    TEXT NOT NULL DEFAULT 'No status',
    UNIQUE (store, store_id)
)
"""

# The folders chosen in the Locations menu.
CREATE_LOCATIONS = "CREATE TABLE IF NOT EXISTS locations (path TEXT PRIMARY KEY)"

# A game can have several user screenshots, so they have their own table.
CREATE_SCREENSHOTS = """
CREATE TABLE IF NOT EXISTS screenshots (
    id      INTEGER PRIMARY KEY,
    game_id INTEGER NOT NULL,
    path    TEXT NOT NULL
)
"""

# Beaten games are separate from the library, so console games and removed games can
# be tracked too.
CREATE_BEATEN = """
CREATE TABLE IF NOT EXISTS beaten (
    id    INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    year  INTEGER NOT NULL,
    UNIQUE (title, year)
)
"""

# These columns were added later. CREATE TABLE does not change an existing table, so
# open_database adds the missing ones.
EXTRA_COLUMNS = [
    "executable",  # The program found by the scanner
    "working_dir",  # The folder in which the game must start
    "arguments",  # Extra options for the program
    "launch_command",  # The command a launcher uses to start the game
    "custom_executable",  # The program chosen by the user
    "genre",
    "publisher",
    "developer",
    "country",
    "hours_to_beat",  # Entered by the user
    "details_known",  # "yes" once the details were looked up
    "gamedb_id",  # The id of the game in GameDB
    "rating",  # "1" to "5", or empty
]

# status, custom_executable and the details are left out of the update on purpose, so
# they are kept when scanning again.
SAVE_GAME = """
INSERT INTO games (store, store_id, title, installed, cover,
                   executable, working_dir, arguments, launch_command, status)
VALUES (:store, :store_id, :title, 1, :cover,
        :executable, :working_dir, :arguments, :launch_command, 'No status')
ON CONFLICT (store, store_id) DO UPDATE SET
    title          = excluded.title,
    installed      = 1,
    cover          = excluded.cover,
    executable     = excluded.executable,
    working_dir    = excluded.working_dir,
    arguments      = excluded.arguments,
    launch_command = excluded.launch_command
"""


def open_database():
    """Open the database. It is created if it does not exist."""
    DATA_FOLDER.mkdir(parents=True, exist_ok=True)
    database = sqlite3.connect(DATABASE)

    # Makes it possible to use game["title"] instead of game[3].
    database.row_factory = sqlite3.Row

    database.execute(CREATE_GAMES)
    database.execute(CREATE_LOCATIONS)
    database.execute(CREATE_SCREENSHOTS)
    database.execute(CREATE_BEATEN)

    columns = [row["name"] for row in database.execute("PRAGMA table_info(games)")]
    for column in EXTRA_COLUMNS:
        if column not in columns:
            database.execute(
                f"ALTER TABLE games ADD COLUMN {column} TEXT NOT NULL DEFAULT ''"
            )
    return database


def save_games(database, games):
    """Save all games that are installed now."""
    with database:
        # Mark everything as not installed first. The games that were found get a 1
        # again below. Removed games stay in the table, so their status is kept.
        database.execute("UPDATE games SET installed = 0")
        for game in games:
            database.execute(SAVE_GAME, game)


def find_games(database, search_text="", store="", status=""):
    """Return the installed games that match the filters, sorted by title."""
    sql = "SELECT * FROM games WHERE installed = 1 AND title LIKE ?"
    values = [f"%{search_text}%"]

    if store:
        sql += " AND store = ?"
        values.append(store)
    if status:
        sql += " AND status = ?"
        values.append(status)

    sql += " ORDER BY title COLLATE NOCASE"
    return database.execute(sql, values).fetchall()


def read_game(database, game_id):
    """Return one game as a dictionary."""
    row = database.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
    return dict(row)


def update_status(database, game_id, status):
    """Change the status of a game."""
    with database:
        database.execute(
            "UPDATE games SET status = ? WHERE id = ?", (status, game_id)
        )


def update_rating(database, game_id, stars):
    """Save the number of stars. 0 removes the rating."""
    with database:
        database.execute(
            "UPDATE games SET rating = ? WHERE id = ?",
            (str(stars) if stars else "", game_id),
        )


def find_without_cover(database):
    """Return the installed games whose cover still has to be downloaded."""
    return database.execute(
        "SELECT * FROM games WHERE installed = 1 AND cover LIKE 'http%'"
    ).fetchall()


def update_cover(database, game_id, path):
    """Remember where the downloaded cover is stored."""
    with database:
        database.execute("UPDATE games SET cover = ? WHERE id = ?", (path, game_id))


def update_executable(database, game_id, path):
    """Remember which program the user chose for this game."""
    with database:
        database.execute(
            "UPDATE games SET custom_executable = ? WHERE id = ?", (path, game_id)
        )


def update_hours_to_beat(database, game_id, hours):
    """Save how many hours it takes to beat the game."""
    with database:
        database.execute(
            "UPDATE games SET hours_to_beat = ? WHERE id = ?", (hours, game_id)
        )


def find_without_details(database):
    """Return the installed games without details."""
    return database.execute(
        "SELECT * FROM games WHERE installed = 1 AND details_known = ''"
    ).fetchall()


def save_details(database, game_id, details):
    """Save the genre, publisher, developer and country of a game."""
    with database:
        database.execute(
            """UPDATE games SET genre = ?, publisher = ?, developer = ?, country = ?,
               details_known = 'yes' WHERE id = ?""",
            (details["genre"], details["publisher"], details["developer"],
             details["country"], game_id),
        )


def save_gamedb_id(database, game_id, gamedb_id):
    """Remember the GameDB id, so it only has to be looked up once."""
    with database:
        database.execute(
            "UPDATE games SET gamedb_id = ? WHERE id = ?", (gamedb_id, game_id)
        )


def read_locations(database):
    """Return all chosen folders."""
    rows = database.execute("SELECT path FROM locations ORDER BY path")
    return [row["path"] for row in rows]


def add_location(database, path):
    """Remember a folder. Does nothing if it is already known."""
    with database:
        database.execute("INSERT OR IGNORE INTO locations (path) VALUES (?)", (path,))


def remove_location(database, path):
    """Forget a folder. The files on disk are not touched."""
    with database:
        database.execute("DELETE FROM locations WHERE path = ?", (path,))


def read_screenshots(database, game_id):
    """Return the files of the user screenshots of a game."""
    rows = database.execute(
        "SELECT path FROM screenshots WHERE game_id = ? ORDER BY id", (game_id,)
    )
    return [row["path"] for row in rows]


def add_screenshot(database, game_id, path):
    """Add a user screenshot to a game."""
    with database:
        database.execute(
            "INSERT INTO screenshots (game_id, path) VALUES (?, ?)", (game_id, path)
        )


def remove_screenshot(database, path):
    """Forget a user screenshot."""
    with database:
        database.execute("DELETE FROM screenshots WHERE path = ?", (path,))


def read_titles(database):
    """Return all known titles, including those of removed games."""
    rows = database.execute("SELECT DISTINCT title FROM games ORDER BY title")
    return [row["title"] for row in rows]


def read_beaten(database):
    """Return all beaten games, most recent year first."""
    return database.execute(
        "SELECT * FROM beaten ORDER BY year DESC, title COLLATE NOCASE"
    ).fetchall()


def add_beaten(database, title, year):
    """Save a beaten game. Returns False if it was already there."""
    with database:
        result = database.execute(
            "INSERT OR IGNORE INTO beaten (title, year) VALUES (?, ?)",
            (title, year),
        )
    return result.rowcount == 1


def remove_beaten(database, number):
    """Remove a beaten game."""
    with database:
        database.execute("DELETE FROM beaten WHERE id = ?", (number,))


if __name__ == "__main__":
    db = open_database()
    print(f"Database: {DATABASE}")
    print(f"Number of games: {len(find_games(db))}")
    print(f"Locations: {read_locations(db)}")
