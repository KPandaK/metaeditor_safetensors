#!/usr/bin/env node
// Regenerates docs/MANIFEST.md and the ADR index table in docs/adr/README.md.
//
//   node scripts/manifest.mjs          write both files
//   node scripts/manifest.mjs --check  also exit 1 if there are problems
//   node scripts/manifest.mjs --check --inbox  count open inbox entries as a
//                                     problem too: CI does on main, so none
//                                     stays there (docs/adr/0002)
//   node scripts/manifest.mjs --verifies ID,ID  also exit 1 if a listed ID
//                                     has no `verifies:` line in a test file,
//                                     naming the file that cites it when that
//                                     file is not a test file
//
// Both outputs are generated. Edit briefs and ADRs, not the outputs.
// Rules implemented here are those of ADR 0002 and docs/agents/briefs.md.

import { createHash } from "node:crypto";
import { existsSync, readdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { basename, join, relative, sep } from "node:path";
import { fileURLToPath } from "node:url";

// An open inbox entry is a line starting `- [ ]`: the merge is held while one
// exists. Every other list item (bulleted or numbered, with no checkbox or a
// ticked one) reads as a finding and holds nothing, so it is a problem.
// A line is tried as an open entry first, so one written `-[ ]`, with no
// space, is never taken for anything else.
function inboxEntries(text) {
  const isOpen = (l) => /^\s*-\s*\[ \]/.test(l);
  const isItem = (l) => /^\s*(?:[-*+]|\d+[.)])(?:\s|\[)/.test(l);
  const lines = text.split(/\r?\n/);
  return { open: lines.filter(isOpen).length, other: lines.filter((l) => isItem(l) && !isOpen(l)) };
}
const inboxHold = (n) => `${n} open inbox entr${n === 1 ? "y needs" : "ies need"} a planning pass`;

const ROOT = join(fileURLToPath(import.meta.url), "..", "..");
const BRIEFS_DIR = join(ROOT, "docs", "briefs");
const ADR_DIR = join(ROOT, "docs", "adr");
const INBOX = join(BRIEFS_DIR, "INBOX.md");
const OUT = join(ROOT, "docs", "MANIFEST.md");
const ADR_README = join(ADR_DIR, "README.md");
const CHECK = process.argv.includes("--check");
const INBOX_BLOCKS = process.argv.includes("--inbox");
// The requirement IDs a ticket implements, each of which must be cited by a test.
// Every argument after the flag up to the next flag counts, so an unquoted
// "A, B" that the shell splits in two still lists both IDs.
const flag = process.argv.indexOf("--verifies");
const after = flag < 0 ? [] : process.argv.slice(flag + 1);
const end = after.findIndex((a) => a.startsWith("--"));
const REQUIRED = after.slice(0, end < 0 ? after.length : end).join(",").split(",").map((s) => s.trim()).filter(Boolean);
if ((flag >= 0 && !REQUIRED.length) || process.argv.some((a) => a.startsWith("--verifies="))) {
  console.error("--verifies needs requirement IDs: --verifies FLOW-X-R01,FLOW-X-R02");
  process.exit(2);
}

const PREFIXES = "PRD|FLOW|LAY|CMP|PROTO|ARCH";
const BRIEF_ID = new RegExp(`^(?:${PREFIXES})-[A-Z0-9]+(?:-[A-Z0-9]+)*$`);
const REQ = `(?:${PREFIXES})-[A-Z0-9]+(?:-[A-Z0-9]+)*-R\\d{2,}`;
const REQ_ID = new RegExp(`\\b(${REQ})\\b`, "g");
// A requirement is defined by the ID in its line's leading bold, struck
// through when retired. An ID anywhere else on a line refers to one.
const DEFINITION = new RegExp(`^\\s*-\\s*(~~)?\\s*\\*\\*(${REQ})\\*\\*`);
const VERIFIES = new RegExp(`verifies:\\s*(${REQ})`, "g");
// Directories never read: dependencies, build output, working notes, the brief
// templates and the agent configuration. Add this project's build output here.
const SKIP_DIRS = new Set([".git", "node_modules", "target", "dist", "build", ".venv", "venv", "__pycache__", ".mypy_cache", ".ruff_cache", "htmlcov", "legacy", ".scratch", "templates", ".claude"]);
// Files searched for `verifies:` citations. Add this project's languages here.
const CODE_EXT = /\.(rs|ts|tsx|js|jsx|mjs|cjs|py|go|java|kt|cs|rb|swift|php|c|cc|cpp|h)$/;
// Only citations inside test files count as verification.
const TEST_PATH = /(^|\/)(tests?|__tests__)\/|\.(test|spec)\.[a-z]+$|_test\.(rs|go|py)$|(^|\/)test_[^/]+\.py$|Tests?\.(cs|java|kt)$/;
const TYPES_WITH_IDS = new Set(["flow", "protocol"]);
const TYPES_BY_REVIEW = new Set(["product", "architecture"]);

const rel = (p) => relative(ROOT, p).split(sep).join("/");

function walk(dir, out = []) {
  for (const name of readdirSync(dir)) {
    if (SKIP_DIRS.has(name)) continue;
    const p = join(dir, name);
    if (statSync(p).isDirectory()) walk(p, out);
    else out.push(p);
  }
  return out;
}

function parseFrontMatter(text) {
  const m = text.match(/^---\r?\n([\s\S]*?)\r?\n---/);
  if (!m) return null;
  const fm = {};
  for (const line of m[1].split(/\r?\n/)) {
    const kv = line.match(/^([\w-]+):\s*(.*)$/);
    if (!kv) continue;
    let v = kv[2].trim();
    if (v.startsWith("[") && v.endsWith("]")) {
      v = v.slice(1, -1).split(",").map((s) => s.trim()).filter(Boolean);
    }
    fm[kv[1]] = v;
  }
  return fm;
}

const problems = [];

// ---- Briefs ---------------------------------------------------------------

const briefs = [];
for (const file of walk(BRIEFS_DIR)) {
  if (!file.endsWith(".md")) continue;
  const name = basename(file);
  if (name === "README.md" || name === "INBOX.md") continue;
  const text = readFileSync(file, "utf8");
  const fm = parseFrontMatter(text);
  if (!fm || !fm.id) {
    problems.push(`${rel(file)}: missing front matter or id`);
    continue;
  }
  if (!BRIEF_ID.test(fm.id)) problems.push(`${rel(file)}: id "${fm.id}" does not match the ID convention`);
  if (basename(file, ".md") !== fm.id) problems.push(`${rel(file)}: file name does not match id ${fm.id}`);

  const active = new Set();
  const retired = new Set();
  const seen = new Map();
  // A union merge keeps both sides of a rewritten bullet, so a bullet label
  // (bold, or a code span without its `{ ... }` parameters) repeated under one
  // section name and parent bullet is two versions of one rule. Fenced code is
  // not prose.
  let section = "";
  let parent = "";
  let fence = "";
  const labels = new Set();
  // A union merge can also keep a whole section twice, heading included.
  const sections = new Set();
  for (const line of text.split(/\r?\n/)) {
    // A fence closes only on its own marker, at least as long, with nothing after it.
    const f = /^\s*(`{3,}|~{3,})(.*)$/.exec(line);
    if (f && !fence && !(f[1][0] === "`" && f[2].includes("`"))) fence = f[1];
    else if (f && fence && f[1][0] === fence[0] && f[1].length >= fence.length && !f[2].trim()) fence = "";
    const fenced = fence !== "";
    if (!fenced && /^#{1,6}\s/.test(line)) {
      section = line.replace(/^#+\s*/, "").trim();
      if (/^##\s/.test(line)) {
        if (sections.has(section)) problems.push(`${fm.id}: the section "${section}" appears twice; a union merge kept both, keep one`);
        sections.add(section);
      }
    }
    if (!fenced && /^(#{1,6}|[-*])\s/.test(line)) parent = line;
    const b = !fenced && /^(\s*)[-*]\s+(\*\*.+?\*\*|`[^`]+`)/.exec(line);
    if (b && !new RegExp(REQ_ID.source).test(b[2])) {
      const label = b[2].replace(/^`(\S[^{]*?)\s*\{.*$/, "`$1`");
      if (!b[1]) parent = label;
      const key = [section, b[1] ? parent : "", label].join("\n");
      if (labels.has(key)) problems.push(`${fm.id}: ${label} appears twice under "${section}"`);
      labels.add(key);
    }
    const def = DEFINITION.exec(line);
    if (def && def[2].startsWith(fm.id + "-R")) {
      seen.set(def[2], (seen.get(def[2]) ?? 0) + 1);
      (def[1] ? retired : active).add(def[2]);
    }
  }
  // An unclosed fence would hide every bullet after it from the check above.
  if (fence) problems.push(`${fm.id}: a code fence (${fence}) is never closed`);
  for (const [id, n] of seen) if (n > 1) problems.push(`${fm.id}: requirement ${id} is defined ${n} times; when a union merge kept two wordings, a planning pass keeps the one the newest Changes line describes`);

  briefs.push({
    id: fm.id,
    type: fm.type ?? "?",
    title: fm.title ?? "",
    status: fm.status ?? "?",
    verifiedBy: fm["verified-by"] ?? "",
    references: Array.isArray(fm.references) ? fm.references : [],
    path: rel(file),
    active,
    retired,
  });
}
briefs.sort((a, b) => a.id.localeCompare(b.id));
const byId = new Map(briefs.map((b) => [b.id, b]));

for (const b of briefs) {
  for (const ref of b.references) {
    if (!byId.has(ref)) problems.push(`${b.id} references ${ref}, which does not exist`);
  }
  if (TYPES_BY_REVIEW.has(b.type) && b.verifiedBy !== "review") {
    problems.push(`${b.id}: ${b.type} briefs must declare verified-by: review`);
  }
}

// Reference cycles (depth-first search over the reference graph).
{
  const state = new Map();
  const stack = [];
  const visit = (id) => {
    if (state.get(id) === "done") return;
    if (state.get(id) === "active") {
      const cycle = stack.slice(stack.indexOf(id)).concat(id).join(" -> ");
      problems.push(`reference cycle: ${cycle}`);
      return;
    }
    state.set(id, "active");
    stack.push(id);
    for (const ref of byId.get(id)?.references ?? []) if (byId.has(ref)) visit(ref);
    stack.pop();
    state.set(id, "done");
  };
  for (const b of briefs) visit(b.id);
}

// ---- Citations from test files ---------------------------------------------

// A citation in a code file that is not a test file does not count; it is
// kept so that an unverified requirement can say where its citation sits.
const cited = new Map();
const citedElsewhere = new Map();
for (const file of walk(ROOT)) {
  if (!CODE_EXT.test(file)) continue;
  const r = rel(file);
  if (r.startsWith("docs/") || r.startsWith("scripts/")) continue;
  const into = TEST_PATH.test(r) ? cited : citedElsewhere;
  const text = readFileSync(file, "utf8");
  for (const m of text.matchAll(VERIFIES)) {
    if (!into.has(m[1])) into.set(m[1], []);
    if (!into.get(m[1]).includes(r)) into.get(m[1]).push(r);
  }
}
const misplaced = (id) => (citedElsewhere.has(id) ? ` (cited only in ${citedElsewhere.get(id).join(", ")}, which is not a test file)` : "");
const allActive = new Set(briefs.flatMap((b) => [...b.active]));
const allRetired = new Set(briefs.flatMap((b) => [...b.retired]));
for (const id of cited.keys()) {
  if (allRetired.has(id)) problems.push(`tests cite retired requirement ${id}`);
  else if (!allActive.has(id)) problems.push(`tests cite ${id}, which no brief defines`);
}

// ---- Inbox -----------------------------------------------------------------

let openInbox = 0;
try {
  const inbox = inboxEntries(readFileSync(INBOX, "utf8"));
  openInbox = inbox.open;
  for (const line of inbox.other) {
    problems.push(`docs/briefs/INBOX.md: "${line.trim().slice(0, 60)}" is not an open entry (\`- [ ] …\`), so the merge gate does not hold for it`);
  }
} catch {
  problems.push("docs/briefs/INBOX.md is missing");
}
// On a branch open entries are not a problem: they are how an implementing
// session reports a gap and carries on, so the check stays green. On main they
// are (`--inbox`), so a merge cannot leave one there unresolved.
if (INBOX_BLOCKS && openInbox > 0) problems.push(inboxHold(openInbox));

// ---- Vendored files ----------------------------------------------------------
// Each `.claude/skills/*.sha256` file pins third-party files we copied (after
// our adaptations) to a SHA-256 of their text with line endings normalised to
// LF, so a Windows checkout (CRLF) and CI (LF) agree. Any change to one of those
// files must update its line, which keeps updates deliberate and visible in
// review. VENDORED.sha256 covers what the project template ships and is
// replaced by its sync; a project pins its own copies in a file of another name.

const SKILLS_DIR = join(ROOT, ".claude", "skills");
const pinFiles = existsSync(SKILLS_DIR) ? readdirSync(SKILLS_DIR).filter((n) => n.endsWith(".sha256")).sort() : [];
for (const pinFile of pinFiles) {
  for (const entry of readFileSync(join(SKILLS_DIR, pinFile), "utf8").split(/\r?\n/)) {
    const m = entry.match(/^([0-9a-f]{64})\s+(\S.*)$/);
    if (!m) continue;
    const [, expected, rel] = m;
    const file = join(ROOT, rel);
    if (!existsSync(file)) {
      problems.push(`vendored file ${rel} is missing`);
      continue;
    }
    const text = readFileSync(file, "utf8").replace(/\r\n/g, "\n");
    const actual = createHash("sha256").update(text).digest("hex");
    if (actual !== expected) problems.push(`vendored file ${rel} changed without updating .claude/skills/${pinFile}`);
  }
}

// ---- ADR index -------------------------------------------------------------

const adrs = [];
for (const name of readdirSync(ADR_DIR)) {
  const m = name.match(/^(\d{4})-(.+)\.md$/);
  if (!m || m[1] === "0000") continue;
  const text = readFileSync(join(ADR_DIR, name), "utf8");
  const title = text.match(/^#\s+\d{4}:\s*(.+)$/m)?.[1]?.trim() ?? "(untitled)";
  const status = text.match(/^-\s*Status:\s*(.+)$/m)?.[1]?.trim() ?? "?";
  adrs.push({ num: m[1], file: name, title, status });
}
adrs.sort((a, b) => a.num.localeCompare(b.num));

{
  const readme = readFileSync(ADR_README, "utf8");
  const start = "<!-- adr-index:start -->";
  const end = "<!-- adr-index:end -->";
  const i = readme.indexOf(start);
  const j = readme.indexOf(end);
  if (i === -1 || j === -1) {
    problems.push("docs/adr/README.md lacks the adr-index markers");
  } else {
    const table = [
      "| # | Title | Status |",
      "|---|-------|--------|",
      ...adrs.map((a) => `| [${a.num}](${a.file}) | ${a.title} | ${a.status} |`),
    ].join("\n");
    const next = readme.slice(0, i + start.length) + "\n" + table + "\n" + readme.slice(j);
    if (next !== readme) writeFileSync(ADR_README, next);
  }
}

// ---- Manifest --------------------------------------------------------------

const lines = [];
lines.push("# Manifest");
lines.push("");
lines.push("Generated by `node scripts/manifest.mjs`. Do not edit; edit the briefs.");
lines.push("");
lines.push("| Brief | Type | Title | Status | Reqs | Verified | References |");
lines.push("|-------|------|-------|--------|-----:|----------|------------|");
for (const b of briefs) {
  let verified;
  if (b.verifiedBy === "review") verified = "review";
  else verified = String([...b.active].filter((id) => cited.has(id)).length);
  lines.push(
    `| [${b.id}](${b.path.replace(/^docs\//, "")}) | ${b.type} | ${b.title} | ${b.status} | ${b.active.size} | ${verified} | ${b.references.join(", ")} |`
  );
}
lines.push("");

const unverified = briefs
  .filter((b) => TYPES_WITH_IDS.has(b.type) && (b.status === "ready" || b.status === "built"))
  .flatMap((b) => [...b.active].filter((id) => !cited.has(id)));
lines.push("## Unverified requirements in ready or built flow and protocol briefs");
lines.push("");
lines.push(unverified.length ? unverified.map((id) => `- ${id}${misplaced(id)}`).join("\n") : "None.");
lines.push("");

lines.push("## Inbox");
lines.push("");
lines.push(openInbox ? `${openInbox} open entries in docs/briefs/INBOX.md; a planning pass closes them before the branch merges.` : "Empty.");
lines.push("");

lines.push("## Problems");
lines.push("");
lines.push(problems.length ? problems.map((p) => `- ${p}`).join("\n") : "None.");
lines.push("");

writeFileSync(OUT, lines.join("\n"));
console.log(
  `wrote docs/MANIFEST.md and the ADR index: ${briefs.length} briefs, ${allActive.size} requirements, ${cited.size} cited, ${adrs.length} ADRs, ${openInbox} inbox, ${problems.length} problems`
);
const uncited = REQUIRED.filter((id) => !cited.has(id));
if (uncited.length) console.error(`no test file says verifies: for ${uncited.map((id) => `${id}${misplaced(id)}`).join(", ")}`);
if ((CHECK && problems.length) || uncited.length) process.exit(1);
