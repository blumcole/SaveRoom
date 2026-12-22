"""Scans the computer and saves all games in the database."""

from pathlib import Path

import bottles
import covers
import database
import heroic
import lutris
import folders
import steam

# The launchers we know. To add one, create a module with is_available() and
# read_games(), and add it here.
LAUNCHERS = {
    "Steam": steam,
    "Heroic": heroic,
    "Lutris": lutris,
    "Bottles": bottles,
}


def is_inside(folder, parents):
    """Is this folder one of the parents, or inside one of them?"""
    return any(Path(folder).is_relative_to(parent) for parent in parents)


def import_all(db, chosen=tuple(LAUNCHERS)):
    """Find the games of the chosen launchers and in the chosen folders.

    Returns a dictionary with the number of games per launcher and per folder.
    """
    games = []
    counts = {}

    for name in chosen:
        try:
            found = LAUNCHERS[name].read_games()
        except Exception as error:
            # A launcher may store its files differently after an update. Skip it
            # then, so everything else keeps working.
            print(f"Could not read {name}: {error!r}")
            found = []
        games += found
        counts[name] = len(found)

    # A launcher can have games in a folder that was also chosen by the user. Skip
    # those, otherwise they are listed twice.
    launcher_folders = [game["working_dir"] for game in games if game["working_dir"]]
    known = {(game["store"], game["store_id"]) for game in games}

    for location in database.read_locations(db):
        # Ignore launcher folders that contain the whole chosen folder: they do not
        # tell which game is inside.
        smaller_folders = [
            folder for folder in launcher_folders if not is_inside(location, [folder])
        ]
        counts[location] = 0
        for game in folders.read_games(location):
            key = (game["store"], game["store_id"])
            if key in known or is_inside(game["working_dir"], smaller_folders):
                continue
            known.add(key)
            games.append(game)
            counts[location] += 1

    # GOG games have no cover on disk, but Heroic often knows the URL.
    gog_covers = heroic.read_covers()
    for game in games:
        if game["store"] == "gog" and not game["cover"]:
            game["cover"] = gog_covers.get(game["store_id"], "")
        game["cover"] = covers.find_on_disk(game)

    database.save_games(db, games)
    return counts


if __name__ == "__main__":
    db = database.open_database()
    for name, count in import_all(db).items():
        print(f"{name}: {count} games")
