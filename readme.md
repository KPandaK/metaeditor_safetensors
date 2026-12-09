<div align="left">

[![Poetry](https://img.shields.io/endpoint?url=https://python-poetry.org/badge/v0.json)](https://python-poetry.org/)
[![CI](https://github.com/KPandaK/metaeditor_safetensors/actions/workflows/ci.yml/badge.svg)](https://github.com/KPandaK/metaeditor_safetensors/actions/workflows/ci.yml)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/KPandaK/metaeditor_safetensors/python-coverage-comment-action-data/endpoint.json)](https://github.com/KPandaK/metaeditor_safetensors/tree/python-coverage-comment-action-data)
[![Python 3.14](https://img.shields.io/badge/python-3.14-blue.svg)](https://github.com/KPandaK/metaeditor_safetensors)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
</div>

# MetaEditor Safetensors

A lightweight Python tool and GUI for inspecting and editing `.safetensors` files, commonly used in AI and ML model storage.

## Features
- View and edit metadata in safetensors files
- Implements the [Stability AI ModelSpec](https://github.com/Stability-AI/ModelSpec) version 1.0.1 for standardized metadata.

## Download

Download the archive for your system from the [latest release](https://github.com/KPandaK/metaeditor_safetensors/releases/latest), unpack it, and run the app inside. Nothing else needs installing.

| System | Archive | Run |
|---|---|---|
| Windows 10 or 11 (x64) | `MetaEditorSafetensors-<version>-windows-x64.zip` | `MetaEditorSafetensors\MetaEditorSafetensors.exe` |
| macOS on Apple Silicon | `MetaEditorSafetensors-<version>-macos-arm64.zip` | `MetaEditorSafetensors.app` |
| Linux (x64) | `MetaEditorSafetensors-<version>-linux-x64.tar.gz` | `MetaEditorSafetensors/MetaEditorSafetensors` |

The builds are not yet signed, so your system warns the first time you run one:

- **Windows**: SmartScreen says "Windows protected your PC". Choose **More info**, then **Run anyway**.
- **macOS**: macOS says it cannot check the app for malicious software. Open **System Settings > Privacy & Security**, and choose **Open Anyway** next to the message about MetaEditorSafetensors.
- **Linux**: the app needs Qt's usual desktop libraries. Most desktops have them; on Debian or Ubuntu, if the app does not start, install `libxcb-cursor0`, `libxkbcommon-x11-0` and `libegl1`.

Intel Macs have no build yet; run from source instead (see Development).

## Development

Run from source to work on MetaEditor Safetensors, or on a system without a build.

1. **Install Python 3.14** from [python.org](https://www.python.org/downloads/) and add it to your PATH.
2. **Install Poetry**:
   - **Windows:**
     ```powershell
     (Invoke-WebRequest -Uri https://install.python-poetry.org -UseBasicParsing).Content | py -
     ```
   - **macOS/Linux:**
     ```sh
     curl -sSL https://install.python-poetry.org | python3 -
     ```
3. **Install the just task runner**: `winget install casey.just` on Windows; see [its installation instructions](https://github.com/casey/just#installation) elsewhere.
4. **Clone the repository and install the dependencies:**
   ```sh
   git clone https://github.com/KPandaK/metaeditor_safetensors.git
   cd metaeditor_safetensors
   just install
   ```
5. **Run the app** with `just run`. `just presub` runs the checks, and `just package` builds the packaged build for your system into `build/release/`.

## How this repository is built

MetaEditor Safetensors is built with coding agents. `CLAUDE.md` says how they work here. The short version:

- `docs/briefs/` says what the product does. Code and tests follow it.
- `docs/adr/` says why it is built the way it is.
- `docs/GLOSSARY.md` holds the vocabulary.
- `scripts/manifest.mjs --check` and the hooks in `scripts/hooks/` enforce the rules. They need Node 22 or later and nothing else.

## License
MIT License