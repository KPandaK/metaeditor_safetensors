#!/usr/bin/env node
// Claude Code PreToolUse hook: blocks edits to planning-only paths (docs/briefs/,
// docs/adr/, docs/agents/briefs.md (the rules for briefs), docs/GLOSSARY.md, CLAUDE.md, REVIEW.md, .claude/skills/, .claude/agents/, .claude/settings.json, .claude/review.json,
// scripts/hooks/) unless the session has declared the planning role, either with AGENT_ROLE=planning
// in the environment or by running `node scripts/role.mjs planning` in the checkout,
// which writes the uncommitted file .claude/role.local there. The role is read from
// the checkout (worktree) that holds the file being edited, so each worktree, and
// so each branch, declares its own. The inbox is always writable so
// implementing sessions can record findings.
//
// Exit 0 allows the tool call. Exit 2 blocks it and feeds stderr back to the agent.
// This is a guardrail against habit, not a security boundary.

import { existsSync, readFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = join(fileURLToPath(import.meta.url), "..", "..", "..");

let input = "";
try {
  input = readFileSync(0, "utf8");
} catch {
  process.exit(0);
}

let payload;
try {
  payload = JSON.parse(input);
} catch {
  process.exit(0);
}

const rawTarget = String(
  payload?.tool_input?.file_path ?? payload?.tool_input?.notebook_path ?? payload?.tool_input?.path ?? ""
);
const target = rawTarget.replace(/\\/g, "/").toLowerCase();

if (!target) process.exit(0);

// Planning-only paths: the specification and its rules, the decisions, the
// vocabulary, the agent instructions, the review rubric and config, and this guard itself.
const guarded =
  /(^|\/)docs\/(briefs|adr)\//.test(target) ||
  /(^|\/)docs\/agents\/briefs\.md$/.test(target) ||
  /(^|\/)docs\/glossary\.md$/.test(target) ||
  /(^|\/)(claude|review)\.md$/.test(target) ||
  /(^|\/)\.claude\/(skills\/|agents\/|settings\.json$|review\.json$)/.test(target) ||
  /(^|\/)scripts\/hooks\//.test(target);
// Always writable: the inbox, where implementing sessions record findings.
const inbox = /(^|\/)docs\/briefs\/inbox\.md$/.test(target);

// The checkout that holds the edited file: the nearest folder above it with a
// .git entry (a folder in a clone, a file in a worktree). Falls back to the
// checkout this hook runs from.
function checkoutOf(file) {
  let dir = dirname(resolve(String(payload?.cwd ?? process.cwd()), file));
  for (;;) {
    if (existsSync(join(dir, ".git"))) return dir;
    const up = dirname(dir);
    if (up === dir) return ROOT;
    dir = up;
  }
}

function role() {
  if (process.env.AGENT_ROLE) return process.env.AGENT_ROLE;
  const file = join(checkoutOf(rawTarget), ".claude", "role.local");
  if (existsSync(file)) return readFileSync(file, "utf8").trim();
  return "implementing";
}

if (guarded && !inbox && role() !== "planning") {
  process.stderr.write(
    "Blocked: briefs and docs/agents/briefs.md, ADRs, the glossary, CLAUDE.md, REVIEW.md, .claude/skills, .claude/agents, .claude/settings.json, .claude/review.json and scripts/hooks " +
      "are edited only in planning sessions. Record what should change as one line in docs/briefs/INBOX.md and continue.\n"
  );
  process.exit(2);
}

process.exit(0);
