---
id: FLOW-CUSTOM-FIELDS
type: flow
title: Manage custom fields
status: ready
references: [PRD-METAEDITOR]
adrs: []
---

# Manage custom fields

## Outcome

The metadata the product holds carries exactly the custom fields the model creator wants, with the keys and values they typed, ready to save. This flow builds PRD-METAEDITOR-R07.

## Trigger

A model file is open and no save is running. The user looks at the custom fields list in the form.

## Steps

1. In the custom fields list, the user sees every custom field the file holds, each with its key and value. A custom field is any key ModelSpec 1.0.1 does not define (PRD-METAEDITOR-R15), whoever wrote it: keys added by training tools are custom fields too. ModelSpec fields never appear in the list; the user edits them in the form or, for those the form does not show, in the raw metadata view (`FLOW-RAW-METADATA`).
2. To add one, the user enters a key and a value. The product removes spaces from either end of the key, checks it, and adds the field. The window shows unsaved changes.
3. To edit one, the user changes its value, its key, or both. A value may be any text, several lines or none. A changed key is checked as a new one is, and the value moves to it.
4. To remove one, the user removes it from the list. Its key is gone from the metadata the product holds.
5. The user saves (`FLOW-SAVE`), or carries on editing.

Every add, edit and remove changes the metadata the product holds at once, so the raw metadata view and the compliance status show it, and it counts toward unsaved changes. Changing a field back to what the file holds leaves no unsaved changes for it.

## Variations and errors

- **A key the product refuses.** A key that is empty after its spaces are removed, a key the metadata already holds (custom field or ModelSpec field, compared exactly, letter case included), or a key that is a ModelSpec field. The product says which of these it is and, for a ModelSpec field, where to edit that field instead. Nothing changes, and what the user typed stays so they can correct it.
- **A value that is not a string.** It shows as its JSON text, with the notice PRD-METAEDITOR-R13 requires. Left alone, saving stores it as PRD-METAEDITOR-R12 says; once the user edits it, it holds the text they typed.
- **An empty value.** The field stays, with an empty value, until the user removes it. Clearing a value is not removing the field.
- **No file open, or a save running.** The list cannot be changed.

## Requirements

- **FLOW-CUSTOM-FIELDS-R01**: The product shall list every key of the open file's metadata that ModelSpec 1.0.1 does not define, with its value, and shall list no ModelSpec field.
- **FLOW-CUSTOM-FIELDS-R02**: When the user adds a custom field with an accepted key, the product shall add that key with the value typed to the metadata it holds and show unsaved changes.
- **FLOW-CUSTOM-FIELDS-R03**: When the user changes a custom field's value, the product shall hold exactly the text typed, line breaks included.
- **FLOW-CUSTOM-FIELDS-R04**: When the user changes a custom field's key to an accepted key, the product shall hold the field's value under the new key and no longer hold the old key.
- **FLOW-CUSTOM-FIELDS-R05**: When the user removes a custom field, the product shall no longer hold its key and shall show unsaved changes.
- **FLOW-CUSTOM-FIELDS-R06**: When the user enters a key for a new or renamed custom field, the product shall remove spaces from both ends of it before checking it.
- **FLOW-CUSTOM-FIELDS-R07**: When the user enters a key that is empty once its spaces are removed, the product shall refuse it, say that a key is needed, and leave the metadata unchanged.
- **FLOW-CUSTOM-FIELDS-R08**: When the user enters a key the metadata already holds, the product shall refuse it, say that the key exists, and leave the metadata unchanged.
- **FLOW-CUSTOM-FIELDS-R09**: When the user enters a key that is a ModelSpec field, the product shall refuse it, name the field, say where to edit it, and leave the metadata unchanged.
- **FLOW-CUSTOM-FIELDS-R10**: When the user clears a custom field's value, the product shall keep the key with an empty value.
- **FLOW-CUSTOM-FIELDS-R11**: When the user's custom-field edits leave the metadata as the file was last opened or saved, the product shall show no unsaved changes.
- **FLOW-CUSTOM-FIELDS-R12**: While no file is open or a save runs, the product shall not let the user add, edit or remove custom fields.

## Out of scope

- Where the list sits in the form and the order it shows fields in: a layout concern.
- Editing custom fields across several files (PRD-METAEDITOR, Out of scope).
- Typed values: every value is a string (PRD-METAEDITOR-R06).

## Open questions

None.

## Changes

- 2026-12-08: created, ready. Custom fields are the keys ModelSpec 1.0.1 does not define. A key is trimmed, then refused when empty, already held, or a ModelSpec field; keys starting `modelspec.` that the spec does not define are allowed, since ModelSpec leaves other keys to the user. An empty value keeps its key.
