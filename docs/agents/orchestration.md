# Orchestration

How the orchestration session runs the work: it starts sessions, runs planning passes, and keeps pull requests moving to merge. Read this when you are that session. Sessions that implement follow `docs/agents/merge-review.md` once their pull request is open.

## Start sessions

- **One session per independent piece of work,** each in its own git worktree, never in the orchestrator's checkout.
- **Choosing a model.** The owner: "Use Opus for complex problems and planning and Sonnet only for extremely well defined implementation work - do not let SOnnet change the harness or create new ADRs, all work by SOnnet needs to be reviewed by you first".
- **The brief names:**
  - the requirement IDs or the issue;
  - what `dev` already holds of the work;
  - any owner decision, quoted in the owner's words;
  - what done is: `just presub` and the manifest check pass, a pull request is open against `dev`, and the session drives it as `docs/agents/merge-review.md` says.

  Leave out the rules the session already reads in `CLAUDE.md` and `docs/agents/`.
- **Base a session on `dev`.** If a session needs work that hasn't merged yet, start it once that work merges, or tell it which branch to merge.
- **A session that is idle with no pull request an hour after its turn ended has stalled.** Read its worktree's diff, then resume it or take the work over.

## Keep pull requests moving

- **Each session drives its own pull request through Docket.** Forward nothing to it while it is polling: a message queues behind its turn.
- **A session whose turn ended before its review posted is not polling.** Send it every finding of the round in one message, and tell it to drive the pull request as `docs/agents/merge-review.md` says.
- **To see where a pull request stands, ask Docket:** `curl -sS http://127.0.0.1:4477/repos/KPandaK/metaeditor_safetensors/pulls/<n>`. Never poll GitHub for it.
- **Never push to a branch whose session is polling.** Tell the session what to merge or change instead. A push you make lands as a head it didn't expect, and it may cancel a running review.
- **A pull request that stacks on another:**
  - When the lower one changes, the upper one's session merges it in.
  - When the lower one merges, the upper one's session merges `dev`.
- **Relay to the owner only what is the owner's:**
  - a call `CLAUDE.md` (Decide the details) makes theirs;
  - a pull request labeled `needs-owner`, which touches an owner-only path and is merged by the owner;
  - Docket not running.

  Settle everything else yourself. When a defect keeps coming back, have the `assumption-checker` read the code for its cause before you name the cause to anyone.

## Planning passes

Run a pass at once, in a planning session or yourself with the planning role, when:
- a session writes an inbox line;
- a review finding needs a brief change;
- the owner overrules a brief.

A pass for an open pull request is a commit on that pull request's branch:
1. Work in a detached worktree: `git worktree add --detach <scratch path> origin/<branch>`, then `node scripts/role.mjs planning` inside it.
2. Settle each entry as `CLAUDE.md` (Decide the details) says, and record each call in the brief's Changes line.
3. Delete the resolved inbox lines.
4. Run `node scripts/manifest.mjs --check`, commit, and push.
5. Tell the implementing session which requirement IDs were added or retired, so it pulls before its next push.

A brief change that no open pull request carries goes in its own planning pull request from `dev`.

## After a merge

- **Report to the owner in a few lines:** the calls its **Calls** marks `(may overrule)`, and how many others it made.
- **Archive the session,** unless its next task builds on the same code.
- **Delete merged branches** whose sessions are archived.
