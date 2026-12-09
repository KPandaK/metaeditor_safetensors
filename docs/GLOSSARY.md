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

## Distribution

- **Packaged build**: the product frozen with its own Python and Qt into one archive for one OS, which runs without Python installed. *Not:* bundle, binary, packaged venv.
- **Release**: a numbered version of the product, published on GitHub Releases with a packaged build for each OS.
