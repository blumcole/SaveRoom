"""Finds games in the folders chosen by the user."""

import json
from pathlib import Path

# Programs with these words in their name are usually not the game itself.
NOT_A_GAME = ("unins", "setup", "redist", "crash", "config", "server", "editor")

# drive_c contains the Windows files of Wine, not a game.
SKIP = ("drive_c",)


def find_path(folder, windows_path):
    """Find a Windows path, ignoring upper and lower case."""
    path = folder
    for part in windows_path.replace("\\", "/").split("/"):
        for file in path.iterdir():
            if file.name.lower() == part.lower():
                path = file
                break
        else:
            return None  # This part of the path does not exist
    return path


def read_gog_game(info_file):
    """Create a game from a goggame file, or None if it is a DLC."""
    # utf-8-sig also handles the invisible character that Windows sometimes puts at
    # the start of a file.
    info = json.loads(info_file.read_text(encoding="utf-8-sig"))
    if info["gameId"] != info.get("rootGameId", info["gameId"]):
        return None  # A DLC belongs to another game

    folder = info_file.parent
    game = {
        "store": "gog",
        "store_id": info["gameId"],
        "title": info["name"],
        "cover": "",
        "executable": "",
        "working_dir": str(folder),
        "arguments": "",
        "launch_command": "",  # No launcher, we start the game ourselves
    }

    # GOG tells which program starts the game: the "primary" task.
    for task in info.get("playTasks", []):
        if task.get("isPrimary") and task.get("path"):
            executable = find_path(folder, task["path"])
            working_dir = find_path(folder, task["workingDir"]) if task.get("workingDir") else folder
            if executable and working_dir:
                game["executable"] = str(executable)
                game["working_dir"] = str(working_dir)
                game["arguments"] = task.get("arguments") or ""
    return game


def find_programs(folder):
    """Return all programs in a folder, up to three levels deep."""
    programs = []
    for pattern in ("*", "*/*", "*/*/*"):
        for file in folder.glob(pattern):
            name = file.name.lower()
            if not (name.endswith(".exe") or name == "start.sh"):
                continue
            if any(word in name for word in NOT_A_GAME):
                continue
            programs.append(file)
    return programs


def read_loose_game(folder):
    """Create a game from a folder with a program in it, otherwise None."""
    programs = find_programs(folder)
    if not programs:
        return None

    # Only a single program is certain to be the right one. Otherwise this stays empty
    # and the app asks when the game is started.
    executable = programs[0] if len(programs) == 1 else None
    return {
        "store": "other",
        "store_id": str(folder),  # The path is unique, so it can be used as id
        "title": folder.name,
        "cover": "",
        "executable": str(executable) if executable else "",
        "working_dir": str(executable.parent if executable else folder),
        "arguments": "",
        "launch_command": "",  # No launcher, we start the game ourselves
    }


def read_games(location):
    """Return all games in a chosen folder."""
    location = Path(location)
    if not location.is_dir():
        print(f"Folder not found: {location}")
        return []

    # Steam folders are already read by steam.py.
    if "steamapps" in location.parts or (location / "steamapps").exists():
        return []

    games = []
    gog_folders = []

    # First look for GOG games, in the folder itself and up to two levels deep.
    for pattern in ("", "*/", "*/*/"):
        for info_file in location.glob(pattern + "goggame-*.info"):
            game = read_gog_game(info_file)
            if game:
                games.append(game)
                gog_folders.append(info_file.parent)

    # If the chosen folder is a GOG game itself, we are done.
    if location in gog_folders:
        return games

    # A program directly in the folder means the folder itself is the game. Otherwise
    # every folder inside it may be a game.
    if any(file.suffix.lower() == ".exe" for file in location.iterdir()):
        folders = [location]
    else:
        folders = [folder for folder in location.iterdir() if folder.is_dir()]

    for folder in folders:
        if folder.name.startswith(".") or folder.name in SKIP:
            continue
        if (folder / "steamapps").exists():
            continue
        # Skip folders in which a GOG game was found.
        if any(gog.is_relative_to(folder) for gog in gog_folders):
            continue
        game = read_loose_game(folder)
        if game:
            games.append(game)
    return games


if __name__ == "__main__":
    import sys

    if len(sys.argv) != 2:
        sys.exit("Usage: python folders.py /path/to/your/games")
    for game in read_games(sys.argv[1]):
        print(f"[{game['store']}] {game['title']}")
        print(f"    start: {game['executable'] or 'not chosen yet'}")
