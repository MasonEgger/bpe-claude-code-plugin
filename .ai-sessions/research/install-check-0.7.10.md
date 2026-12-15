# Live Hook Checks, 0.7.10

**Date**: 2026-12-14
**Branch**: `release-0.7.10` at `9a38392`
**Setup**: a scratch plugins directory holding a copy of `bpe/` at `cache/bpe/bpe/0.7.10/`, a `known_marketplaces.json` pointing at a scratch checkout whose `plugin.json` reads 0.7.11, and a scratch git repo holding this repo's `spec.md` and `.ai-sessions/decisions.md`.
Both sessions ran headless (`claude -p --model sonnet --plugin-dir <the scratch copy>`), with the installed `bpe@bpe` disabled in the scratch repo's local settings.

## The SessionStart Warning

The spec assumed that a `SessionStart` command hook reaches the model through `hookSpecificOutput.additionalContext` and shows the user a line through `systemMessage`, both in one JSON object on stdout.

Run directly with a `SessionStart` event on stdin, `install-check.py` printed that object and exited 0:
the line names 0.7.10 and 0.7.11 and the command `claude plugin update bpe@bpe`, and the context adds that a rule quoted from the installed copy may be out of date.

In the live session the model was asked, with no tools, whether anything at the start of the session told it about the plugin's version.
It quoted the context line word for word and said it arrived as SessionStart hook additional context.
So the model half of the assumption holds.

The session's event stream recorded the hook's response for `SessionStart:startup`, with the `systemMessage` in its output.
A headless session shows no screen, so the user's line was confirmed only as far as the harness receiving it; it was not seen displayed.

## A Spec Put in Place Through Bash

This covers the open half of the `artifact-check` Known gap in spec.md.
A spec with only `## Invariants` and `## Roadmap / phase log` was copied over the scratch repo's `spec.md` with one Bash `cp`, and no Write or Edit call.

The Stop hook held the end of the turn once and handed the model the failure lines ("Artifact check found hard failures:" and one `spec-section-missing` line per absent section).
The model quoted them, said it was leaving the file as it was, and its second stop went through: the session ended with exit 0.

## Not Covered

- The warning's line as a user sees it in an interactive session.
- The hook inside a `/bpe:goal` run: the loop eval's scratch repos hold no `spec.md`, so the hook is silent there by design.
