"""Downloads covers and keeps track of where they are stored."""

import os
from pathlib import Path

import requests

CACHE_HOME = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
CACHE_FOLDER = Path(CACHE_HOME) / "saveroom"
COVER_FOLDER = CACHE_FOLDER / "covers"


def cover_path(game):
    """Return the file in which the cover of this game is stored."""
    # A / in the id would create a folder.
    store_id = game["store_id"].replace("/", "_")
    return COVER_FOLDER / f"{game['store']}_{store_id}.jpg"


def find_on_disk(game):
    """Return the file if the cover was downloaded before, otherwise the URL."""
    path = cover_path(game)
    if game["cover"].startswith("http") and path.exists():
        return str(path)
    return game["cover"]


def download_cover(game):
    """Download one cover. Returns the file, or "" if it failed."""
    COVER_FOLDER.mkdir(parents=True, exist_ok=True)
    path = cover_path(game)
    try:
        response = requests.get(game["cover"], timeout=20)
        response.raise_for_status()
    except requests.RequestException:
        return ""  # It is tried again at the next scan
    path.write_bytes(response.content)
    return str(path)
