---
id: PRD-METAEDITOR
type: product
title: MetaEditor Safetensors
status: ready
verified-by: review
references: []
adrs: [0003]
---

# MetaEditor Safetensors

## Problem

People who train or merge models publish them as model files whose metadata is often missing, wrong or non-standard: no title, author or license, no thumbnail, trigger words lost. Tools that read the files then show them badly or not at all. Writing the metadata by hand means editing a JSON header inside a file of several gigabytes, where one mistake can corrupt the model.

## Who it is for

Model creators: people who train, fine-tune or merge models and want each model file to carry complete, correct metadata before they publish or share it. They know their model well and the ModelSpec less well, and they cannot afford to damage a file that took hours to produce.

## Solution

MetaEditor Safetensors opens one model file at a time and shows its metadata as a form grouped around the ModelSpec, with a compliance status that says which ModelSpec fields are missing or invalid. The creator fills in the fields, sets a thumbnail, and adds custom fields of their own for anything the ModelSpec does not cover. The raw metadata is there for anything the form does not show. Saving writes the new metadata and leaves the model's tensors exactly as they were.

## Principles

- **Nothing changes unless the user changes it.** Opening a file, detecting what it is or computing its hash never alters the metadata; where the product can fill something in, it offers and the user decides.
- **Never put the model at risk.** Tensor data is never altered, and a failed or interrupted save leaves the file on disk as it was.
- **ModelSpec first, not only.** The form leads with ModelSpec fields, and custom fields and keys the form does not know are kept, shown and editable, never dropped.
- **What it writes is valid.** Every file the product saves is a valid model file that other tools can read: every metadata value is a string.
- **Light and responsive.** The product opens quickly and stays usable on files of many gigabytes; long work runs in the background with visible progress.
- **One file, done well.** Each capability is built for a single file before any capability works across many.

## Flows

- `FLOW-OPEN-FILE`: open a model file.
- `FLOW-EDIT-FORM`: edit metadata in the form.
- `FLOW-CUSTOM-FIELDS`: manage custom fields.
- `FLOW-SET-THUMBNAIL`: set the thumbnail.
- `FLOW-RAW-METADATA`: view and edit the raw metadata.
- `FLOW-SAVE`: save.

## Requirements

- **PRD-METAEDITOR-R01**: When the user opens a model file, the product shall leave its metadata unchanged and show no unsaved changes until the user edits something.
- **PRD-METAEDITOR-R02**: When the stored hash is missing or does not match the file, the product shall offer to set it and shall set it only if the user agrees.
- **PRD-METAEDITOR-R03**: The product shall never alter a model file's tensor data.
- **PRD-METAEDITOR-R04**: When a save fails or is interrupted, the product shall leave the file on disk as it was before the save and say that the save failed.
- ~~**PRD-METAEDITOR-R05**~~: retired 2026-12-07, see PRD-METAEDITOR-R12.
- **PRD-METAEDITOR-R06**: The product shall write every metadata value as a string.
- **PRD-METAEDITOR-R07**: The product shall let the user add, edit and remove custom fields.
- **PRD-METAEDITOR-R08**: The product shall show the file's ModelSpec compliance and name each required or recommended field that is missing or invalid.
- **PRD-METAEDITOR-R09**: The product shall let the user view and edit the raw metadata.
- **PRD-METAEDITOR-R10**: When the user would lose unsaved changes by opening another file or closing the product, the product shall ask first.
- **PRD-METAEDITOR-R11**: While a long operation runs, the product shall stay responsive and show its progress.
- **PRD-METAEDITOR-R12**: When the user saves, the product shall keep every metadata key that the user did not change with its value unchanged, except that a value that is not a string is written as its JSON text.
- **PRD-METAEDITOR-R13**: When a file's metadata holds a value that is not a string, the product shall show it as its JSON text and tell the user that saving will store it as a string.
- **PRD-METAEDITOR-R14**: The product shall show the detected model type and shall not store it in the metadata.
- **PRD-METAEDITOR-R15**: The product shall judge compliance against ModelSpec 1.0.1.
- **PRD-METAEDITOR-R16**: The product shall write the ModelSpec version field only when the user sets it.

## Out of scope

- Viewing, editing or converting tensors, and converting between model formats.
- Editing several files at once. Batch editing may come later, once single-file editing is complete; until then it is not built.
- A command-line interface or editing without the window.
- Training, running or uploading models.

## Open questions

None.

## Changes

- 2026-12-10: the owner overruled the thumbnail limit of 256 pixels: `FLOW-SET-THUMBNAIL` now limits the thumbnail's stored size, 2 MB by default and set in Settings. No requirement here changed.
- 2026-12-08: planning pass writing the flow briefs, now listed under Flows. Closes the thumbnail question on the owner's decision: above a size limit the product warns and offers to downscale, and never resizes without asking; `FLOW-SET-THUMBNAIL` sets the limit at 256 pixels on the longer side, after ModelSpec 1.0.1's recommendation. No requirement changed.
- 2026-12-07: planning pass on the owner's decisions. Model type is shown, never stored (added R14). A value that is not a string is kept as its JSON text and the user is told (retired R05, added R12 and R13). Compliance follows ModelSpec 1.0.1, and the version field is written only when the user sets it (added R15 and R16). Closes the two open questions on model type and ModelSpec version.
- 2026-12-07: created from the owner's answers and a survey of the existing app.
