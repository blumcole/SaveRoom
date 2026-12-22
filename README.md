# SaveRoom

All the games installed on your Linux computer, together in one place. No account needed.

- Finds your games automatically and starts them for you
- Cover view, list view and a page per game with descriptions and screenshots
- Statuses, star ratings, games beaten per year and statistics
- Picks a random game when you can't decide

> **Made with AI:** SaveRoom is vibe coded. The code and documentation were written by AI (Claude), based on the ideas, choices and testing of a human.

## Supported sources

| Source | What it finds | Also as Flatpak |
|---|---|---|
| Steam | Installed Steam games | Yes, and Snap |
| Heroic | GOG, Epic Games, Amazon Games and games you added yourself | Yes |
| Lutris | Everything installed through Lutris, except Steam games | Yes |
| Bottles | Programs you added to your Bottles library | Yes |
| Your own folders | GOG games and other games with an `.exe` or `start.sh` | - |

SaveRoom only reads the files of your launchers. It never changes them.

## Install

### AppImage

The AppImage is one file that already contains Python and all libraries. It is made for 64-bit Linux distributions from 2022 or newer. Make it executable and start it:

```bash
chmod +x SaveRoom-*-x86_64.AppImage
```

```bash
./SaveRoom-*-x86_64.AppImage
```

If the window does not open on Debian or Ubuntu, install `libxcb-cursor0`.

### From the source code

You need a 64-bit Linux desktop with Python 3.10 or newer. Open a terminal in this folder and run:

```bash
./install.sh
```

SaveRoom then appears in your application menu. The first time, it opens a welcome page where you can link launchers and add folders.

**Debian and Ubuntu:** if the installation or the window does not work, install these first:

```bash
sudo apt install python3-venv libxcb-cursor0
```

**Windows games from your own folders** need [umu-launcher](https://github.com/Open-Wine-Components/umu-launcher). Games from a launcher work without it.

## Your data

| What | Where |
|---|---|
| Your library, ratings and statuses | `~/.local/share/saveroom` |
| Downloaded covers and texts | `~/.cache/saveroom` |
| Preferences | `~/.config/saveroom` |

To look up details, SaveRoom sends the store numbers or titles of your games to Steam, GOG, Wikidata and [GameDB](https://app.lizardbyte.dev/GameDB/). Nothing else leaves your computer.

## Code

Python with [PySide6](https://doc.qt.io/qtforpython-6/) for the window and SQLite for the library.

| Files | Task |
|---|---|
| `app.py` | The main window |
| `welcome.py`, `overview.py`, `beaten.py`, `stats.py` | The pages |
| `random_game.py`, `screenshots.py`, `stars.py`, `charts.py` | Parts of the window |
| `theme.py` | The colors |
| `steam.py`, `heroic.py`, `lutris.py`, `bottles.py`, `folders.py` | Finding games |
| `importer.py`, `covers.py`, `database.py` | Saving games and covers |
| `details.py`, `gamedb.py`, `background.py` | Information from the internet |
| `launch.py` | Starting games |

To add a launcher, create a module with `is_available()` and `read_games()`, and add it to `LAUNCHERS` in `importer.py`.

### Build the AppImage

This downloads about 135 MB and places the result in the `dist` folder:

```bash
packaging/build-appimage.sh 0.1.0
```

## Remove

Delete the AppImage, or this folder and `~/.local/share/applications/saveroom.desktop`. Delete the folders above too if you no longer need your data.

## License

[MIT](LICENSE). The AppImage also contains Qt and PySide6, which use the [LGPL-3.0](packaging/licenses/README.txt).
