# Drive a pull request through the merge review

The session that opens a pull request into `dev` drives it until it merges. Follow this from the moment the pull request is open until a row or a bullet below says to stop. Do not end your turn while the pull request waits on Docket. Nobody else is watching it.

Docket runs on the owner's machine. Once a head's CI passes, it reviews that head with the reviewers `.claude/review.json` names, against the `REVIEW.md` rubric, both read from `dev`. It posts the findings as a review on the pull request and merges a clean head. A pull request into `main` is a release and waits on the owner.

## Ask Docket for the state

Ask Docket, never GitHub, and give the Bash call a 10-minute timeout:

```bash
curl -sS --max-time 600 "http://127.0.0.1:4477/repos/KPandaK/metaeditor_safetensors/pulls/<n>?head=<sha of your last push>&wait=540"
```

Docket holds the request until your head reaches a state in the table below, or for 9 minutes, and answers with the state as JSON.
- **Act only on an answer whose `head` starts with your sha.** An answer that carries a `note` still describes your previous head.
- **Two answers in a row with a `note`:** run `git fetch` and compare. If `origin/<branch>` is not the commit you pushed, someone else pushed to your branch, usually a planning pass or a merge of `dev`. Run `git pull --no-rebase` and ask again with the new head.
- **Any other answer, including a 404 for a pull request Docket has not synced yet:** ask again.
- **A 400** means the URL is wrong: report that and stop.
- **curl cannot connect:** Docket is not running. Report that and stop. Never guess the state from GitHub.

| State | Do |
| --- | --- |
| `ci-failed` | Fix the checks it lists and push. If the only failure is in setup (installing packages, a runner fault) or in a test your change does not reach, and it passes here, rerun the failed jobs once: `gh run list --branch <branch>` gives the run id, then `gh run rerun <id> --failed`. If it fails again, report and stop. |
| `conflicts` | Run `git merge origin/dev`, resolve the conflicts, run `just presub` and the manifest check, then push. |
| `findings` | Fix them as Fixing findings below says, push, and ask again. |
| `waits-on-owner` | If the `reason` is spent review rounds, treat it as `findings` (see Fixing findings). Otherwise, report the `reason` and stop. |
| `waits-on-planning` | Send one `SendMessage` to the session that started you, with the pull request, the `reason`, and your inbox lines verbatim. It runs the planning pass. Then report and stop. |
| `merging` | Ask again. Docket may merge `dev` into your branch on GitHub first, so pull before you push again. |
| `merged` | Done: report it. |
| `no-checks` for more than a few minutes | Nothing will run the checks. Find out why, or report and stop. |
| `error` twice in a row on the same head | Report the `reason` and stop. |

## Fixing findings

- **Fix every high and medium finding.** Make the smallest change that removes the defect, with a test that fails without the fix: confirm it fails with the fix reverted. A fix that no test reaches costs a round. Then look for the same defect in the change and its neighbours, and fix every copy in the same push.
- **Low findings:** fix them when it's trivial, and list the rest as follow-ups in the pull request. A finding the review marks as a follow-up takes no round.
- **When a round finds a defect in the last round's fix,** stop patching. List every state, and every event that can arrive in it, as a table in `.scratch/plan.md`. Test each row, then rebuild the fix from the table.
- **A finding that needs a brief change, or a planning-only path:** this needs a planning pass. Fix and push the round's other findings first, then message the session that started you as the `waits-on-planning` row says. Never spend a round on it yourself.
- **A fix that needs a new mechanism,** such as a background runner, a cache or a state machine, is its own pull request unless this one is unsafe to merge without it. A reshape the review names that is larger than this change becomes a follow-up issue.
- **After the review rounds run out:** keep fixing while each round finds new defects you can fix inside this pull request. Stop and report when a finding needs a call `CLAUDE.md` (Decide the details) makes the owner's, or when a round finds again a defect you already fixed. Merging with a blocking finding open is the owner's call.

## Pushing

- **Never force-push.** A re-review reads the commits since the last reviewed head. Bring `dev` in with `git merge origin/dev`.
- **Push nothing while your head is `queued` or `reviewing`.** A new head cancels the running review. Hold the commit, and push it with the round's fixes.
- **To start a fresh round with nothing of yours to push,** for example after a brief changed under you, push an empty commit: `git commit --allow-empty`.
