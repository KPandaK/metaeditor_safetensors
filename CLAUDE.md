# MetaEditor Safetensors

**The goal:** A lightweight desktop GUI for inspecting and editing the metadata in `.safetensors` model files, following the Stability AI ModelSpec.

Every rule here serves this goal; where none fits a case, do what serves it best. The product brief says it in full.

## Getting started

The harness was adopted on 2026-12-07 into a codebase that already works; there are no briefs yet. In a planning session: write the product brief from `docs/briefs/templates/product.md`, restate its goal above, and record the existing choice of stack as an ADR. Then backfill briefs for what is already built, a capability at a time, starting where work is planned next, and add `verifies:` citations to the tests that cover them. Delete this section once the product brief and the stack ADR are accepted.

## How we work

- **MetaEditor Safetensors is built agentically.** Agents specify, implement, verify and review; the owner sets direction and makes the calls listed under Decide the details. Verification is the bottleneck, so prefer a check a machine runs over a person reading a diff. When an agent gets something wrong, fix the harness (brief, skill, check, hook) as well as the code. A lesson goes in the harness, not in an agent's memory, which other agents never see; memory is for what does not belong in the repository.
- **Every line is a liability.** Code, briefs and skills are cheap to generate and expensive to keep, so the usual failure is organic growth: bolting more onto an interface without asking whether its shape still fits. Look for something to retire before you add. When drift already causes friction, propose the reshape (a follow-up or a ticket) instead of patching around it again. A pull request that adds surface and removes none says what it keeps and why.
- **Check assumptions before building.** Before building anything that rests on a reading of a brief or on how a peer behaves, write the plan to `.scratch/plan.md`, opening with what the work is for, what it won't touch and what done is, then its assumptions. Have the `assumption-checker` agent try to disprove them in a fresh context, given the plan and the request behind it. Change the plan where one is false.
- **Briefs are the source of truth for behavior.** They live in `docs/briefs/`. Code and tests derive from briefs and cite them by requirement ID. Briefs never cite files, functions, or code. Read `docs/agents/briefs.md` before writing or changing one.
- **Decisions live in `docs/adr/`.** Before proposing a change of direction, read the ADR index. Record a decision from `0000-template.md` when it would be costly to reverse or a future reader could plausibly choose differently. An accepted record binds: build within it, or record one that supersedes it; never edit it except its status.
- **Words live in `docs/GLOSSARY.md`.** Use the glossary term everywhere: briefs, identifiers, interface copy. A new concept gets a term before it is used: planning sessions add it, implementing sessions propose it as an inbox line.
- **Roles.** Planning sessions set `AGENT_ROLE=planning`, or run `node scripts/role.mjs planning` in their checkout, and may edit briefs and their rules, ADRs, the glossary, `CLAUDE.md` and `.claude/`. Implementing sessions build, leave those planning-only paths alone (a hook enforces this for edit tools), and record anything a brief gets wrong or leaves open as a line in `docs/briefs/INBOX.md`, then continue; CI holds the merge until a planning pass closes it.
- **Requirement IDs are stable.** Tests cite them with `verifies: <ID>`; only citations in test files count. Commits that implement requirements end with an `Implements:` trailer listing the IDs. Run `node scripts/manifest.mjs --check` before committing (a hook runs it on an agent's `git commit` and blocks on a problem).
- **Working plans live in `.scratch/`,** uncommitted.

## Decide the details

A call is the owner's when it:

- departs from the goal, or from a principle here or in the product brief;
- is costly to reverse: it loses or migrates people's data, changes a shipped format, or rewrites published history;
- changes a decision the owner made, in an ADR or in their own recorded words;
- spends the owner's money, accounts or machine in a new way, or relaxes a gate the owner set (a check, a hook, a branch rule, a security alert);
- needs the owner's eyes or hands: a merge only the owner makes, or a step no session or tool can take (find that out first).

Every other call is the session's, technical ones included, however large: decide it as serves the people the product brief names best. Record it once, under the pull request's **Calls**: one line each, saying what it rested on (a brief, an ADR or judgment), marked `(may overrule)` where the owner might; a planning session also writes it in the brief's Changes line. End the body with **Told at the start**: up to three lines on what you should have been told before you began, each naming the document that should change, or none. A skill that says to ask the user means this test, unless the owner invoked it.

Bring the owner one of their calls in plain English first: what goes wrong, for whom, why it matters, what to decide, and what you recommend. Technical detail follows it. Carry on with what does not wait on the answer.

## Stack

Python 3.14 (ADR 0003) with PySide6 (Qt for Python), a desktop app for Windows, macOS and Linux, laid out as models, views, layouts, controllers, services and widgets under `metaeditor_safetensors/`. Poetry manages dependencies and the `justfile` holds the tasks: `just install`, `just compile` (regenerates `resources_rc.py` from `resources.qrc`; never edit the generated file), `just test` (pytest), and `just presub` (Ruff format and lint, mypy, tests) before committing. Read `docs/agents/development.md` before setting up, building or testing, or when a step fails. The architecture is the `ARCH-` brief once written; the reasons are in the ADRs.

## Writing for agents

Keep every document short enough to read in one sitting. Put detail behind a pointer whose wording says when to follow it. State what to do rather than what to avoid. Describe what is now: the history of a change belongs in the ADR or brief change log that made it, and a pull request body covers only what its own diff changes. Rules a session follows live here, in `docs/agents/` and in the skills; a README introduces its folder to a person and holds none. When a document grows past about two pages, split it. The `writing-for-agents` skill has the full reference.
