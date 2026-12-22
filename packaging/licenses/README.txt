SaveRoom itself uses the MIT license, see app/LICENSE.

The AppImage also contains these libraries:

- Qt, PySide6 and Shiboken 6.12.1, used under the LGPL-3.0. The license texts are
  in this folder. Source code: https://download.qt.io/official_releases/
- Python and several smaller libraries. Their licenses are in the python folder.

To replace a library with your own version, unpack the AppImage with
--appimage-extract, replace the files and start AppRun in the unpacked folder.
