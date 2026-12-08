---
id: FLOW-EDIT-FORM
type: flow
title: Edit metadata in the form
status: ready
references: [PRD-METAEDITOR]
adrs: []
---

# Edit metadata in the form

## Outcome

The metadata the product holds has the ModelSpec field values the model creator typed, the compliance status says how far it meets the ModelSpec, and the changes are ready to save.

## Trigger

A model file is open (`FLOW-OPEN-FILE`) and no save is running. The user goes to a field in the form.

## Steps

1. The form shows the ModelSpec fields a creator most often sets: title, description, tags, author, date, merged from, usage hint and license, with the detected model type shown beside them but not editable (PRD-METAEDITOR-R14). The thumbnail has its own flow (`FLOW-SET-THUMBNAIL`) and custom fields theirs (`FLOW-CUSTOM-FIELDS`).
2. The user types in a field. The product holds the new value at once: the window title shows unsaved changes, and the compliance status updates.
3. The user clears a field. The product no longer holds that key, as if the file never had it.
4. The user sets tags as a comma-separated list. The product holds them as one string, each tag trimmed and empty items dropped.
5. The user sets or clears the date. A date is held as ISO 8601 text; with no date set, the product holds no date key.
6. The user saves (`FLOW-SAVE`), or carries on editing.

## Variations and errors

- **A value that is not a string** shows as its JSON text (PRD-METAEDITOR-R13). Left alone, it is saved as PRD-METAEDITOR-R12 says; once edited, it holds the text typed.
- **A date the product cannot read**, or none, shows as no date set, and the stored value stays as it was until the user sets a date.
- **Typing a field back to what the file holds** leaves no unsaved changes for it.
- **A value the ModelSpec would reject** is held as typed; the compliance status names the field (PRD-METAEDITOR-R08).
- **A save is running.** The form cannot be edited until it ends.
- **ModelSpec fields the form does not show**, such as the architecture, are edited in the raw metadata view (`FLOW-RAW-METADATA`).

## Requirements

- **FLOW-EDIT-FORM-R01**: When the user changes a form field, the product shall hold the new value at once and show unsaved changes.
- **FLOW-EDIT-FORM-R02**: When the user clears a form field, the product shall no longer hold that field's key.
- **FLOW-EDIT-FORM-R03**: When the user sets tags, the product shall hold them as one comma-separated string, each tag trimmed and empty items dropped.
- **FLOW-EDIT-FORM-R04**: When the user sets a date, the product shall hold it as ISO 8601 text, and with no date set it shall hold no date key.
- **FLOW-EDIT-FORM-R05**: When the file's date is missing or not one the product can read, the date field shall show that no date is set.
- **FLOW-EDIT-FORM-R06**: When the user changes a form field, the product shall update the compliance status to match.
- **FLOW-EDIT-FORM-R07**: When the user's form edits leave the metadata as the file was last opened or saved, the product shall show no unsaved changes.
- **FLOW-EDIT-FORM-R08**: While a save runs, the product shall not let the user edit the form.

## Out of scope

- How the form is laid out and grouped: a layout concern.
- Editing several files at once (PRD-METAEDITOR, Out of scope).

## Open questions

None.

## Changes

- 2026-12-08: created from the app as built. Ready, not built: R02, R06, R07 and R08 have no test yet.
