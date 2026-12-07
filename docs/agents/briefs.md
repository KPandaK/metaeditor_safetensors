# Briefs

How a brief is written and changed. Read this before writing or changing one; `CLAUDE.md` (Roles) says who may. A brief is the source of truth for one capability of the product, written from the user's perspective. Code and tests derive from briefs and cite them. Briefs never cite code. The rules here implement ADR 0002.

## Types

| Type | Describes | ID prefix | Requirement IDs |
|------|-----------|-----------|-----------------|
| product | what the product is, for whom, and the principles that resolve trade-offs | `PRD-` | verified by review |
| flow | what a user does across screens and systems to reach an outcome | `FLOW-` | yes, tested |
| layout | which elements a screen or region contains and how they relate | `LAY-` | optional |
| component | one behavior-heavy interface piece: purpose, behavior, accessibility | `CMP-` | optional |
| protocol | how two parts of the system talk: messages, schemas, sequencing | `PROTO-` | yes, tested |
| architecture | how the system is built: parts, boundaries, responsibilities | `ARCH-` | verified by review |

Use the types the project needs: one with no interface has no layout or component briefs. A component brief exists only for a component with non-trivial behavior. Appearance, states, variants and tokens belong to the design system, not to briefs.

A template for each type is in `docs/briefs/templates/`.

## Referencing

A brief references other briefs by ID in its front matter and in prose. Two rules, both checked by the manifest: no reference cycles, and no restating. If a flow needs to say what a screen contains, it references the layout brief; it does not describe it.

## Identity

- Brief IDs are the type prefix plus a short uppercase slug: `LAY-SHELL`, `FLOW-SIGN-IN`.
- The file is `docs/briefs/<ID>.md`.
- Requirement IDs are the brief ID plus `-R` and a two-digit-or-more number: `FLOW-SIGN-IN-R03`. Allocated in order, never reused. The manifest reports duplicates.

## Front matter

```yaml
---
id: FLOW-SIGN-IN
type: flow
title: Sign in
status: draft
references: [LAY-SHELL]
adrs: [0002]
---
```

Product and architecture briefs add `verified-by: review`.

`status` is one of:

- `draft`: a paragraph of intent and a list of open questions. Not yet buildable.
- `ready`: fully written, requirements allocated, next to be built.
- `built`: implemented and verified. Changes from here are deliberate.
- `deprecated`: no longer true; kept for its IDs. Says what replaced it.

## Requirements

One testable statement per requirement, written in the form "When X, the product shall Y" or "The product shall Y" where no trigger applies, naming the product by its glossary term, as a list item with its ID in bold:

```markdown
- **FLOW-SIGN-IN-R01**: When the user submits an address that has no account, the product shall say so without saying whether the password was right.
```

- The ID in a line's leading bold defines the requirement. An ID written in full anywhere else, in a requirement or in prose, refers to one.
- Rewording that preserves meaning keeps the ID.
- A change of meaning retires the old ID and allocates a new one. Mark the retired line with strikethrough and say what replaced it: `- ~~**FLOW-SIGN-IN-R02**~~: retired 2026-01-15, see FLOW-SIGN-IN-R07.`
- A rule a test could check carries a requirement ID, never only prose.
- A test cites a requirement with the literal text `verifies: FLOW-SIGN-IN-R01` in its name or a comment. Only citations in test files count: `TEST_PATH` in `scripts/manifest.mjs` says what a test file is and `CODE_EXT` which files are searched, and both are edited to fit the project's languages. For a requirement cited only elsewhere, the manifest names the file.

## Changing a brief

- `draft` briefs may be rewritten freely by planning sessions.
- `ready` and `built` briefs change in a planning pass that lists the requirement IDs added, retired, or reworded. In the same change, each test that cites a retired ID is cited to the new ID when what it asserts is true under the new wording, and loses its citation otherwise, so the new ID shows as unverified until it is built.
- A planning pass searches the briefs for each rule it changes and changes every statement of that rule in the same commit.
- Each brief ends with a `## Changes` section, newest first, one line per change. Briefs merge with git's union driver (`.gitattributes`), so two branches that each add a Changes line or a requirement merge by keeping both lines. After such a merge, read the section and run the manifest check, which reports a requirement defined twice, a section that appears twice, and a bullet label repeated under one section name. A rewritten bullet or paragraph survives such a merge as both its old and new wording; keep the version the brief's newest change says.
