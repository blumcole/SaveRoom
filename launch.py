"""Starts a game."""

import os
import shlex
import shutil
import subprocess
from pathlib import Path

import database


def uses_launcher(game):
    """Should a launcher, such as Steam or Heroic, start this game?"""
    # A program chosen by the user takes precedence.
    return bool(game["launch_command"]) and not game["custom_executable"]


def start_via_launcher(game):
    """Ask the launcher to start the game. Returns an error message or ""."""
    command = shlex.split(game["launch_command"])
    if shutil.which(command[0]) is None:
        return f"{command[0]} is not installed."
    subprocess.Popen(command)
    return ""


def pick_executable(game):
    """Return the program of the game, or "" if there is none."""
    # The choice of the user takes precedence over what the scanner found.
    for path in (game["custom_executable"], game["executable"]):
        if path and Path(path).exists():
            return path
    return ""


def start_program(game):
    """Start a game without a launcher. Returns an error message or ""."""
    program = pick_executable(game)
    if program == game["custom_executable"]:
        working_dir = str(Path(program).parent)
        arguments = []
    else:
        working_dir = game["working_dir"]
        # posix=False keeps the \ in Windows paths.
        parts = shlex.split(game["arguments"], posix=False)
        arguments = [part.strip('"') for part in parts]

    # Linux games can be started directly.
    if program.endswith(".sh"):
        subprocess.Popen(["bash", program] + arguments, cwd=working_dir)
        return ""

    # Windows games are started with umu, which uses Proton like Steam does.
    if shutil.which("umu-run") is None:
        return "Install umu-launcher first to play Windows games."

    # Every game gets its own prefix (Windows environment), so games cannot affect
    # each other.
    prefix = database.DATA_FOLDER / "prefixes" / str(game["id"])
    prefix.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env["WINEPREFIX"] = str(prefix)

    subprocess.Popen(["umu-run", program] + arguments, cwd=working_dir, env=env)
    return ""
