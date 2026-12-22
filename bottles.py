"""Reads the games in the Bottles library.

Only programs added to the Library in Bottles are included, because a bottle
also contains many tools that are not games.
"""

import re
import shlex
import shutil
from pathlib import Path

FLATPAK_FOLDER = Path.home() / ".var/app/com.usebottles.bottles/data/bottles"
POSSIBLE_FOLDERS = [FLATPAK_FOLDER, Path.home() / ".local/share/bottles"]


def find_library():
    """Return the library file, or None if there is none."""
    for folder in POSSIBLE_FOLDERS:
        if (folder / "library.yml").exists():
            return folder / "library.yml"
    return None


def is_available():
    """Does Bottles have a library on this computer?"""
    return find_library() is not None


def read_value(text, key, indent):
    """Return the value of a key at the given indentation."""
    # The file is YAML, where the indentation shows what a line belongs to. We only
    # need two values, so this avoids an extra dependency.
    found = re.search(rf"^ {{{indent}}}{key}: (.+)$", text, re.MULTILINE)
    return found[1].strip().strip("'\"") if found else ""


def read_games():
    """Return all games in the Bottles library."""
    library = find_library()
    if library is None:
        return []

    if FLATPAK_FOLDER in library.parents or not shutil.which("bottles-cli"):
        command = ["flatpak", "run", "--command=bottles-cli", "com.usebottles.bottles"]
    else:
        command = ["bottles-cli"]

    games = []
    # Every entry starts with a line that is not indented. Split there.
    for block in re.split(r"^(?=\S)", library.read_text(encoding="utf-8"), flags=re.MULTILINE):
        title = read_value(block, "name", 2)
        bottle = read_value(block, "name", 4)  # Nested below "bottle:"
        if not title or not bottle:
            continue  # The launch command needs a bottle
        games.append({
            "store": "bottles",
            "store_id": f"{bottle}/{title}",
            "title": title,
            "cover": "",
            "executable": "",
            "working_dir": "",
            "arguments": "",
            "launch_command": shlex.join(command + ["run", "-b", bottle, "-p", title]),
        })
    return games


if __name__ == "__main__":
    if not is_available():
        print("Bottles has no library on this computer.")
    for game in read_games():
        print(game["title"])
