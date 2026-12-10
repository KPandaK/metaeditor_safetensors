# Inbox

Findings from implementing sessions that need a planning pass: a brief that contradicts what the branch's code relies on, a decision the brief did not cover, a requirement that turned out untestable as written. Append one line per finding. Do not edit briefs from an implementing session. A harness or process proposal no code depends on is not an entry: it goes under the pull request's **Told at the start** (`CLAUDE.md`, Decide the details).

Format: `- [ ] YYYY-MM-DD BRIEF-ID (or none): what was found and what was done meanwhile.` Every list item in this file is an open entry in that format, under Open; the manifest check fails on any other, since nothing would hold the merge for it.

A planning pass resolves each entry by updating a brief or ADR and then deletes the line. CI's Inbox step fails while any `- [ ]` line remains, which holds the merge; the other checks stay green.

## Open

- [ ] 2026-12-10 FLOW-SET-THUMBNAIL: preparing and downscaling an image now run in the background (PRD-METAEDITOR-R11, a camera photo takes seconds to encode), so a save or an open can start meanwhile. The brief does not say what happens then; meanwhile a save that started drops the prepared thumbnail with "Thumbnail not set: a save started while it was being prepared.", and opening another file drops it without a message.
- [ ] 2026-12-10 FLOW-SET-THUMBNAIL: the variation "a thumbnail already in the file larger than the limit is shown and kept" has no requirement ID, so no test can cite it; nothing re-checks a held thumbnail meanwhile.
