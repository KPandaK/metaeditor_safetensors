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
2. The product prepares the image in the background, and downscaling runs the same way: for a photo from a camera either can take seconds, so the status bar says the thumbnail is being prepared and the window stays usable (PRD-METAEDITOR-R11). It works out the image's stored size: the size of the WebP data URI it would hold in the thumbnail field, which is what the thumbnail adds to the model file. If that is above the thumbnail size limit (2 MB unless the user changed it in Settings), the product says how large it would be and what the limit is, and offers three choices: downscale it, shrinking it with its proportions kept only as far as needed to bring its stored size within the limit; keep it as chosen; or cancel. It never changes the image's size unless the user chooses to downscale.
3. The product holds the image as a WebP data URI in the ModelSpec thumbnail field and shows it in the form. The window shows unsaved changes and the status bar says the thumbnail is set.
4. **View.** The product shows the thumbnail in its own window at its own size, scaled down only if it would not fit the screen.
5. **Clear.** The product no longer holds a thumbnail, the form shows none, and the status bar says it is cleared.

The limit bounds what the thumbnail adds to the model file's metadata, which every save writes. 2 MB leaves room for a detailed preview while catching a photo straight from a camera; ModelSpec 1.0.1 asks for a much smaller thumbnail, and a creator who wants that can lower the limit. In Settings the user can set the limit to any size from 0.1 MB upward, in steps of 0.1 MB (1 MB is 1,000,000 bytes); the product keeps it between runs, like its other settings. Changing the limit changes nothing already held or in the file.

## Variations and errors

- **The image cannot be read.** The status bar says the thumbnail could not be set; the thumbnail stays as it was.
- **An image within the limit** (stored size at or under it) is set without asking.
- **The user cancels the size offer**, or the file dialog. The thumbnail stays as it was.
- **View with no thumbnail, or one the product cannot show.** The status bar says there is no thumbnail to view, or that it is invalid.
- **A thumbnail already in the file** larger than the limit is shown and kept as it is; the offer applies only to an image the user picks. Changing the limit leaves a thumbnail already held as it is.
- **A save starts while the image is being prepared.** The file is saved without it: once prepared, the product does not hold it and says it was not set because a save started. The user can set it again.
- **The user opens another file or closes the product while the image is being prepared.** The product drops it without a word, since the choice belonged to the file that was open.

## Requirements

- **FLOW-SET-THUMBNAIL-R01**: When the user sets a thumbnail from an image the product can read, the product shall hold it as a WebP data URI in the thumbnail field and show it in the form.
- **FLOW-SET-THUMBNAIL-R02**: When the user picks an image the product cannot read, the product shall say the thumbnail could not be set and keep the thumbnail as it was.
- ~~**FLOW-SET-THUMBNAIL-R03**~~: retired 2026-12-10, see FLOW-SET-THUMBNAIL-R14.
- ~~**FLOW-SET-THUMBNAIL-R04**~~: retired 2026-12-10, see FLOW-SET-THUMBNAIL-R15.
- **FLOW-SET-THUMBNAIL-R05**: When the user chooses to keep the image as chosen, the product shall hold it at its own size.
- **FLOW-SET-THUMBNAIL-R06**: When the user cancels the size offer, the product shall keep the thumbnail as it was.
- ~~**FLOW-SET-THUMBNAIL-R07**~~: retired 2026-12-10, see FLOW-SET-THUMBNAIL-R16.
- **FLOW-SET-THUMBNAIL-R08**: When the user views the thumbnail, the product shall show it in its own window at its own size, or smaller only to fit the screen.
- **FLOW-SET-THUMBNAIL-R09**: When the user clears the thumbnail, the product shall no longer hold the thumbnail field.
- **FLOW-SET-THUMBNAIL-R10**: When the user views the thumbnail and there is none, the product shall say there is no thumbnail to view.
- **FLOW-SET-THUMBNAIL-R11**: Until the user changes it, the product shall use a thumbnail size limit of 2 MB.
- **FLOW-SET-THUMBNAIL-R12**: When the user sets the thumbnail size limit in Settings, the product shall accept any size from 0.1 MB upward in steps of 0.1 MB and use it for the next image the user picks.
- **FLOW-SET-THUMBNAIL-R13**: When the product starts, it shall use the thumbnail size limit the user last set.
- **FLOW-SET-THUMBNAIL-R14**: When the user picks an image whose stored size would be above the thumbnail size limit, the product shall say how large it would be and what the limit is, and offer to downscale it, keep it as chosen, or cancel, before it holds anything.
- **FLOW-SET-THUMBNAIL-R15**: When the user chooses to downscale, the product shall hold the image shrunk with its proportions kept, with a stored size at or under the thumbnail size limit, and with sides no more than a tenth smaller than the largest that would fit.
- **FLOW-SET-THUMBNAIL-R16**: When the user picks an image whose stored size is at or under the thumbnail size limit, the product shall set it without asking.
- **FLOW-SET-THUMBNAIL-R17**: When a picked image finishes being prepared while a save runs, the product shall not hold it and shall say it was not set because a save started.
- **FLOW-SET-THUMBNAIL-R18**: When the user opens another file while a picked image is being prepared, the product shall not hold it in the newly opened file's metadata.
- **FLOW-SET-THUMBNAIL-R19**: When the user opens a file whose thumbnail is above the thumbnail size limit, the product shall show it, keep it unchanged, and make no size offer.
- **FLOW-SET-THUMBNAIL-R20**: When the user changes the thumbnail size limit, the product shall keep the thumbnail it holds unchanged.

## Out of scope

- Cropping, editing or choosing an image from anywhere but a file.
- Changing a thumbnail the file already holds without the user picking a new image.

## Open questions

None.

## Changes

- 2026-12-10: added R17 to R20 from implementation (thumbnail limit, PR #76). Preparing and downscaling run in the background. A save that starts meanwhile drops the prepared image with a message (R17), and opening another file or closing drops it silently (R18). A thumbnail already in the file is kept and never offered (R19), and changing the limit leaves the held thumbnail as it is (R20). These are the orchestrator's calls.
- 2026-12-10: the owner overruled the 256-pixel limit. The limit now measures the thumbnail's stored size, defaults to 2 MB, and is a setting (R11 to R13 added); downscaling shrinks only as far as the limit needs. R03, R04 and R07, which measured pixels, are retired for R14, R15 and R16. The setting's range, steps and the stored-size measure are the orchestrator's calls.
- 2026-12-08: created. Set, View and Clear are as built; the size limit is the owner's decision (warn and offer to downscale, never resize without asking), at 256 pixels on the longer side after ModelSpec 1.0.1's recommendation. Ready, not built: R03 to R07 are new, and R01, R02, R08, R09 and R10 have no test yet.
