# 0003: Require Python 3.14

- Status: accepted
- Date: 2026-12-07

## Context

The project supported Python 3.10 to 3.12. The owner's Linux environment has Python 3.14 and their Windows machine has 3.13, so neither could install the project. Python 3.10 reached end of life in October 2026. The locked PySide6 (6.9.2) refuses Python 3.14; PySide6 6.10.1 and later accept it. The numpy 1.x test dependency has no wheels for 3.13 or later.

## Options considered

1. **3.14 only**: one interpreter to test on each OS, and the code may use 3.14 syntax. People running from source need 3.14.
2. **3.11 to 3.14**: drops end-of-life 3.10 and keeps older interpreters working. Four versions to test on each OS, and the code is held to 3.11 syntax.
3. **3.10 to 3.14**: the widest support, including a version that is already end of life.

## Decision

Option 1, the owner's call: require Python `>=3.14,<3.15`, with PySide6 6.12 or later and numpy 2 for the tests. The floor is the 3.14 line, not a patch release such as 3.14.4, because no dependency needs a particular patch.

## Consequences

CI tests 3.14 only, on Linux, macOS and Windows, and Ruff and mypy target 3.14, so the formatter writes 3.14-only syntax such as `except A, B:`. Every machine that runs the project, including the review interpreter `REVIEW.md` names, needs a 3.14 environment. Moving to 3.15 later is a new record that supersedes this one. Revisit if people running from source report being blocked by the floor.
