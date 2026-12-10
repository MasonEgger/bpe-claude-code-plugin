# Context-Check Hook

A `PostToolUse` command hook, matcher `Agent|SendMessage`, that tells the `/bpe:goal` orchestrator how full its own context window is.
The hook body is `hooks/context-check.py`; this file documents its behavior.
The registered configuration lives in `hooks/hooks.json`, next to the profile-check registration.
Claude Code auto-discovers that path, so `.claude-plugin/plugin.json` has no `hooks` field; naming the file there would register it twice.
The command runs the script via `${CLAUDE_PLUGIN_ROOT}`.
The orchestrator playbook (`references/validator-protocol.md`, `### Checkpoint`) acts on the reading.

## What It Reports

After every `Agent` or `SendMessage` tool call the script injects one line as `additionalContext`:

```text
Context: 19% of 1000000
```

Reading it:

1. The hook input carries `transcript_path`, the parent session's JSONL transcript.
   The other common fields (`tool_name`, `tool_input`, `tool_result`) are ignored.
2. The script finds the last entry with `type == "assistant"` and a `message.usage` object, skipping entries marked `isSidechain` so a subagent's usage never stands in for the parent's.
3. It sums `input_tokens`, `cache_read_input_tokens`, and `cache_creation_input_tokens` from that usage.
   Output tokens are not part of the next request's input, so they are left out.
4. The window is always 1,000,000.
   The transcript records the model id and the token usage but not the window size, so the script cannot read the real limit.
   A session on a model with a smaller window gets a low reading and no checkpoint; it fails at its own limit, and the playbook's interruption check recovers the batch.
5. NN is the sum over the window, as a rounded integer percent.

The output shape is `{"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": "..."}}`, the shape the hook-development skill documents for context injection.

## When It Fires

The matcher is `Agent|SendMessage`.
`Agent` carries the cold implement, validator, and fallback dispatches.
`SendMessage` carries the warm fix and finalize continuations, which is where the 90 percent check after a finalize reads its line.
`PostToolUse` fires when the tool call returns its result.
In the 0.7.6 loop eval (Claude Code 2.1.341, headless `claude -p`, 27 dispatches), every `Agent` call returned its report as the tool result, so the hook fired after the report came back.
Every `SendMessage` call returned a launch acknowledgment at once, so the hook fired at launch; the report arrived seconds later as a task notification, and no hook fired then.
The reading comes from the last parent assistant entry written to the transcript when the hook runs: the request that issued the call, or, when that entry is not yet written, the API response before it.
Either way it excludes the report the call produced and trails by at most that report and one API response; it never trailed a further dispatch.
The 5-point gap between the two checkpoint thresholds (90 after a finalize, 95 after any dispatch) absorbs that lag.
An interactive session can return an `Agent` call as a launch acknowledgment too, with the report arriving later; the hook then fires at launch, as it does for `SendMessage`.
That case was not measured in the eval.

## Fail-Open Contract

The script always exits 0 and never blocks the tool call.
A missing hook field, a missing or unreadable transcript, malformed JSON, a transcript with no assistant usage entry, or any other exception produces no output.
The script defers annotation evaluation (`from __future__ import annotations`) so it also imports on Python 3.9; the contract holds there too.
The playbook reads no output as no reading, and no reading means no checkpoint.

## Testing

Hooks load at session start; editing this hook, its script, or `hooks/hooks.json` requires restarting Claude Code before the change takes effect.

Static checks, no session reload needed (write the synthetic transcript to a scratch file; do not point the script at a real transcript):

```bash
# Last assistant entry: 10,000 input + 150,000 cache_read + 30,000 cache_creation,
# any requestedModel: expect "Context: 19% of 1000000".
echo '{"transcript_path":"<scratch-file>","tool_name":"Agent"}' | python3 bpe/hooks/context-check.py

# Missing transcript: expect no output, exit 0.
echo '{"transcript_path":"/nonexistent"}' | python3 bpe/hooks/context-check.py; echo "exit=$?"
```

Also run `claude plugin validate ./bpe` and confirm exit 0, and inspect loaded hooks in-session with `/hooks`.
