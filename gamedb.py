"""Gets descriptions and screenshots from GameDB.

GameDB (https://app.lizardbyte.dev/GameDB/) is a public copy of IGDB data and
needs no account or key. Everything is cached on disk, so it is available
offline the next time.
"""

import hashlib
import json
from pathlib import Path

import covers
import details

BASE_URL = "https://app.lizardbyte.dev/GameDB/"
CACHE = covers.CACHE_FOLDER / "gamedb"
MAX_SCREENSHOTS = 8


def find_id(game):
    """Find the id of a game in GameDB. Returns "" if it is not there."""
    if game["store"] not in ("steam", "gog"):
        # Other games are found by title. GameDB has a list for every first two
        # letters: "Diablo IV" is in di.json.
        title = details.simplify(game["title"])
        entries = details.fetch_json(f"{BASE_URL}buckets/{title[:2]}.json")
        for gamedb_id, found in entries.items():
            if details.simplify(found["name"]) == title:
                return gamedb_id
        return ""

    # For Steam and GOG there are 256 lists of store ids, named after the first two
    # characters of the hash of the id.
    fingerprint = hashlib.sha256(game["store_id"].encode()).hexdigest()
    entries = details.fetch_json(
        f"{BASE_URL}store-index/v1/{game['store']}/{fingerprint[:2]}.json"
    )
    found = entries.get(game["store_id"], [])
    return str(found[0]) if found else ""


def fetch_info(gamedb_id):
    """Return all information about a game as a dictionary."""
    file = CACHE / f"{gamedb_id}.json"
    if file.exists():
        return json.loads(file.read_text(encoding="utf-8"))

    info = details.fetch_json(f"{BASE_URL}games/{gamedb_id}.json")
    CACHE.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(info), encoding="utf-8")
    return info


def fetch_image(url, size):
    """Download an image and return its path on disk."""
    if not url.startswith("//images.igdb.com/"):
        return ""  # Only download from the site we expect

    # The URL contains "t_thumb", a tiny image. Replacing that word gives a larger
    # size.
    url = "https:" + url.replace("t_thumb", size)
    file = CACHE / f"{size}_{url.split('/')[-1]}"
    if not file.exists():
        content = details.fetch(url).content
        CACHE.mkdir(parents=True, exist_ok=True)
        file.write_bytes(content)
    return str(file)


if __name__ == "__main__":
    number = find_id({"store": "gog", "store_id": "1207658995"})
    print(number, fetch_info(number)["summary"])
