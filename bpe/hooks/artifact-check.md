# Artifact-Check Hook

A command hook that runs `scripts/check-artifacts.py` on the BPE artifacts at a repo root and reports hard failures to the model while it can still fix them.
The hook body is `hooks/artifact-check.py`; this file documents its behavior.
The hook holds no rule of its own.
Every rule comes from the checker, which the hook runs with `--hard-only` so warnings never reach the model.
The spec check includes the decision rules (`decision-uncited`, `decision-unknown`, `decisions-format`) when the repo has an `.ai-sessions/decisions.md`.

## When It Acts

The hook acts only when the repo root holds a 0.7-layout `spec.md`: one with `## Invariants` or `## Roadmap / phase log` as an H2 heading outside a code fence.
A spec that carries the legacy line (`<!-- bpe-spec: legacy -->`) still counts, since the layout probe reads headings and nothing else.
The probe holds no fence or heading rule of its own: it loads `scripts/check-artifacts.py` by path and reuses that script's `outside_fences` and `LAYOUT_HEADINGS`, so the hook and the checker agree on what is 0.7 layout.
When the checker script is missing or fails to load, the hook is silent.
The repo root comes from `git rev-parse --show-toplevel` run in the hook's `cwd`.
A directory outside a git work tree, a repo with no spec, and a pre-0.7 spec all get no output.

It checks three files, all at the repo root: `spec.md`, `plan.md`, and `todo.md`.
A `plan.md` under `.ai-sessions/`, a spec under `tests/fixtures/`, and any file outside the repo are never checked.

## Fail Open

When the hook cannot run its check it prints nothing and exits 0.
That covers input that is not JSON, a missing `cwd` or `tool_input`, an unknown event, a missing git or checker script, a checker that crashes, a timeout, and any other exception.
A python3 too old to run the checker is one of these cases: on 3.9 the checker crashes, so the hook stays silent and exits 0; 3.11 is the supported floor.
The hook never changes a file and never denies a write; no `PreToolUse` hook is registered.

## PostToolUse

Registered on the matcher `Write|Edit`.
After a write to a root artifact the hook runs the checker on that file.
A write to `plan.md` also checks `todo.md` when it exists, because a plan edit is what breaks the todo.
A relative `file_path` resolves against `cwd`, and a path through a symlinked directory resolves to the root artifact.
Only the directory is resolved, so a root artifact that is itself a symlink is still checked.

On a hard failure the hook exits 2 and writes the failure lines to stderr, ending with one line that says to fix them before the turn ends.
Claude Code feeds that stderr back to the model.
With no hard failure, or only warnings, the hook is silent.

## Stop

Registered with no matcher.
At the end of a turn the hook reads `git status --porcelain -- spec.md plan.md todo.md` at the root and checks the artifacts that differ from HEAD: modified, staged, added, or untracked.
This catches a file that changed without a `Write` or `Edit` call, such as a `cp` from Bash.
A changed `plan.md` brings `todo.md` along when it exists, as a write to `plan.md` does.
A failing artifact that is committed and unchanged is left alone.

The first stop with a hard failure exits 2, writes the failure lines to stderr, and tells the model to fix them or tell the user which failure stands and why.
That blocks the stop once.
The next stop arrives with `stop_hook_active` true, and the hook then lets the turn end: it exits 0 and prints one JSON object on stdout whose `systemMessage` has one line per file that still fails, as `<file>: <rule>, <rule>`.

## Registration

`hooks/hooks.json` registers `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/artifact-check.py"` twice, each with `timeout` 10: once under `PostToolUse` with the matcher `Write|Edit`, once under `Stop`.
The git calls and the checker subprocess run under one 8 second deadline, under the hook's 10; the in-process load of the checker for the layout probe is not timed.
When the deadline runs out, the hook is silent.
