# Developing

Read this before setting up a checkout, running the app or tests, or when a build or test step fails.

## Setup

- Python 3.10 to 3.12, Poetry, and `just` (`winget install casey.just` on Windows).
- `just install` runs `poetry install --with dev`. It can take several minutes: give it a timeout of 15 minutes or more. Run project tools through Poetry (`poetry run ...`) or the `just` tasks, which already do.
- On Linux, PySide6 needs the Qt system libraries that the `lint-and-test-linux` job in `.github/workflows/ci.yml` installs with `apt-get`.

## Build and run

- `just compile` regenerates `metaeditor_safetensors/resources_rc.py` from `resources.qrc`. Run it after changing anything under `assets/` or `resources.qrc`; change those sources, never the generated file.
- `just run` compiles, then starts the app.

## Test and check

- `just test` runs the pytest suite with coverage. One module: `poetry run pytest tests/test_service_config.py -v`.
- On a machine without a display, set `QT_QPA_PLATFORM=offscreen`; CI on Linux also wraps the tests in `xvfb-run`.
- A new feature or bug fix comes with a test for it.
- `just presub` runs Ruff format, Ruff lint with fixes, mypy and the tests. Run it before committing; CI runs the same checks plus Bandit and pip-audit.
- After a change to behavior, start the app and exercise it: open a `.safetensors` file, view, edit and save its metadata, and reopen it to confirm the change persisted. Without a sample file, check that the window, menus and dialogs open and that a missing file is reported.
