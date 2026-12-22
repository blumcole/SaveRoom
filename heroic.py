"""Reads installed games and covers from the Heroic Games Launcher.

Heroic can install games from GOG, Epic and Amazon, and also has games added by
the user. Every store has its own files in Heroic.
"""

import json
import shlex
from pathlib import Path

# Regular installation or Flatpak.
POSSIBLE_FOLDERS = [
    Path.home() / ".config/heroic",
    Path.home() / ".var/app/com.heroicgameslauncher.hgl/config/heroic",
]


def is_available():
    """Is Heroic on this computer?"""
    return any(folder.is_dir() for folder in POSSIBLE_FOLDERS)


def read_json(filename):
    """Return the content of a Heroic file, or an empty dictionary."""
    for folder in POSSIBLE_FOLDERS:
        file = folder / filename
        if file.exists():
            try:
                return json.loads(file.read_text(encoding="utf-8"))
            except ValueError:  # The file is damaged or being written
                print(f"Could not read {file}")
                return {}
    return {}


def read_library(filename, list_name):
    """Return all owned games of a store, by id."""
    games = read_json(f"store_cache/{filename}").get(list_name, [])
    return {game["app_name"]: game for game in games}


def read_covers():
    """Return the cover URL of every GOG id."""
    return {
        gog_id: game.get("art_square") or ""
        for gog_id, game in read_library("gog_library.json", "games").items()
    }


def read_gog_folders():
    """Return the folder in which Heroic installed each GOG game."""
    # The library also has "is_installed", but that is not always correct.
    # installed.json lists what is really installed.
    return {
        game["appName"]: game["install_path"]
        for game in read_json("gog_store/installed.json").get("installed", [])
        if not game.get("is_dlc")
    }


def read_epic_folders():
    """Return the folder of each Epic game."""
    # Heroic uses the program "legendary" for Epic.
    installed = read_json("legendaryConfig/legendary/installed.json")
    return {
        epic_id: game["install_path"]
        for epic_id, game in installed.items()
        if not game.get("is_dlc")
    }


def read_amazon_folders():
    """Return the folder of each Amazon game."""
    # Heroic uses the program "nile" for Amazon.
    installed = read_json("nile_config/nile/installed.json")
    return {game["id"]: game["path"] for game in installed}


def is_incomplete(gog_id):
    """Is the download of this GOG game unfinished?"""
    # Heroic keeps this file while a download is running or interrupted.
    folder = read_gog_folders().get(gog_id)
    return folder is not None and Path(folder, ".gogdl-resume").exists()


def make_game(store, store_id, runner, app_id, title, cover, folder):
    """Create a game that is started by Heroic."""
    link = f"heroic://launch?appName={app_id}&runner={runner}"
    return {
        "store": store,
        "store_id": store_id,
        "title": title,
        "cover": cover,
        "executable": "",
        "working_dir": folder,
        "arguments": "",
        "launch_command": shlex.join(["xdg-open", link]),
    }


def read_games():
    """Return all games installed through Heroic."""
    # For each store: our name, the name Heroic uses ("runner"), the installed games
    # and all owned games.
    stores = [
        ("gog", "gog", read_gog_folders(),
         read_library("gog_library.json", "games")),
        ("epic", "legendary", read_epic_folders(),
         read_library("legendary_library.json", "library")),
        ("amazon", "nile", read_amazon_folders(),
         read_library("nile_library.json", "library")),
    ]

    games = []
    for store, runner, folders, library in stores:
        for app_id, folder in folders.items():
            if not Path(folder).is_dir():
                continue  # The folder is gone, so the game is too
            # Use the folder name if the game is not in the library.
            known = library.get(app_id, {})
            title = known.get("title") or Path(folder).name
            cover = known.get("art_square") or ""
            games.append(make_game(store, app_id, runner, app_id, title, cover, folder))

    # Games the user added to Heroic.
    for game in read_json("sideload_apps/library.json").get("games", []):
        app_id = game["app_name"]
        program = game.get("install", {}).get("executable") or ""
        cover = game.get("art_square") or ""
        games.append(make_game(
            "other", f"heroic-{app_id}", "sideload", app_id, game["title"],
            cover.removeprefix("file://"),
            str(Path(program).parent) if program else "",
        ))
    return games


if __name__ == "__main__":
    for game in read_games():
        print(f"[{game['store']}] {game['title']}")
    print(f"{len(read_covers())} GOG covers known by Heroic")
