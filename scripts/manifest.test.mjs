// Tests for manifest.mjs: the inbox switch and inbox entries, the CI steps that
// run it, its repeated-label, repeated-section, definition, reference and
// vendored-file checks, the ADR index, and the citation it finds outside a test
// file. Each case runs the script in a scratch project with two briefs of its
// own, so the repository's briefs and generated files are never read or rewritten.
// Run: node --test scripts/manifest.test.mjs

import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { cpSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { after, test } from "node:test";

const ROOT = join(fileURLToPath(import.meta.url), "..", "..");
const scratch = [];
after(() => scratch.forEach((d) => rmSync(d, { recursive: true, force: true })));

const FLOW = `---
id: FLOW-EXAMPLE
type: flow
title: Do the example thing
status: ready
references: [ARCH-EXAMPLE]
adrs: [0001]
---

# Do the example thing

## Outcome

The user has the example.

## Requirements

- **FLOW-EXAMPLE-R01**: When the user asks, the product shall answer.
- **FLOW-EXAMPLE-R02**: The product shall say when it cannot answer.

## Open questions

## Changes

- 2026-01-01: created.
`;

const ARCH = `---
id: ARCH-EXAMPLE
type: architecture
title: How the example is built
status: draft
references: []
adrs: []
verified-by: review
---

# How the example is built

## Parts

One part.

## Changes

- 2026-01-01: created.
`;

// A scratch project: the two briefs above, one ADR, an inbox holding exactly
// `entries`, and the manifest script under test.
function copy(entries = "") {
  const dir = mkdtempSync(join(tmpdir(), "harness-manifest-"));
  scratch.push(dir);
  mkdirSync(join(dir, "docs", "briefs"), { recursive: true });
  mkdirSync(join(dir, "docs", "adr"));
  mkdirSync(join(dir, "scripts"));
  cpSync(join(ROOT, "scripts", "manifest.mjs"), join(dir, "scripts", "manifest.mjs"));
  writeFileSync(join(dir, "docs", "briefs", "FLOW-EXAMPLE.md"), FLOW);
  writeFileSync(join(dir, "docs", "briefs", "ARCH-EXAMPLE.md"), ARCH);
  writeFileSync(join(dir, "docs", "briefs", "INBOX.md"), `# Inbox\n\n## Open\n\n${entries}`);
  writeFileSync(join(dir, "docs", "adr", "README.md"), "# ADRs\n\n<!-- adr-index:start -->\n<!-- adr-index:end -->\n");
  writeFileSync(join(dir, "docs", "adr", "0001-record-decisions.md"), "# 0001: Record decisions\n\n- Status: accepted\n- Date: 2026-01-01\n");
  // A manifest that hangs fails this test rather than holding CI until the job's own timeout.
  const run = (...args) => spawnSync(process.execPath, [join(dir, "scripts", "manifest.mjs"), ...args], { encoding: "utf8", timeout: 60_000 });
  run.dir = dir;
  return run;
}

const problemsOf = (run) => readFileSync(join(run.dir, "docs", "MANIFEST.md"), "utf8").split("## Problems")[1];

test("the scratch project passes the check, and its ADR index is generated", () => {
  const run = copy();
  const checked = run("--check");
  assert.equal(checked.status, 0, checked.stdout);
  assert.match(checked.stdout, /2 briefs, 2 requirements, 0 cited, 1 ADRs, 0 inbox, 0 problems/);
  assert.match(readFileSync(join(run.dir, "docs", "adr", "README.md"), "utf8"), /\| \[0001\]\(0001-record-decisions\.md\) \| Record decisions \| accepted \|/);
  // Unverified requirements of a ready flow brief are listed, and are not a problem.
  assert.match(readFileSync(join(run.dir, "docs", "MANIFEST.md"), "utf8"), /- FLOW-EXAMPLE-R01\n- FLOW-EXAMPLE-R02/);
});

test("an open inbox entry fails the check only with --inbox", () => {
  const run = copy("- [ ] 2026-11-05 none: a gap.\n");
  assert.equal(run("--check").status, 0, "an implementing session's commit stays unblocked");
  const gate = run("--check", "--inbox");
  assert.equal(gate.status, 1);
  assert.match(gate.stdout, /1 inbox, 1 problems/);
  assert.equal(copy()("--check", "--inbox").status, 0, "an empty inbox passes everywhere");
});

test("CI runs the check, and holds the merge on the inbox in a step of its own", () => {
  const ci = readFileSync(join(ROOT, ".github", "workflows", "checks.yml"), "utf8");
  const runs = ci.split(/\r?\n/).filter((l) => /run: node scripts\/manifest\.mjs/.test(l)).map((l) => l.trim());
  assert.deepEqual(runs, ["run: node scripts/manifest.mjs --check", "run: node scripts/manifest.mjs --check --inbox"]);
  assert.match(ci, /^\s+pull_request:/m);
});

// A brief (FLOW-EXAMPLE unless named) with `section` inserted before its heading `before`; the check's problems.
function withSection(section, id = "FLOW-EXAMPLE", before = "## Open questions") {
  const run = copy();
  const brief = join(run.dir, "docs", "briefs", `${id}.md`);
  const text = readFileSync(brief, "utf8");
  assert.ok(text.includes(before), `${id} has ${before}`);
  writeFileSync(brief, text.replace(before, `${section}\n\n${before}`));
  const status = run("--check").status;
  return { status, problems: problemsOf(run) };
}

test("a bullet label repeated under one section name fails the check", () => {
  // What a union merge leaves: the old and new wording of one bullet, in a section whose heading also repeats,
  // a method whose parameters changed, and a nested bullet; a fence between them changes nothing.
  const { status, problems } = withSection(
    "## The list\n\n- **The foot** says one thing.\n\n```sh\n# a comment\n~~~\n```\n\n- **The foot** says another.\n" +
      "- `a.b { id }`: one.\n- `a.b { id, text }`: two.\n- **P**\n  - **Q** one.\n  - **Q** two.\n" +
      "```js x```\n- **Z** one.\n- **Z** two.",
  );
  assert.equal(status, 1);
  assert.match(problems, /FLOW-EXAMPLE: \*\*Z\*\* appears twice under "The list"/);
  assert.match(problems, /FLOW-EXAMPLE: \*\*The foot\*\* appears twice under "The list"/);
  assert.match(problems, /FLOW-EXAMPLE: `a\.b` appears twice under "The list"/);
  assert.match(problems, /FLOW-EXAMPLE: \*\*Q\*\* appears twice under "The list"/);
});

test("labels in fenced code, or nested under different bullets, are not repeats", () => {
  const { status, problems } = withSection("## Spare\n\n```\n- **X**\n- **X**\n```\n\n- **P**\n  - **Q** one.\n- **R**\n  - **Q** two.\n- plain\n  - **Q** three.");
  assert.equal(status, 0, problems);
});

test("a fence closes only on a bare marker of its own kind, at least as long", () => {
  // Were a shorter marker, or one with text after it, to close the fence, the bullets would repeat
  // and the last marker would open a fence never closed.
  const { status, problems } = withSection(
    "## Spare\n\n````\n```\n- **Y**\n- **Y**\n````\n\n```\n```js\n- **W**\n- **W**\n```\n\n~~~\n```\n- **V**\n- **V**\n~~~",
  );
  assert.equal(status, 0, problems);
});

test("a fence never closed fails the check", () => {
  const { status, problems } = withSection("## Spare\n\n```\n- **U**\n- **U**");
  assert.equal(status, 1);
  assert.match(problems, /FLOW-EXAMPLE: a code fence \(```\) is never closed/);
});

test("a requirement defined inside fenced code still counts", () => {
  const { status, problems } = withSection("```\n- **FLOW-EXAMPLE-R01**: a second definition.\n```");
  assert.equal(status, 1);
  assert.match(problems, /FLOW-EXAMPLE: requirement FLOW-EXAMPLE-R01 is defined 2 times/);
});

test("a section that appears twice fails the check", () => {
  // What a union merge leaves when both sides rewrote a section: both, each under its own heading.
  const { status, problems } = withSection("## Outcome\n\nA second copy.");
  assert.equal(status, 1);
  assert.match(problems, /FLOW-EXAMPLE: the section "Outcome" appears twice/);
});

test("a requirement is defined by its line's leading bold; its brief's IDs elsewhere on a line refer to one", () => {
  // A requirement that names another in full, and a prose bullet that names one, define nothing more.
  const { status, problems } = withSection(
    "- **FLOW-EXAMPLE-R98**: as FLOW-EXAMPLE-R01 says, and more.\n- **A case of its own** follows FLOW-EXAMPLE-R01.",
  );
  assert.equal(status, 0, problems);
  const retired = withSection("- ~~**FLOW-EXAMPLE-R01**~~: retired, see FLOW-EXAMPLE-R98.");
  assert.match(retired.problems, /requirement FLOW-EXAMPLE-R01 is defined 2 times/, "a struck-through line still defines its ID");
});

test("a reference to a brief that does not exist, and a reference cycle, fail the check", () => {
  const dangling = copy();
  const flow = join(dangling.dir, "docs", "briefs", "FLOW-EXAMPLE.md");
  writeFileSync(flow, FLOW.replace("references: [ARCH-EXAMPLE]", "references: [ARCH-EXAMPLE, LAY-NOWHERE]"));
  assert.equal(dangling("--check").status, 1);
  assert.match(problemsOf(dangling), /FLOW-EXAMPLE references LAY-NOWHERE, which does not exist/);

  const cycle = copy();
  writeFileSync(join(cycle.dir, "docs", "briefs", "ARCH-EXAMPLE.md"), ARCH.replace("references: []", "references: [FLOW-EXAMPLE]"));
  assert.equal(cycle("--check").status, 1);
  assert.match(problemsOf(cycle), /reference cycle: ARCH-EXAMPLE -> FLOW-EXAMPLE -> ARCH-EXAMPLE/);
});

test("a product or architecture brief must say it is verified by review", () => {
  const run = copy();
  writeFileSync(join(run.dir, "docs", "briefs", "ARCH-EXAMPLE.md"), ARCH.replace("verified-by: review\n", ""));
  assert.equal(run("--check").status, 1);
  assert.match(problemsOf(run), /ARCH-EXAMPLE: architecture briefs must declare verified-by: review/);
});

test("an unverified requirement cited only outside a test file names that file", () => {
  const run = copy();
  const id = "FLOW-EXAMPLE-R01";
  mkdirSync(join(run.dir, "src"));
  writeFileSync(join(run.dir, "src", "lib.rs"), `// verifies: ${id}\n`);
  const missed = run("--verifies", id);
  assert.equal(missed.status, 1);
  const where = /FLOW-EXAMPLE-R01 \(cited only in src\/lib\.rs, which is not a test file\)/;
  assert.match(missed.stderr, where);
  assert.match(readFileSync(join(run.dir, "docs", "MANIFEST.md"), "utf8"), where);
  mkdirSync(join(run.dir, "tests"));
  writeFileSync(join(run.dir, "tests", "a.rs"), `// verifies: ${id}\n`);
  const cited = run("--verifies", id);
  assert.equal(cited.status, 0, cited.stderr);
  assert.doesNotMatch(readFileSync(join(run.dir, "docs", "MANIFEST.md"), "utf8"), /cited only in/);
});

test("a test that cites a requirement no brief defines fails the check", () => {
  const run = copy();
  mkdirSync(join(run.dir, "tests"));
  writeFileSync(join(run.dir, "tests", "a_test.go"), "// verifies: FLOW-EXAMPLE-R77\n");
  assert.equal(run("--check").status, 1);
  assert.match(problemsOf(run), /tests cite FLOW-EXAMPLE-R77, which no brief defines/);
});

test("an inbox list item that is not an open entry fails the check", () => {
  // A finding written without its checkbox, ticked, or as a numbered item holds nothing at the merge.
  const run = copy(
    "- 2026-11-05 none: a gap with no checkbox.\n- [x] 2026-11-05 none: a ticked one.\n1. 2026-11-05 none: a numbered one.\n2) [ ] 2026-11-05 none: numbered with a box.\n-[x] 2026-11-05 none: ticked, no space.\n- [ ] 2026-11-05 none: an open one.\n-[ ] 2026-11-05 none: open, no space.\n",
  );
  assert.equal(run("--check").status, 1);
  const manifest = readFileSync(join(run.dir, "docs", "MANIFEST.md"), "utf8");
  assert.match(manifest, /2 open entries in docs\/briefs\/INBOX\.md/, "an entry with no space after its dash counts as open");
  const problems = manifest.split("## Problems")[1];
  assert.equal(problems.match(/is not an open entry/g)?.length, 5, problems);
  assert.doesNotMatch(problems, /open, no space/);
  assert.doesNotMatch(problems, /an open one/);
});

test("a vendored file that changed without its pin fails the check, in any pin file", () => {
  const run = copy();
  const skills = join(run.dir, ".claude", "skills");
  mkdirSync(join(skills, "x"), { recursive: true });
  writeFileSync(join(skills, "x", "SKILL.md"), "one\r\ntwo\r\n");
  // The pin is of the text with LF endings, so a CRLF checkout matches.
  const pin = createHash("sha256").update("one\ntwo\n").digest("hex");
  writeFileSync(join(skills, "PROJECT.sha256"), `${pin}  .claude/skills/x/SKILL.md\n`);
  assert.equal(run("--check").status, 0, problemsOf(run));
  writeFileSync(join(skills, "x", "SKILL.md"), "one\ntwo\nthree\n");
  assert.equal(run("--check").status, 1);
  assert.match(problemsOf(run), /vendored file \.claude\/skills\/x\/SKILL\.md changed without updating \.claude\/skills\/PROJECT\.sha256/);
});
