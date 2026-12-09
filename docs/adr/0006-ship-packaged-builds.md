# 0006: Ship a packaged build for each OS on GitHub Releases

- Status: accepted
- Date: 2026-12-08
- Related briefs: PRD-METAEDITOR

## Context

To run the product today, a model creator clones the repository and installs Python 3.14, Poetry and `just`, which most model creators will not do. `run.bat` and `run.sh` expect a packaged venv that nothing builds, and nothing publishes a release. A trial on Windows froze the app with PyInstaller 6.22 on Python 3.14 and PySide6-Essentials 6.12.1. Untrimmed, it was 112.6 MB unpacked and 46.0 MB zipped. With unused Qt parts removed, it was 79.3 MB and 34.1 MB. Both builds started and applied a theme. The app imports only QtCore, QtGui, QtWidgets, QtSvg and QtSvgWidgets, and the tests add QtTest. The PySide6 package installs Essentials and Addons, and nothing here uses Addons. This record builds within ADR 0004, whose stack is unchanged.

## Options considered

1. **PyInstaller, one folder per OS**: the trial already works on 3.14. It builds in minutes, needs no C compiler, and its PySide6 hooks are mature. The build holds Python bytecode, which is easy to read but there is nothing secret to hide. Its bootloader is sometimes flagged by antivirus until a build is signed.
2. **Nuitka**: compiles Python to C. Startup may be faster and the build a little smaller. It needs a C compiler on every runner, builds take several times longer, and its Python 3.14 support is newer. It was not tried, so its size and its PySide6 handling are unmeasured.
3. **Run from source with a script** (what `run.bat` and `run.sh` assumed): no freezer at all. The model creator still has to install Python, or the archive ships a whole venv tied to one machine's paths.
4. **An installer per OS** (MSI, DMG, AppImage or Flatpak): more native to install and uninstall, but three more formats to maintain on top of a frozen app. It can come later on top of option 1.

## Decision

Option 1. Each OS gets a PyInstaller one-folder build, frozen from `main.py` with the spec committed in `packaging/`, which bundles `models.yaml` and `themes/` and trims Qt parts the app never uses: software OpenGL, Qt's network module with its plugins and its own OpenSSL, the generic input plugins, and Qt's translations. It also excludes the dev tools that pydantic would otherwise pull in. The dependency becomes `PySide6-Essentials`, the subset of the PySide6 binding that ADR 0004 names. A `v*` tag builds Windows (x64), macOS (Apple Silicon) and Linux (x64) archives in GitHub Actions, smoke-tests each, and attaches them to a draft GitHub release that the owner publishes. Builds ship unsigned: on 2026-12-08 the owner chose to stay unsigned for now rather than pay for code signing and notarization, which need a Windows certificate and an Apple Developer account.

## Consequences

A model creator downloads one archive, unpacks it and runs the product, with no Python, and `run.bat` and `run.sh` are retired. Unsigned, Windows SmartScreen and macOS Gatekeeper warn on first run, and the readme says how to get past each. The Linux build needs Qt's usual X11 or Wayland system libraries. Every pull request builds and smoke-tests all three, so a new import or data file that the freezer misses fails before merge. The smoke opens, edits and saves a model file and makes a thumbnail inside the packaged libraries. The size target is the trial's trimmed Windows build plus headroom: at most 85 MB unpacked and 40 MB zipped, counting a MB as a million bytes. Linux is larger, about 150 MB unpacked, because Qt there brings ICU and GTK with it. Intel Macs get no build until a runner for them is added. Revisit this when signing is decided, if antivirus flags builds, if the Windows build grows past the size target, or if model creators ask for installers.
