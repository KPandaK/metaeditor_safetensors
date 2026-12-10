# Developing

Read this before setting up a checkout, running the app or tests, or when a build or test step fails.

## Setup

- Python 3.14, Poetry, and `just` (`winget install casey.just` on Windows).
- `just install` runs `poetry install --with dev`. It can take several minutes: give it a timeout of 15 minutes or more. Run project tools through Poetry (`poetry run ...`) or the `just` tasks, which already do.
- On Windows, PySide6's deepest files pass the 260-character path limit when the venv sits in Poetry's default cache under a long user folder. If `poetry install` fails with "No such file or directory" under `PySide6\qml`, set `POETRY_VIRTUALENVS_IN_PROJECT=true` and install again.
- On Linux, PySide6 needs the Qt system libraries that the `lint-and-test-linux` job in `.github/workflows/ci.yml` installs with `apt-get`.

## Build and run

- `just compile` regenerates `metaeditor_safetensors/resources_rc.py` from `resources.qrc`. Run it after changing anything under `assets/` or `resources.qrc`; change those sources, never the generated file.
- `just run` compiles, then starts the app.
- `just package` builds the packaged build for this OS with PyInstaller (ADR 0006): the spec, its data files and its trim list are in `packaging/`. It smoke-tests the build offscreen, writes the archive to `build/release/` and prints its size. Give it a timeout of 10 minutes. A module the app imports only indirectly, or a new data file, goes in `packaging/metaeditor.spec`. The `Packaged build` workflow runs the same script on Windows, macOS and Linux for every pull request, and on a `v*` tag it attaches the archives to a draft release.

## Background work

- Connect a worker's signals to slots of a `QObject` that lives on the UI thread, decorated with `@Slot`. A signal connected to a lambda or plain function runs it on the emitting thread, so the handler touches widgets off the UI thread, and a test that happens to pass hides it.

## Test and check

- `just test` runs the pytest suite with coverage. One module: `poetry run pytest tests/test_service_config.py -v`.
- Tests run on Qt's offscreen platform (`tests/conftest.py`), so no window opens on the owner's desktop. Run the app itself, or any script that builds a window, with `QT_QPA_PLATFORM=offscreen` too, unless the owner asks to watch it. CI on Linux also wraps the tests in `xvfb-run`.
- A new feature or bug fix comes with a test for it.
- `just presub` runs Ruff format, Ruff lint with fixes, mypy and the tests. Run it before committing; CI runs the same checks plus Bandit and pip-audit.
- After a change to behavior, check it in the window with a scenario in `tests/ui/`: it drives the real app offscreen through `tests/ui/driver.py` (fields, shortcuts, menus, prompt answers) and cites the requirements it verifies. A new prompt, field or action gets a driver method first. Run `just ui-check` and read the screenshots it saves to `.scratch/ui/` to see what the window shows. Use these instead of controlling the desktop (ADR 0005).

## Merge review

Docket, on the owner's machine, reviews each pull request into `dev` once its CI passes, with the reviewers `.claude/review.json` names and the `REVIEW.md` rubric, both read from `dev`. It posts the findings on the pull request and hands a clean one to auto-merge. Pull requests into `main` are releases and wait on the owner.

To see where a pull request stands, ask Docket instead of polling GitHub, with a Bash timeout of 10 minutes:

```bash
curl -sS --max-time 600 "http://127.0.0.1:4477/repos/KPandaK/metaeditor_safetensors/pulls/<n>?head=<sha>&wait=540"
```

The answer is the state as JSON; its states and what each asks of you are in Docket's README (Sessions), in `KPandaK/docket`. If curl cannot connect, Docket is not running: report that rather than guessing. A 400 means the URL is wrong: report it and stop.
