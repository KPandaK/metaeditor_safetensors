// The shell Claude Code runs a hook's command with, for the tests that run a
// hook the way the settings file does. On Windows that is Git for Windows'
// bash. A bare `bash` does not always name it there: when the WSL launcher
// comes first on PATH (it does in PowerShell), `bash` starts a Linux shell
// that has no node, and the hook exits 127 instead of running.

import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { join } from "node:path";

export function hookShell() {
  if (process.platform !== "win32") return "bash";
  const named = process.env.CLAUDE_CODE_GIT_BASH_PATH;
  if (named && existsSync(named)) return named;
  // `git --exec-path` is <Git>/mingw64/libexec/git-core; bash is <Git>/bin/bash.exe.
  const execPath = spawnSync("git", ["--exec-path"], { encoding: "utf8" }).stdout?.trim();
  const bash = execPath ? join(execPath, "..", "..", "..", "bin", "bash.exe") : "";
  return bash && existsSync(bash) ? bash : "bash";
}
