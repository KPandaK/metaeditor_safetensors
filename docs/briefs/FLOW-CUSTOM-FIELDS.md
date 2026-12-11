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
2. To add one, the user enters a key and a value, which may be empty. The product removes spaces from either end of the key, checks it, and adds the field.
3. To edit one, the user changes its value, its key, or both. A value may be any text, several lines or none. A changed key is checked as a new one is, and the value moves to it.
4. To remove one, the user removes it from the list. Its key is gone from the metadata the product holds.
5. The user saves (`FLOW-SAVE`), or carries on editing. Whatever is typed in the list and not yet entered is entered first, before the product saves, opens another file or closes: a new field is added as Add would, and a key typed into an existing field is entered as a rename. If a key entered this way is refused, the product shows why and does none of those, so nothing typed is lost. Opening the raw metadata view also enters what is typed first, but a refused key does not stop it opening (FLOW-RAW-METADATA-R18).

Every add, edit and remove changes the metadata the product holds at once, so the raw metadata view and the compliance status show it, and it counts toward unsaved changes. Changing a field back to what the file holds leaves no unsaved changes for it.

## Variations and errors

- **A key the product refuses.** A key that is empty after its spaces are removed, a key the metadata already holds under another field, a key that is a ModelSpec field, or a key that starts with `modelspec.`, a prefix that belongs to the ModelSpec, so a later version could give it a meaning. Keys are compared exactly, letter case included: `Modelspec.Title` is not the ModelSpec title, and renaming a field to its own key is no change. The product says which of these it is and, for a ModelSpec field, where to edit that field instead. Nothing changes, and what the user typed stays so they can correct it.
- **A value whose line breaks take other forms**, such as carriage return and line feed, as files from some tools hold them. The characters the user did not touch keep their form, and each break the user sees stays one break: a typed break is a line feed, or a carriage return where a line feed would merge with a kept carriage return before it.
- **A block the user moves**, by dragging it or by undoing or redoing a move. Moving changes where the block sits, not its characters, so a block moved unchanged keeps its own characters' form, line breaks included, and undoing the move gives back the value exactly as it was. A character the text box cannot hold as it is, such as a no-break space, takes the typed form when it moves, like newly typed text.
- **A value that is not a string.** It shows as its JSON text, with the notice PRD-METAEDITOR-R13 requires. Left alone, saving stores it as PRD-METAEDITOR-R12 says; once the user edits it, it holds the text they typed.
- **An empty value.** A field may be added with an empty value or have its value cleared; it stays, with an empty value, until the user removes it.
- **A key with spaces at either end, or a `modelspec.` key the ModelSpec does not define,** written by another tool, is listed as it is and its value can be edited. Renaming it checks the new key like any other.
- **No file open, or a save running.** The list is part of the form, which cannot be edited then (`FLOW-OPEN-FILE`, `FLOW-SAVE`).

## Requirements

- **FLOW-CUSTOM-FIELDS-R01**: The product shall list every key of the open file's metadata that ModelSpec 1.0.1 does not define, with its value, and shall list no ModelSpec field.
- **FLOW-CUSTOM-FIELDS-R02**: When the user adds a custom field with an accepted key, the product shall add that key with the value typed to the metadata it holds.
- **FLOW-CUSTOM-FIELDS-R03**: When the user changes a custom field's value, the product shall hold exactly the text typed, line breaks included.
- **FLOW-CUSTOM-FIELDS-R04**: When the user changes a custom field's key to an accepted key, the product shall hold the field's value under the new key and no longer hold the old key.
- **FLOW-CUSTOM-FIELDS-R05**: When the user removes a custom field, the product shall no longer hold its key.
- **FLOW-CUSTOM-FIELDS-R06**: When the user enters a key for a new or renamed custom field, the product shall remove spaces from both ends of it before checking it.
- **FLOW-CUSTOM-FIELDS-R07**: When the user enters a key that is empty once its spaces are removed, the product shall refuse it, say that a key is needed, and leave the metadata unchanged.
- **FLOW-CUSTOM-FIELDS-R08**: When the user enters a key the metadata already holds under another field, compared exactly, the product shall refuse it, say that the key exists, and leave the metadata unchanged.
- **FLOW-CUSTOM-FIELDS-R09**: When the user enters a key that is exactly a ModelSpec field's key, the product shall refuse it, name the field, say where to edit it, and leave the metadata unchanged.
- **FLOW-CUSTOM-FIELDS-R10**: When the user adds a custom field with an empty value or clears a custom field's value, the product shall keep the key with an empty value.
- **FLOW-CUSTOM-FIELDS-R11**: When a custom-field edit makes the metadata differ from the file as last opened or saved, the product shall show unsaved changes, and when an edit makes them match again, it shall show none.
- **FLOW-CUSTOM-FIELDS-R13**: When the user enters a key that starts with `modelspec.` and is not a ModelSpec field's key, the product shall refuse it, say the prefix belongs to the ModelSpec, and leave the metadata unchanged.
- **FLOW-CUSTOM-FIELDS-R14**: When the user saves, saves as, opens another file or closes the product while a key or value is typed for a new custom field and not yet added, the product shall first add that field as Add would.
- **FLOW-CUSTOM-FIELDS-R15**: When a key entered as FLOW-CUSTOM-FIELDS-R14 or FLOW-CUSTOM-FIELDS-R16 says is refused, the product shall show why and shall neither save, open the other file nor close.
- **FLOW-CUSTOM-FIELDS-R16**: When the user saves, saves as, opens another file or closes the product while a key typed into an existing custom field is not yet entered, the product shall first enter it as a rename.
- **FLOW-CUSTOM-FIELDS-R17**: When the user edits a custom field's value, the product shall keep every character the user did not change exactly as it was, line-break characters included.
- **FLOW-CUSTOM-FIELDS-R18**: When the user edits a custom field's value, the product shall hold each line break the user sees as exactly one line break.
- **FLOW-CUSTOM-FIELDS-R19**: When the user types a line break in a custom field's value, the product shall hold it as a line feed, or as a carriage return where a line feed would join a kept carriage return before it into one break.

## Out of scope

- Where the list sits in the form and the order it shows fields in: a layout concern.
- Editing custom fields across several files (PRD-METAEDITOR, Out of scope).
- Typed values: every value is a string (PRD-METAEDITOR-R06).

## Open questions

None.

## Changes

- 2026-12-11: a Variation for a moved block (PR #84). A block moved unchanged keeps its own characters' form, so undoing a move restores the value exactly. This applies R17 and changes no requirement. It is the orchestrator's call, taken from the implementing session's.
- 2026-12-10: added R17 to R19 from implementation (custom fields, PR #71), settling the form of line breaks that R03 left open. Untouched characters keep their form, each visible break is one break, and a typed break is a line feed unless it would merge with a kept carriage return. R03 is unchanged. These are the orchestrator's calls.
- 2026-12-08: step 5 notes that opening the raw metadata view enters typed fields too, and is the exception to R15 (FLOW-RAW-METADATA-R17, FLOW-RAW-METADATA-R18).
- 2026-12-08: added R14, R15 and R16 from implementation (custom fields, PR #71): a new field typed but not added (R14), or a key typed into an existing field but not entered (R16), is entered before a save, an open or a close, and a refused key stops that action (R15) so nothing typed is lost. Covering renames is the orchestrator's judgment.
- 2026-12-08: created, ready. Custom fields are the keys ModelSpec 1.0.1 does not define. A new key is trimmed, then refused when empty, already held by another field, a ModelSpec field, or under the `modelspec.` prefix; the prefix refusal is the owner's decision (2026-12-08), so the product never writes a key into the ModelSpec's namespace that the ModelSpec does not define. An empty value keeps its key. Whether the list can be changed with no file open or during a save is left to the form's rules (FLOW-OPEN-FILE-R01, FLOW-SAVE-R04).
