# Glossary

One term per concept. Use these words in briefs, identifiers, and interface copy. Add a term here before using a new concept anywhere else. A term that ends in a *Not:* list names the words it replaces.

Topic headings, then one line per term: `- **Term**: definition.` Keep a definition to one or two sentences that say what the thing is.

## Product

- **MetaEditor Safetensors**: the product this repository builds.
- **Model creator**: someone who trains, fine-tunes or merges models and publishes or shares the model files; the person the product serves.
- **Model file**: a `.safetensors` file: a JSON header holding the metadata, followed by the tensor data. *Not:* model, checkpoint, safetensors.
- **Tensor data**: the model's weights, everything in a model file after the header. The product never alters it.

## Metadata

- **Metadata**: the string keys and string values in a model file's header that describe the model. *Not:* header, tags.
- **ModelSpec**: the Stability AI Model Metadata Specification, which names the standard metadata keys and their formats.
- **ModelSpec field**: a metadata key the ModelSpec defines, such as title, author or license; each is required, recommended or optional.
- **Custom field**: a metadata key the ModelSpec does not define, added or kept by the user.
- **Raw metadata**: all of a file's metadata as its keys and values, including keys the form does not show.
- **Thumbnail**: the preview image stored in the metadata as a data URI. *Not:* cover image, preview.
- **Hash**: the SHA-256 of a model file's tensor data, stored as a ModelSpec field.
- **Compliance status**: how far a file's metadata meets the ModelSpec: compliant, partial or not compliant, with the fields that are missing or invalid.

## Editing

- **Form**: the main window's fields for the ModelSpec fields a model creator most often sets, with the thumbnail and the custom fields list. *Not:* editor panel.
- **Custom fields list**: the part of the form that lists every custom field with its key and value and lets the user add, edit and remove them.
- **Raw metadata view**: the view that shows all of the metadata the product holds as one JSON object for the user to read and edit as text.
- **Recent files**: the model files the user opened or saved most recently, which File > Open Recent lists to open again.
- **Hash check**: the product's background computation of the hash of the open file's tensor data, to compare with the stored hash.
- **Apply**: to put the edits made in the raw metadata view into the metadata the product holds.
- **Settings**: the product's preferences, set in its Settings dialog and kept between runs.
- **Thumbnail size limit**: the largest stored size a thumbnail the user picks may have before the product offers to downscale it; the stored size is that of the WebP data URI the thumbnail field holds.
- **Unsaved changes**: the difference between the metadata the product holds and the file as it was last opened or saved; there are none once they match again. *Not:* dirty.

## Distribution

- **Packaged build**: the product frozen with its own Python and Qt into one archive for one OS, which runs without Python installed. *Not:* bundle, binary, packaged venv.
- **Release**: a numbered version of the product, published on GitHub Releases with a packaged build for each OS.
