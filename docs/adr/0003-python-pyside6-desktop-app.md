# 0003: Build a Python desktop app with PySide6, managed with Poetry

- Status: superseded by 0004
- Date: 2026-12-07
- Related briefs: PRD-METAEDITOR

## Context

MetaEditor Safetensors edits the metadata of model files that are often several gigabytes, on the creator's own machine, on Windows, macOS and Linux. The people it serves already work in the Python model ecosystem, where the safetensors reference library lives. The app was built this way before the harness was adopted; this record states the choice so it is not reopened by accident.

## Options considered

1. **Python with PySide6 (Qt for Python)**: native desktop widgets on all three platforms, LGPL licence, same language as the model tooling. A sizable runtime to package.
2. **Python with PyQt6**: the same Qt, but GPL or a commercial licence.
3. **Python with Tkinter**: in the standard library. Dated widgets, weak image handling and theming.
4. **A web stack in a desktop shell (Electron or Tauri)**: rich interface. A second language and runtime beside Python, and far heavier than a metadata editor needs.

## Decision

Option 1: Python 3.10 to 3.12 with PySide6. Poetry manages dependencies with a committed lock file, and `just` holds the developer tasks.

## Consequences

The app runs where the creator's models already are, and the interface is native on each platform. We maintain packaging of a Qt runtime, Qt system libraries on Linux CI, and the generated resource file. Long work has to move off the interface thread explicitly. Revisit this if the app needs to run in a browser or if packaging the Qt runtime becomes the main cost of a release.
