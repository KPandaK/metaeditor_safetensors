# 0004: Build a Python 3.14 desktop app with PySide6, managed with Poetry

- Status: accepted
- Date: 2026-12-07
- Related briefs: PRD-METAEDITOR

## Context

ADR 0003 chose Python with PySide6, Poetry and `just` for the reasons it gives, and fixed the interpreter at Python 3.10 to 3.12. That range kept out the owner's machines, which run Python 3.14 (Linux) and 3.13 (Windows). Python 3.10 reached end of life in October 2026. PySide6 6.9 refuses Python 3.14, while 6.10.1 and later accept it. numpy 1.x, which the tests use, has no wheels for 3.13 or later. Everything else in 0003 still holds and is restated here, so this one record describes the stack.

## Options considered

1. **3.14 only**: one interpreter to test on each OS, and the code may use 3.14 syntax. People running from source need 3.14.
2. **3.11 to 3.14**: drops end-of-life 3.10 and keeps older interpreters working. Four versions to test on each OS, and the code is held to 3.11 syntax.
3. **3.10 to 3.14**: the widest support, including a version already at end of life.

For the framework itself, ADR 0003 weighs PySide6 against PyQt6, Tkinter and Electron or Tauri; that weighing is unchanged.

## Decision

Option 1, the owner's call: Python 3.14 (`>=3.14,<3.15`) with PySide6 6.12 or later. Poetry manages dependencies with a committed lock file, and `just` holds the developer tasks. The floor is the 3.14 line, not a patch release such as 3.14.4, because no dependency needs a particular patch.

## Consequences

The consequences of ADR 0003 carry over: a native interface on each platform, and the upkeep of a packaged Qt runtime, Qt system libraries on Linux CI and the generated resource file. In addition, CI tests 3.14 only, on Linux, macOS and Windows; Ruff and mypy target 3.14, so the formatter writes 3.14-only syntax such as `except A, B:`. Every machine that runs the project, the review interpreter `REVIEW.md` names included, needs a 3.14 environment. Moving to 3.15 is a new record that supersedes this one. Revisit the floor if people running from source report being blocked by it.
