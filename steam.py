"""Finds the Steam games installed on this computer."""

import re
import shlex
from pathlib import Path

# The location depends on the distribution and the type of installation.
POSSIBLE_FOLDERS = [
    Path.home() / ".local/share/Steam",
    Path.home() / ".steam/steam",
    Path.home() / ".steam/debian-installation",  # Debian and Ubuntu
    Path.home() / ".var/app/com.valvesoftware.Steam/.local/share/Steam",  # Flatpak
    Path.home() / "snap/steam/common/.local/share/Steam",  # Snap
]

# Steam lists these tools as games too.
NOT_GAMES = ("Proton ", "Steam Linux Runtime", "Steamworks Common")


def find_steam_folder():
    """Return the Steam folder, or None if there is none."""
    for folder in POSSIBLE_FOLDERS:
        if (folder / "steamapps").exists():
            return folder
    return None


def is_available():
    """Is Steam on this computer?"""
    return find_steam_folder() is not None


def read_values(text, key):
    """Return all values of a key in a Steam file."""
    # Matches for example:  "name"    "Doom"
    return re.findall(rf'"{key}"\s+"([^"]*)"', text)


def find_cover(steam_folder, app_id):
    """Find the portrait cover that Steam already downloaded."""
    cover_folder = steam_folder / "appcache/librarycache" / app_id
    for name in ("library_600x900.jpg", "library_capsule.jpg"):
        for file in cover_folder.rglob(name):
            return str(file)
    return ""


def read_games():
    """Return all installed Steam games."""
    steam_folder = find_steam_folder()
    if steam_folder is None:
        print("Steam was not found.")
        return []

    # First find out which folders contain Steam games.
    folders_file = steam_folder / "steamapps/libraryfolders.vdf"
    if not folders_file.exists():
        print("Steam has no game folders yet.")
        return []
    text = folders_file.read_text(encoding="utf-8")

    games = []
    for folder in read_values(text, "path"):
        for file in Path(folder, "steamapps").glob("appmanifest_*.acf"):
            content = file.read_text(encoding="utf-8")
            app_ids = read_values(content, "appid")
            titles = read_values(content, "name")
            if not app_ids or not titles:
                continue  # Skip damaged files
            app_id, title = app_ids[0], titles[0]

            if title.startswith(NOT_GAMES):
                continue

            games.append({
                "store": "steam",
                "store_id": app_id,
                "title": title,
                "cover": find_cover(steam_folder, app_id),
                "executable": "",
                "working_dir": "",
                "arguments": "",
                "launch_command": shlex.join(["xdg-open", f"steam://rungameid/{app_id}"]),
            })
    return games


if __name__ == "__main__":
    found = read_games()
    for game in found:
        print(game["title"])
    print(f"{len(found)} Steam games found")
