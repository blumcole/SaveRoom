#!/usr/bin/env bash
# Installs SaveRoom for the current user. No sudo needed.
# The app stays in this folder. Run this again after moving the folder.

set -e

cd "$(dirname "$(readlink -f "$0")")"
APP_DIR="$PWD"

if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
    echo "SaveRoom needs Python 3.10 or newer. Install python3 first."
    exit 1
fi

# A venv cannot be moved, so recreate it if it no longer works.
if ! .venv/bin/python -m pip --version >/dev/null 2>&1; then
    echo "Preparing Python..."
    if ! python3 -m venv --clear .venv; then
        echo "Could not create a Python environment."
        echo "On Debian and Ubuntu, run: sudo apt install python3-venv"
        exit 1
    fi
fi

echo "Installing the libraries SaveRoom needs..."
.venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt

# Add SaveRoom to the application menu.
MENU="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$MENU"
cat > "$MENU/saveroom.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=SaveRoom
Comment=All your games in one place
Exec="$APP_DIR/.venv/bin/python" "$APP_DIR/app.py"
Icon=$APP_DIR/packaging/saveroom.svg
Categories=Game;
EOF

echo "Done! You can now find SaveRoom in your application menu."
