#!/usr/bin/env bash
# Builds the SaveRoom AppImage: one file that contains the app, Python and Qt.
# Usage: packaging/build-appimage.sh VERSION
# The result is placed in the dist folder.

set -euo pipefail

VERSION="${1:?Usage: packaging/build-appimage.sh VERSION}"
PROJECT="$(dirname "$(dirname "$(readlink -f "$0")")")"
BUILD="$PROJECT/build"
APPDIR="$BUILD/SaveRoom.AppDir"
DOWNLOADS="$BUILD/downloads"

# Fixed versions with checksums, so every build uses exactly the same files.
# This Python also works on distributions that are older than the build computer.
PYTHON_URL="https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.13.18%2B20261215-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz"
PYTHON_SHA="ff74eb4cbfedf13968cb04545b4626bbcd1c05bf976f7dbaa625cb5143ef44b7"
TOOL_URL="https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage"
TOOL_SHA="ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0"
RUNTIME_URL="https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-x86_64"
RUNTIME_SHA="2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d"
LIBRARIES=("PySide6-Essentials==6.12.1" "requests==2.34.2")

# download URL CHECKSUM FILE
download() {
    if ! echo "$2  $3" | sha256sum --check --status 2>/dev/null; then
        curl --fail --location --silent --show-error --output "$3" "$1"
        echo "$2  $3" | sha256sum --check --quiet
    fi
}

echo "Downloading build tools..."
mkdir -p "$DOWNLOADS" "$PROJECT/dist"
download "$PYTHON_URL" "$PYTHON_SHA" "$DOWNLOADS/python.tar.gz"
download "$TOOL_URL" "$TOOL_SHA" "$DOWNLOADS/appimagetool"
download "$RUNTIME_URL" "$RUNTIME_SHA" "$DOWNLOADS/runtime"
chmod +x "$DOWNLOADS/appimagetool"

echo "Installing Python and the libraries..."
rm -rf "$APPDIR"
mkdir -p "$APPDIR/app"
tar -xzf "$DOWNLOADS/python.tar.gz" -C "$APPDIR"
"$APPDIR/python/bin/python3" -m pip install --quiet --disable-pip-version-check \
    --no-warn-script-location --only-binary=:all: "${LIBRARIES[@]}"

# Leave out what the app does not use.
PACKAGES="$(echo "$APPDIR"/python/lib/python3.*/site-packages)"
rm -rf "$PACKAGES"/PySide6/Qt/{qml,metatypes,translations} \
    "$PACKAGES"/PySide6/{assistant,designer,linguist,qmlls,qmlformat,qmllint} \
    "$APPDIR"/python/{include,share} \
    "$APPDIR"/python/lib/python3.*/{test,idlelib,ensurepip} \
    "$APPDIR"/python/lib/{tcl,tk,itcl,thread}*
find "$PACKAGES" -name '*.pyi' -delete
# Only Python itself is needed. The other programs contain paths of the build computer.
find "$APPDIR/python/bin" -mindepth 1 ! -name 'python3*' -delete
rm -f "$APPDIR"/python/bin/*-config

echo "Adding SaveRoom..."
cp "$PROJECT"/*.py "$PROJECT/LICENSE" "$APPDIR/app/"
mkdir "$APPDIR/app/packaging"
cp "$PROJECT/packaging/saveroom.svg" "$APPDIR/app/packaging/"
cp "$PROJECT/packaging/saveroom.svg" "$PROJECT/packaging/saveroom.desktop" "$APPDIR/"
ln -s saveroom.svg "$APPDIR/.DirIcon"
cp -r "$PROJECT/packaging/licenses" "$APPDIR/licenses"

# An AppImage is read-only, so compile everything now to start faster.
# -s removes the folder of the build computer from the compiled files.
"$APPDIR/python/bin/python3" -m compileall -q -f -s "$APPDIR" "$APPDIR/app" "$PACKAGES" || true

# -E and -s: ignore Python settings and libraries of the user's own system.
cat > "$APPDIR/AppRun" <<'EOF'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
unset ARGV0
exec "$HERE/python/bin/python3" -E -s "$HERE/app/app.py" "$@"
EOF
chmod +x "$APPDIR/AppRun"

echo "Creating the AppImage..."
OUTPUT="$PROJECT/dist/SaveRoom-$VERSION-x86_64.AppImage"
ARCH=x86_64 VERSION="$VERSION" APPIMAGE_EXTRACT_AND_RUN=1 "$DOWNLOADS/appimagetool" \
    --no-appstream --runtime-file "$DOWNLOADS/runtime" "$APPDIR" "$OUTPUT"
echo "Done: $OUTPUT"
