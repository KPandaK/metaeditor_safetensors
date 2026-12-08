---
id: FLOW-SET-THUMBNAIL
type: flow
title: Set the thumbnail
status: ready
references: [PRD-METAEDITOR]
adrs: []
---

# Set the thumbnail

## Outcome

The metadata the product holds carries the thumbnail the model creator chose, at a size they agreed to, or no thumbnail if they cleared it, ready to save.

## Trigger

A model file is open (`FLOW-OPEN-FILE`) and no save is running. The user chooses Set, View or Clear beside the thumbnail in the form.

## Steps

1. **Set.** The user picks an image file; the dialog offers common image types (PNG, JPEG, WebP, BMP, GIF, TIFF, SVG, ICO).
2. If the image's longer side is above the size limit of 256 pixels, the product says how large it is and offers three choices: downscale it so the longer side is 256 pixels, keeping its proportions; keep it as chosen; or cancel. It never changes the image's size unless the user chooses to downscale.
3. The product holds the image as a WebP data URI in the ModelSpec thumbnail field and shows it in the form. The window shows unsaved changes and the status bar says the thumbnail is set.
4. **View.** The product shows the thumbnail in its own window at its own size, scaled down only if it would not fit the screen.
5. **Clear.** The product no longer holds a thumbnail, the form shows none, and the status bar says it is cleared.

The limit rests on ModelSpec 1.0.1, which asks for a very small thumbnail and recommends 256x256. It also bounds what the thumbnail adds to the file's metadata: a 256x256 image is at most 256 KiB before it is compressed, where a photo straight from a camera can add megabytes.

## Variations and errors

- **The image cannot be read.** The status bar says the thumbnail could not be set; the thumbnail stays as it was.
- **An image within the limit** (longer side 256 pixels or fewer) is set without asking.
- **The user cancels the size offer**, or the file dialog. The thumbnail stays as it was.
- **View with no thumbnail, or one the product cannot show.** The status bar says there is no thumbnail to view, or that it is invalid.
- **A thumbnail already in the file** larger than the limit is shown and kept as it is; the offer applies only to an image the user picks.

## Requirements

- **FLOW-SET-THUMBNAIL-R01**: When the user sets a thumbnail from an image the product can read, the product shall hold it as a WebP data URI in the thumbnail field and show it in the form.
- **FLOW-SET-THUMBNAIL-R02**: When the user picks an image the product cannot read, the product shall say the thumbnail could not be set and keep the thumbnail as it was.
- **FLOW-SET-THUMBNAIL-R03**: When the user picks an image whose longer side is above 256 pixels, the product shall say so and offer to downscale it, keep it as chosen, or cancel, before it holds anything.
- **FLOW-SET-THUMBNAIL-R04**: When the user chooses to downscale, the product shall hold the image with its longer side at 256 pixels and its proportions kept.
- **FLOW-SET-THUMBNAIL-R05**: When the user chooses to keep the image as chosen, the product shall hold it at its own size.
- **FLOW-SET-THUMBNAIL-R06**: When the user cancels the size offer, the product shall keep the thumbnail as it was.
- **FLOW-SET-THUMBNAIL-R07**: When the user picks an image whose longer side is 256 pixels or fewer, the product shall set it without asking.
- **FLOW-SET-THUMBNAIL-R08**: When the user views the thumbnail, the product shall show it in its own window at its own size, or smaller only to fit the screen.
- **FLOW-SET-THUMBNAIL-R09**: When the user clears the thumbnail, the product shall no longer hold the thumbnail field.
- **FLOW-SET-THUMBNAIL-R10**: When the user views the thumbnail and there is none, the product shall say there is no thumbnail to view.

## Out of scope

- Cropping, editing or choosing an image from anywhere but a file.
- Changing a thumbnail the file already holds without the user picking a new image.

## Open questions

None.

## Changes

- 2026-12-08: created. Set, View and Clear are as built; the size limit is the owner's decision (warn and offer to downscale, never resize without asking), at 256 pixels on the longer side after ModelSpec 1.0.1's recommendation. Ready, not built: R03 to R07 are new, and R01, R02, R08, R09 and R10 have no test yet. Review split R08 and corrected it: the view fits the screen.
