---
name: init
description: Fixes what /bpe:goal pre-flight refuses on, each write behind a confirmation.
allowed-tools: AskUserQuestion, Read, Write, Edit, Bash(git:*), Bash(test:*), Bash(grep:*), Bash(ls:*), Bash(mkdir:*), Bash(mktemp:*), Bash(cp:*), Bash(python3:*), Bash(diff:*), Bash(mv:*)
model: sonnet
disable-model-invocation: true
---

# Init Command

Prepares a repo for the `/bpe:goal` pre-flight.
It fixes what the pre-flight refuses on.
Every write waits for the user's yes, and a re-run edits what exists instead of overwriting it.

This is `/bpe:init`, not the built-in `/init`, which writes a project CLAUDE.md.
The namespace tells them apart.

## Step 1: Read the Current State

Run these and report the results in user-facing text before asking anything:

```bash
git rev-parse --show-toplevel
grep -nE '^(commit-msg\.md|goal\.md)$' .gitignore
test -d .ai-sessions && echo ".ai-sessions: yes" || echo ".ai-sessions: NO"
test -f spec.md && echo "spec: yes" || echo "spec: NO"
```

Then read spec.md's `## Available tooling` section when spec.md exists, for an existing `**Verification command:**`.

## Step 2: Repo Pre-Flight

Offer each missing piece in turn, one AskUserQuestion per piece, and make no change on a no.
These are the pieces the `/bpe:goal` pre-flight refuses on (items 1, 2, and 4), plus `.ai-sessions/`, which holds the notes file, decisions, and research:

1. `commit-msg.md` is not in `.gitignore`: offer to append the line.
2. `goal.md` is not in `.gitignore`: offer to append the line.
3. `.ai-sessions/` does not exist: offer `mkdir -p .ai-sessions`.
4. Verification command.
   When spec.md's `## Available tooling` section already holds a `**Verification command:**` line, that is the resolved command: report it, ask nothing, and write nothing.
   Otherwise autodetect as `/bpe:goal` does, by manifest file: `pyproject.toml` means `pytest -q`, `package.json` means `npm test --silent`, `Cargo.toml` means `cargo test --quiet`, `go.mod` means `go test ./...`.
   With no line and no manifest match, ask the user for the exact command.
   Report what resolved.
   `/bpe:init` does not offer `**Quick command:**` or `**Full command paths:**`; `/bpe:brainstorm` and `/bpe:retrofit` do.
   When spec.md exists and its `## Available tooling` section has no `**Verification command:**` line, offer to record the resolved command there, in the format `${CLAUDE_PLUGIN_ROOT}/references/session-management.md` defines.
   Leave an existing line alone.
   Run the checker on the existing spec.md first; when it already fails the checker (exit 1), stop with the checker's lines and name `/bpe:retrofit --resync`, because init does not repair a failure that was there before it ran.
   Never edit spec.md in place: copy it to `<scratch-dir>/spec.md` (a `mktemp -d` directory outside the repo), add the line there, run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/check-artifacts.py <scratch-dir>/spec.md --decisions .ai-sessions/decisions.md` and fix any hard failure your line caused, and move it into place as "Writing spec.md" in `${CLAUDE_PLUGIN_ROOT}/references/session-management.md` says.
   When that asked and got a no, leave spec.md as it is and say the command was not recorded.
   With no spec.md, report the resolved command and write nothing.

Append to `.gitignore` with Edit, preserving existing lines, and create the file only on a yes.
Report each change made and each one declined.

## Hard Rules

- Never edit a skill or agent frontmatter.
- Never switch the session model and never edit `settings.json` or `settings.local.json`.
- Never commit, stage, or push anything.
- Every write (`.gitignore`, `.ai-sessions/`, spec.md) waits for the user's yes.
- A change to spec.md goes through a scratch copy, `check-artifacts.py`, and a shown diff; write scratch files only under a `mktemp` path outside the repo.

For which model to pick, see `${CLAUDE_PLUGIN_ROOT}/references/model-tiers.md`.
