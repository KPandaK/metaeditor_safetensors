# Inbox

Findings from implementing sessions that need a planning pass: a brief that contradicts what the branch's code relies on, a decision the brief did not cover, a requirement that turned out untestable as written. Append one line per finding. Do not edit briefs from an implementing session. A harness or process proposal no code depends on is not an entry: it goes under the pull request's **Told at the start** (`CLAUDE.md`, Decide the details).

Format: `- [ ] YYYY-MM-DD BRIEF-ID (or none): what was found and what was done meanwhile.` Every list item in this file is an open entry in that format, under Open; the manifest check fails on any other, since nothing would hold the merge for it.

A planning pass resolves each entry by updating a brief or ADR and then deletes the line. CI's Inbox step fails while any `- [ ]` line remains, which holds the merge; the other checks stay green.

## Open

- [ ] 2026-12-08 FLOW-RAW-METADATA: the brief does not say what happens to a custom field typed but not yet added, or a key typed and not entered, when the raw metadata view opens. Meanwhile the product enters them first as save does (FLOW-CUSTOM-FIELDS-R14), so the view shows them, and opens the view even when a typed key is refused (unlike FLOW-CUSTOM-FIELDS-R15 for save, open and close), because FLOW-CUSTOM-FIELDS-R09's message sends a refused ModelSpec key to this view; the refused key stays typed in the list.
