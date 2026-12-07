# Inbox

Findings from implementing sessions that need a planning pass: a brief that contradicts what the branch's code relies on, a decision the brief did not cover, a requirement that turned out untestable as written. Append one line per finding. Do not edit briefs from an implementing session. A harness or process proposal no code depends on is not an entry: it goes under the pull request's **Told at the start** (`CLAUDE.md`, Decide the details).

Format: `- [ ] YYYY-MM-DD BRIEF-ID (or none): what was found and what was done meanwhile.` Every list item in this file is an open entry in that format, under Open; the manifest check fails on any other, since nothing would hold the merge for it.

A planning pass resolves each entry by updating a brief or ADR and then deletes the line. CI's Inbox step fails while any `- [ ]` line remains, which holds the merge; the other checks stay green.

## Open

- [ ] 2026-12-07 PRD-METAEDITOR: the model type (open question) is now shown only: the Model Type box shows the detected type, is read-only and writes nothing. A `metaeditor.model_type` key that older versions wrote is neither shown nor removed, only kept on save. Decide whether it is stored, and as which key.
- [ ] 2026-12-07 PRD-METAEDITOR: R05 ("keep every key the user did not change exactly as it was") and R06 ("every value as a string") conflict for a file whose metadata holds a non-string value, which other tools can write. Meanwhile a save writes such a value as its JSON text, so the file stays valid. Decide which requirement wins, or refuse the save.
- [ ] 2026-12-07 PRD-METAEDITOR: R08's required and recommended fields depend on the ModelSpec version, which is an open question. Meanwhile compliance uses the fields the code already listed: required sai_model_spec, architecture, implementation, title, plus resolution for image models and data_format for text models; recommended description, author, date, hash_sha256.

