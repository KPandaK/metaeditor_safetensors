---
id: FLOW-RAW-METADATA
type: flow
title: View and edit the raw metadata
status: ready
references: [PRD-METAEDITOR]
adrs: []
---

# View and edit the raw metadata

## Outcome

The model creator has read every key and value of the metadata and, if they chose, changed any of them as text, with the result held ready to save. This flow builds PRD-METAEDITOR-R09.

## Trigger

A model file is open and no save is running. The user chooses View Raw Metadata from the View menu or presses Ctrl+Shift+R.

## Steps

1. The raw metadata view opens over the main window and shows the metadata the product holds now, unsaved edits included, as one JSON object. Every value is shown in full, the thumbnail too, as the string saving will write: a value that is not a string appears as its JSON text, in quotes, and the notice PRD-METAEDITOR-R13 requires still names it.
2. While the view is open, the form and the rest of the main window wait: only the raw metadata view can be edited, so the two never hold different edits.
3. The user reads, and may edit the text: change a value, add or remove a key, or rename one. This is also where the user edits ModelSpec fields the form does not show, such as the architecture or the implementation.
4. The user applies. The product checks the text (see Variations and errors). If it is accepted, the view closes, and the form, the custom fields list (`FLOW-CUSTOM-FIELDS`) and the compliance status show the result. Only what the user changed in the text changes: a key left as it was shown keeps the value the product held, so a value that was not a string is still saved as PRD-METAEDITOR-R12 says.
5. Instead of applying, the user may close the view. With no edits, it just closes. With edits not applied, the product asks whether to discard them; going back returns to the view with the edits.

Applied changes count toward unsaved changes like any other edit; an apply that changes nothing adds none.

## Variations and errors

In each case below the product refuses the whole apply: the view stays open with the user's text as typed, says what is wrong, and the metadata the product holds is unchanged.

- **Text that is not valid JSON.** The product says where, by line and column.
- **Valid JSON that is not one object of keys and values.** The product says it must be one object.
- **A value that is not a string.** The product names the key and says every value must be text, as PRD-METAEDITOR-R06 requires of what is saved.
- **The same key twice.** The product names the key.
- **A key that is empty or only spaces.** The product says a key is needed.

The view takes keys and values exactly as written, spaces and empty values included: it is the literal metadata. It does not check ModelSpec formats; a value the ModelSpec would reject is accepted, and the compliance status names it (PRD-METAEDITOR-R08).

## States

```mermaid
stateDiagram-v2
    [*] --> Viewing: open the view
    Viewing --> Edited: edit the text
    Edited --> Refused: apply invalid text
    Refused --> Edited: edit the text
    Edited --> [*]: apply valid text
    Viewing --> [*]: close or apply
    Edited --> Asking: close
    Refused --> Asking: close
    Asking --> Edited: go back
    Asking --> [*]: discard
```

## Requirements

- **FLOW-RAW-METADATA-R01**: When the user opens the raw metadata view, the product shall show every key and value of the metadata it holds, unsaved edits included, as one JSON object.
- **FLOW-RAW-METADATA-R02**: The product shall show each value in the raw metadata view as the string saving will write, a value that is not a string as its JSON text.
- **FLOW-RAW-METADATA-R03**: While the raw metadata view is open, the product shall not let the user edit the form.
- **FLOW-RAW-METADATA-R04**: When the user applies text that is not valid JSON, the product shall keep the view open with the text, give the line and column of the error, and leave the metadata unchanged.
- **FLOW-RAW-METADATA-R05**: When the user applies valid JSON that is not a single object, the product shall refuse it, say it must be one object, and leave the metadata unchanged.
- **FLOW-RAW-METADATA-R06**: When the user applies text with a value that is not a string, the product shall refuse it, name the key, and leave the metadata unchanged.
- **FLOW-RAW-METADATA-R07**: When the user applies text that holds a key twice, the product shall refuse it, name the key, and leave the metadata unchanged.
- **FLOW-RAW-METADATA-R08**: When the user applies text with a key that is empty or only spaces, the product shall refuse it and leave the metadata unchanged.
- **FLOW-RAW-METADATA-R09**: When the user applies accepted text, the product shall change exactly the keys the user added, removed or gave a different value from what the view showed, and keep every other key with the value it held.
- **FLOW-RAW-METADATA-R10**: When the user applies accepted text, the product shall hold its keys and values exactly as written, spaces and empty values included.
- **FLOW-RAW-METADATA-R11**: When an apply changes the metadata, the product shall show unsaved changes and show the result in the form, the custom fields list and the compliance status.
- **FLOW-RAW-METADATA-R12**: When an apply changes nothing, the product shall leave unsaved changes as they were.
- **FLOW-RAW-METADATA-R13**: When the user applies a value the ModelSpec does not allow for its field, the product shall accept it and the compliance status shall name the field.
- **FLOW-RAW-METADATA-R14**: When the user closes the raw metadata view with edits not applied, the product shall ask whether to discard them, and going back shall keep the edits.
- **FLOW-RAW-METADATA-R15**: While no file is open or a save runs, the product shall not open the raw metadata view.

## Out of scope

- The header outside the metadata: tensor names, shapes and offsets (PRD-METAEDITOR, Out of scope).
- Editing the raw metadata and the form side by side, live.
- Formatting the user's text on apply beyond what is needed to read it as JSON.

## Open questions

None.

## Changes

- 2026-12-08: created, ready. The view is modal, so it and the form never hold different edits. It accepts only one JSON object of string keys and string values, refusing the whole apply otherwise; an apply changes only what the user changed in the text, so values that are not strings keep PRD-METAEDITOR-R12's handling.
