---
name: session-summary
description: Write a retro of the current session to .ai-sessions/retro/ when you ask for one
model: sonnet
---

# Session Summary Command

Write a retro of this session, and nothing else.
No commit step, no goal loop, and no other skill runs this command; it runs only when the user asks for it.
The retro is gitignored, so it stays on this machine.

## Step 1: Load the Format Reference and Setup

Read the canonical format reference at `${CLAUDE_PLUGIN_ROOT}/references/session-management.md`, and follow its "## Retro Files" section for the directory, the naming convention, the template, and the Goal Context rule.
Treat that file as the single source of truth; do not restate or reinterpret its rules in this command.

Create the directory, and generate the timestamp with this exact command:

```bash
mkdir -p .ai-sessions/retro
date +%Y%m%d-%H%M
```

When `.gitignore` has no line `.ai-sessions/retro/`, add it and tell the user you did.

## Step 2: Write the Retro

Create `.ai-sessions/retro/session-{timestamp}-{slug}.md` from the template in the reference.
If the session has no clear single focus, use `mixed-work` as the slug.

Populate every section from this conversation:

- Header metadata (date, duration, conversation turns, estimated cost, model)
- Goal Context, only when a `/goal` ran in this session, per the reference's rule; omit the section otherwise
- Key actions taken
- Prompt inventory (a table of user prompts, actions, and outcomes)
- Efficiency insights, process improvements, observations

When the session introduced a defect it has not fixed, name it under Key Actions as unfinished work, with a line suggesting it be fixed before the commit.
Never write it as a follow-up.

## Step 3: Offer a Lesson

When the session taught something that would change later work, propose the edit per "### Keeping a Lesson" in the reference, naming the file and the edit.
Make the edit only on a yes.
Say nothing about lessons when the session taught none.

## Step 4: Confirm

Display the path to the retro, and ask the user if they want to adjust anything.
