# Inbox

Findings from implementing sessions that need a planning pass: a brief that contradicts what the branch's code relies on, a decision the brief did not cover, a requirement that turned out untestable as written. Append one line per finding. Do not edit briefs from an implementing session. A harness or process proposal no code depends on is not an entry: it goes under the pull request's **Told at the start** (`CLAUDE.md`, Decide the details).

Format: `- [ ] YYYY-MM-DD BRIEF-ID (or none): what was found and what was done meanwhile.` Every list item in this file is an open entry in that format, under Open; the manifest check fails on any other, since nothing would hold the merge for it.

A planning pass resolves each entry by updating a brief or ADR and then deletes the line. CI's Inbox step fails while any `- [ ]` line remains, which holds the merge; the other checks stay green.

## Open

- [ ] 2026-12-10 FLOW-EDIT-FORM: no requirement says that editing a form text box (description, usage hint) keeps the characters the user did not touch, or how a typed line break is written beside a kept carriage return; FLOW-CUSTOM-FIELDS-R17 to R19 say both for custom fields only. Meanwhile both boxes follow those three rules, and the tests cite FLOW-EDIT-FORM-R01 and R07.
