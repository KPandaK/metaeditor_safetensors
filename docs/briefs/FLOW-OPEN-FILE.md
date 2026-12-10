---
id: FLOW-OPEN-FILE
type: flow
title: Open a model file
status: ready
references: [PRD-METAEDITOR]
adrs: []
---

# Open a model file

## Outcome

The model creator sees one model file's metadata in the form, with its compliance status and a checked hash, and nothing in the file has changed (PRD-METAEDITOR-R01).

## Trigger

The main window is showing, with or without a file open. When the product starts, no file is open, the form cannot be edited, and the status bar asks the user to open a file. The user opens a file in one of three ways:

- File > Open (Ctrl+O), then picks a file; the dialog offers model files first.
- Drops a model file onto the window. A dropped file whose name does not end in `.safetensors` is not accepted.
- File > Open Recent, then picks one of the ten files opened most recently, newest first. Clear List empties the list.

## Steps

1. Whatever is typed in the custom fields list and not yet entered is entered first: a new field (FLOW-CUSTOM-FIELDS-R14) or a renamed key (FLOW-CUSTOM-FIELDS-R16). If a key is refused, the other file is not opened (FLOW-CUSTOM-FIELDS-R15). If the metadata then has unsaved changes, the product asks first (PRD-METAEDITOR-R10): save, discard or cancel. Cancel keeps the open file and its edits. Save opens the other file only once the save succeeds (`FLOW-SAVE`).
2. The product reads the metadata and shows it: the form holds its ModelSpec fields, the custom fields list its custom fields, the window title its file name, the form its detected model type (PRD-METAEDITOR-R14), and the status bar its compliance status (PRD-METAEDITOR-R08). Values that are not strings are named by the notice PRD-METAEDITOR-R13 requires. The form can now be edited, and the file moves to the top of the recent files.
3. The product checks the hash in the background, with a progress bar, while the user can already edit (PRD-METAEDITOR-R11).
4. When the hash check ends, either the status bar says the file is loaded, or, when the stored hash is missing or wrong, it says so and offers Set Hash (PRD-METAEDITOR-R02). Set Hash holds the correct hash as an unsaved change; nothing is written until the user saves.

## Variations and errors

- **The file cannot be read as a model file** (too short, a header that is cut off or not JSON). The status bar says the file could not be loaded, and no file is open: the form is empty and cannot be edited.
- **A recent file that no longer exists.** The status bar says so, the file is removed from the list, and the open file stays as it was.
- **A save is running.** The product does not open the other file and says to wait for the save to finish.
- **The hash check fails.** The status bar says the hash could not be checked; the file stays open and editable.
- **Another file is opened while the hash check runs.** The old check stops; only the new file's check reports.

## Requirements

- **FLOW-OPEN-FILE-R01**: While no file is open, the product shall not let the user edit the form.
- **FLOW-OPEN-FILE-R02**: When a file opens, the product shall show its ModelSpec fields in the form.
- **FLOW-OPEN-FILE-R03**: When the user drops a file whose name ends in `.safetensors` onto the window, the product shall open it.
- **FLOW-OPEN-FILE-R04**: When a file opens, the product shall put it first in the recent files.
- **FLOW-OPEN-FILE-R05**: When the user picks a recent file that no longer exists, the product shall say so, remove it from the recent files, and keep the open file as it was.
- **FLOW-OPEN-FILE-R06**: When the user opens a file the product cannot read as a model file, the product shall say it could not be loaded and show no file open.
- **FLOW-OPEN-FILE-R07**: While a save runs, the product shall not open another file and shall say to wait for the save to finish.
- **FLOW-OPEN-FILE-R08**: When the hash check fails, the product shall say the hash could not be checked and keep the file open.
- **FLOW-OPEN-FILE-R09**: When a file opens, the product shall show its file name in the window title.
- **FLOW-OPEN-FILE-R10**: The product shall keep the ten most recent files in the recent files, newest first, each once.
- **FLOW-OPEN-FILE-R11**: When the user drops a file whose name does not end in `.safetensors` onto the window, the product shall not accept it.

## Out of scope

- Opening several files at once (PRD-METAEDITOR, Out of scope).
- Opening files that are not model files.

## Open questions

None.

## Changes

- 2026-12-08: step 1 enters what is typed in the custom fields list before opening, to agree with FLOW-CUSTOM-FIELDS-R14 to R16.
- 2026-12-08: created from the app as built. Ready, not built: R01, R03, R04, R05, R06, R07, R08, R09 and R11 have no test yet.
