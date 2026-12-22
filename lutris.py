"""Reads installed games from Lutris."""

import shlex
import sqlite3
from pathlib import Path

# Regular installation or Flatpak.
POSSIBLE_FOLDERS = [
    Path.home() / ".local/share/lutris",
    Path.home() / ".var/app/net.lutris.Lutris/data/lutris",
]

# IS NOT also works when a value is NULL. Steam games are skipped, because steam.py
# already finds those.
FIND_GAMES = """
SELECT id, name, slug, directory FROM games
WHERE installed = 1 AND name IS NOT NULL
  AND runner IS NOT 'steam' AND service IS NOT 'steam'
"""


def find_lutris_folder():
    """Return the folder with the Lutris database, or None if there is none."""
    for folder in POSSIBLE_FOLDERS:
        if (folder / "pga.db").exists():
            return folder
    return None


def is_available():
    """Does Lutris have a library on this computer?"""
    return find_lutris_folder() is not None


def read_games():
    """Return all games installed through Lutris."""
    lutris_folder = find_lutris_folder()
    if lutris_folder is None:
        return []

    # mode=ro: read-only, so Lutris can never be changed by accident.
    url = (lutris_folder / "pga.db").as_uri() + "?mode=ro"
    db = sqlite3.connect(url, uri=True)
    db.row_factory = sqlite3.Row
    rows = db.execute(FIND_GAMES).fetchall()
    db.close()

    games = []
    for row in rows:
        cover = lutris_folder / "coverart" / f"{row['slug']}.jpg"
        games.append({
            "store": "lutris",
            "store_id": str(row["id"]),
            "title": row["name"],
            "cover": str(cover) if cover.exists() else "",
            "executable": "",
            "working_dir": row["directory"] or "",
            "arguments": "",
            "launch_command": shlex.join(["xdg-open", f"lutris:rungameid/{row['id']}"]),
        })
    return games


if __name__ == "__main__":
    if not is_available():
        print("Lutris has no library on this computer.")
    for game in read_games():
        print(game["title"])
