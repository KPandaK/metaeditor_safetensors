---
id: FLOW-SAVE
type: flow
title: Save
status: ready
references: [PRD-METAEDITOR]
adrs: []
---

# Save

## Outcome

The model file on disk holds the metadata the model creator edited, every value a string, with its tensor data exactly as before (PRD-METAEDITOR-R03, R06, R12), and the product shows no unsaved changes.

## Trigger

A model file is open. The user chooses File > Save (Ctrl+S) or File > Save As (Ctrl+Shift+S), or chooses Save when the product asks about unsaved changes before opening another file or closing (PRD-METAEDITOR-R10).

## Steps

1. Whatever is typed in the custom fields list and not yet entered is entered first: a new field (FLOW-CUSTOM-FIELDS-R14) or a renamed key (FLOW-CUSTOM-FIELDS-R16). If a key is refused, nothing is saved (FLOW-CUSTOM-FIELDS-R15). **Save.** The product writes the metadata it holds to the open file. **Save As.** The user picks where to write; the dialog starts in the open file's folder, and `.safetensors` is added to a name that lacks it. Save As writes even with no unsaved changes, so it can make a copy.
2. While the write runs, the form cannot be edited, a progress bar shows how far it has got, and the status bar says where it is saving. A hash check still running stops; once the save ends, the product checks the open file again from the start, unless it is going on to open another file or close.
3. When the write succeeds, the status bar says where it saved, the window shows no unsaved changes, and every value the product holds is the string it wrote, so the notice about values that are not strings is gone. After Save As, the new file is the open file and joins the recent files; the file it was written from is unchanged.
4. If the save was chosen in the unsaved-changes prompt, the product then goes on to open the other file or close.

## Variations and errors

- **No file open.** The product says to open a file first.
- **No unsaved changes (Save).** After what is typed in the custom fields list is entered, there are none: the product says there are no changes to save and writes nothing.
- **Save As names a file that exists**, as typed or once `.safetensors` is added: typing `model` where `model.safetensors` exists names that model. The product asks before replacing it, once, and writes nothing if the user declines.
- **A save already running.** The product does not start another and says one is in progress.
- **The write fails or is interrupted.** The file on disk stays as it was (PRD-METAEDITOR-R04). The status bar says the save failed, the unsaved changes remain, and the form can be edited again. After a failed Save As the open file is still the one it was. If the save was chosen in the unsaved-changes prompt, the product neither opens the other file nor closes.

## Requirements

- **FLOW-SAVE-R01**: When the user saves with unsaved changes, the product shall write the metadata it holds to the open file and, once the write succeeds, show no unsaved changes.
- **FLOW-SAVE-R02**: When the user saves with no file open, the product shall say to open a file first.
- **FLOW-SAVE-R03**: When the user chooses Save with no unsaved changes, the product shall say there are no changes to save and write nothing.
- **FLOW-SAVE-R04**: While a save runs, the product shall not let the user edit the form.
- **FLOW-SAVE-R05**: When a save fails, the product shall keep the unsaved changes.
- **FLOW-SAVE-R06**: When a save succeeds, the product shall hold every value as the string it wrote and no longer show the notice about values that are not strings.
- **FLOW-SAVE-R07**: When the user saves as a new file, the product shall write the metadata it holds to the new file and leave the open file unchanged.
- **FLOW-SAVE-R08**: When the user saves as a name that does not end in `.safetensors`, the product shall add it.
- **FLOW-SAVE-R09**: When a save as fails, the product shall keep the file it was saving from as the open file.
- **FLOW-SAVE-R10**: When a save as succeeds, the product shall put the new file first in the recent files.
- **FLOW-SAVE-R11**: When the user chooses Save in the unsaved-changes prompt and the save succeeds, the product shall then open the other file or close.
- **FLOW-SAVE-R12**: When a save stops the hash check and the product stays on the same file, it shall check the hash again once the save ends.
- **FLOW-SAVE-R13**: While a save runs, the product shall not start another save and shall say one is in progress.
- **FLOW-SAVE-R14**: When a save as succeeds, the product shall make the new file the open file.
- **FLOW-SAVE-R15**: When the user chooses Save in the unsaved-changes prompt and the save fails, the product shall neither open the other file nor close.
- **FLOW-SAVE-R16**: When the user saves as a name that, with `.safetensors` added if it lacked it, names a file that exists, the product shall ask before replacing that file, and write nothing unless the user agrees.

## Out of scope

- Saving several files at once (PRD-METAEDITOR, Out of scope).
- Writing the ModelSpec version field unless the user sets it (PRD-METAEDITOR-R16).

## Open questions

None.

## Changes

- 2026-12-11: added R16 from implementation (PR #87). Save As asks before replacing a file the name names once `.safetensors` is added, since adding the suffix after the dialog's own question could replace a model without asking. This is the orchestrator's call: it serves the goal of never putting a model at risk.
- 2026-12-08: step 1 enters what is typed in the custom fields list before saving, to agree with FLOW-CUSTOM-FIELDS-R14 to R16.
- 2026-12-08: created from the app as built. Ready, not built: R02, R03, R04, R08, R10, R12, R13 and R15 have no test yet; R12's failed-save case is checked but not its successful one.
