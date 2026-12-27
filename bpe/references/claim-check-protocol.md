# Claim Check Protocol

The contract between the skills that check claims and `bpe:claim-checker`.
It is also the contract for `bpe:code-reader`, which `/bpe:plan` dispatches before it drafts.
`/bpe:plan`, merge-mode `/bpe:brainstorm`, and `/bpe:plan --archive` dispatch the checker; `/bpe:retrofit --resync` uses only "## Comparing a Goals Entry Against the Code".
The findings schema stays in `validator-protocol.md` ("## Findings schema (canonical)"); this file says only how the claim checker fills it.

## Roles

1. `/bpe:plan`, merge-mode `/bpe:brainstorm`, and `/bpe:plan --archive` dispatch `bpe:claim-checker` cold and act on its block.
2. `bpe:claim-checker` reads the draft or the spec, runs probes, and returns one findings block.
   It never edits a file, never commits, and never dispatches an agent.
3. `bpe:code-reader` reads the code a plan section touches and writes an evidence file.
   It never edits a repo file, never commits, and never dispatches an agent.
4. `/bpe:retrofit --resync` dispatches no checker.
   It does the comparison itself, in its own session, by the rule under "## Comparing a Goals Entry Against the Code".

## What a Claim Is

A claim is a sentence that states how existing code behaves, that something exists (a path, a function, a flag, a heading), or what a change leaves untouched.
"Code" means any file in the repo that an agent or a program acts on, prose included.
A claim about code that an earlier step of the same plan creates is checked against that step's text.

A plan has three kinds of error:

- A false claim about existing code.
- A change that reaches files the step does not name.
- An instruction that breaks a rule of the section it edits.

## Evidence

A plan step cites the code it states facts about.
A sentence in a plan step that states how existing code behaves carries the `path:line` its quote came from.
A claim that says "only", "every", "the one", "no other", or "nowhere" carries the command that proves it and its hit count.
A claim with no quote behind it is not written as fact: it becomes the step's `Check first:` sub-step, or it is left out.
CLAUDE.md, the spec, a list of names, and a read from earlier in the session are not evidence.
A cited line number is where the code was when the plan was written; the symbol name stays the executor's handle, because an earlier step may move the line.
A `Check first:` sub-step is numbered `0.` and sits above sub-step 1, with the text the plan skill gives.

## Dispatch Fields

The prompt carries these fields and nothing else.
It holds none of the drafter's reasoning.

- `Mode:` is `plan` or `spec`.
- `Draft:` is the absolute path of the draft plan.md (mode plan).
- `Spec:` is the absolute path of spec.md (mode spec).
- `Entries:` is a comma-separated list of Goals entry headings (mode spec).
- `Bullets:` is the quoted Invariants and Rules Every Feature Follows bullets to check, or `none` (mode spec).
- `Docs:` is a comma-separated list of CLAUDE.md paths, or `none` (mode spec, the archive check only).
- `Iteration:` is 1, or 2 or 3 for a confirm pass.
- `Rewritten steps:` lists each rewritten step as "<section heading> / Step N" (confirm pass only).
- `Previous findings:` is the validated block of the pass before (confirm pass only): in full on a cold dispatch, and on a SendMessage confirm it may read `your iteration N block`.

A confirm pass exists only in mode plan.

## The Code Reader

`/bpe:plan` dispatches one `bpe:code-reader` per plan section, cold, before it drafts.
The prompt carries these fields and nothing else:

- `Section:` is the plan section's heading.
- `Scope:` is the `Planned` sentences or the spec text the section builds, verbatim.
- `Evidence file:` is an absolute path in a scratch directory outside the repo.
- `Need:` is what to quote (a follow-up only).

Procedure:

- Find the code the scope touches: the functions, sections, and files it changes or leans on, their callers, and their tests.
- Quote the lines that decide how each one behaves.
- For each "only" or "every" the scope implies, run the search and record the command and its hit count.
- For each name or path the section will create, run the search that shows nothing holds it today.

The reader gives a quote and never a summary.
Every line in the file is a quoted line with its `path:line`, a command with its output count and first lines, or a heading.

The evidence file is Markdown with four headings in this order:

- "## Quotes", grouped under `### <symbol or topic>`, one `path:line` and quoted line per bullet.
- "## Commands".
- "## Absent".
- "## CLAUDE.md", which lists each sentence of a CLAUDE.md in the repo (the root file or one in a subdirectory) that a quote contradicts, with the `CLAUDE.md` line and the `path:line` that contradicts it, or `none`.

The reader writes the file through Bash (a heredoc), because it has no Write or Edit tool; on a follow-up it appends.
The evidence file, and any file a probe needs in the reader's own probes directory, are the only files it writes, both outside the repo.
The report is two lines, `Evidence: <path>` and `Quotes: <count>`, and nothing else.
Probes follow "## Probes" as for the checker, with no network.

What the plan skill does: it runs `goal-state.py tree` once before the group of reader dispatches and once after it, and handles a differing id or a non-zero exit as "## What the Dispatching Skill Does" item 1 says.
A reader whose evidence file is missing or empty is dispatched again once, cold, and a second failure stops the skill with nothing written.
A follow-up goes to the same agent with SendMessage and falls back to a cold dispatch with the same fields.
The skill runs `goal-state.py tree` before and after each follow-up, SendMessage or cold, and handles a differing id as item 1 of "## What the Dispatching Skill Does" says.

## Plan Mode

Read the draft.
List every claim each step makes, and verify each one with a read, a grep, or a command in a scratch copy.
Report each false claim, and each claim that could not be verified.

For a claim that carries a `path:line`, open the cited line first, and report a `claim.false` when the code there does not show what the claim says, with the cited line as `file` and `line`.
For a claim that carries a command, run that command, compare the count, and then run a search of your own, because the drafter's pattern can miss what the drafter missed.
A claim with no citation is searched for like any other and is never reported as `claim.unverified` for lacking one.

For a step that changes a contract, grep the old wording across the repo.
Report each file that holds it and that the step does not name.

For a step that edits a section, read that section for rules it states about itself.
Report an instruction that breaks one.

A confirm pass (iteration 2 or 3) checks every claim in the steps `Rewritten steps:` names, and nothing else.

## Spec Mode

Read the named entries and bullets in the spec.
Compare each sentence by "## Comparing a Goals Entry Against the Code".
Report each mismatch, and each sentence that could not be verified.
For each file `Docs:` names, compare each paragraph that names a file the branch changed, or a directory above one, against the code, and report a sentence the code contradicts.

## Comparing a Goals Entry Against the Code

This section is the one statement of the comparison.

Compare an entry against the code, the docs, and the changelog at the depth "Goals Section (spec.md)" in `session-management.md` states: the entry's surface, contract, options, and decided rules.
Compare each `Planned (ITEM):` sentence against whether the code has since built it.
A built one is a mismatch, and the sentence loses its prefix.
Compare each `Known gap:` against whether the gap is still open.
A closed one is a mismatch.
An Invariants bullet or a Rules Every Feature Follows bullet is compared the same way, as a rule the code must hold.

## Rules and Severity

| Rule | Severity | Meaning |
|---|---|---|
| `claim.false` | `block` | Existing code does not behave as the step says. |
| `claim.unnamed-file` | `block` | A file holds wording the step changes and the step does not name it. One finding per file. |
| `claim.section-rule` | `block` | The step breaks a rule stated in the section it edits. |
| `claim.entry-drift` | `block` | A spec sentence does not match the code (mode spec only). |
| `claim.doc-drift` | `block` | A CLAUDE.md sentence does not match the code (mode spec, with `Docs:`). |
| `claim.unverified` | `info` | The claim needs something the checker cannot reach (a live model, the network, a credential). The message says what. |

Each `block` carries `command`, `expect`, and `observed` evidence.
An `info` carries owner_reason `environment`.
The validators' "## Severity guidance" does not grade a claim checker's findings.
The claim checker emits no `warn`.

## Report

The report is the findings block of `validator-protocol.md` "## Findings schema (canonical)", with no schema change.

- `validator` is `bpe:claim-checker`.
- `iter` is the `Iteration:` value.
- The block needs no `tree` or `batch`.
- `file` and `line` point at the code that disproves the claim.
  For `claim.unnamed-file`, that is the unnamed file and the line that holds the old wording.
  For `claim.section-rule`, it is the line of the rule.
- For `claim.unverified`, `file` is the repo file the claim concerns, or `plan.md` or `spec.md` when it names none.
- `message` starts with the step ("<section heading>, Step N:") or the entry heading, and stays under 240 characters.
- `suggested_fix` states what the code does, so the drafter can rewrite the sentence.
- The verdict is `block` when any finding is a block, and `clean` otherwise.

The checker runs `validate-findings.py` with no `--batch` before it returns.

A block:

```findings
{
  "validator": "bpe:claim-checker",
  "verdict": "block",
  "iter": 1,
  "findings": [
    {
      "severity": "block",
      "file": "tally/__main__.py",
      "line": 7,
      "rule": "claim.false",
      "message": "Section 1, Step 2: __main__.py passes main()'s return value to SystemExit, so the exit code is kept",
      "evidence": {
        "command": "grep -n 'SystemExit' tally/__main__.py",
        "expect": "no SystemExit call",
        "observed": "7:    raise SystemExit(main())"
      },
      "suggested_fix": "State that __main__.py already exits with the return value of main()"
    },
    {
      "severity": "info",
      "owner_reason": "environment",
      "file": "plan.md",
      "rule": "claim.unverified",
      "message": "Section 2, Step 1: the claim that the live model returns a fenced block needs a live model"
    }
  ]
}
```

A clean block:

```findings
{
  "validator": "bpe:claim-checker",
  "verdict": "clean",
  "iter": 2,
  "findings": [
    {
      "severity": "info",
      "owner_reason": "environment",
      "file": "plan.md",
      "rule": "claim.unverified",
      "message": "Section 2, Step 1: the claim that the live model returns a fenced block needs a live model"
    }
  ]
}
```

## Probes

The checker follows "## Probes and the Scratch Copy" in `validator-protocol.md`, with two differences.
It uses no network at all, since no Tools block names a tool for it.
It need not report `tree` or `probes_dir`.

## What the Dispatching Skill Does

1. The skill runs `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py tree` before and after each dispatch.
   When the two ids differ, it stops, shows `git status`, and writes nothing.
   When `goal-state.py tree` exits non-zero before the dispatch (not a git repository), the skill stops, quotes the stderr line, names `git init`, dispatches nothing, and writes nothing.
2. It pipes the returned block to `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/validate-findings.py` with no `--batch`, and accepts the block only on exit 0.
   The script accepts the block with its fence lines.
3. A block the script rejects is sent back to the same agent once, with the script's stderr.
4. A checker that ends with no block is dispatched again once, cold.
5. A second failure of either kind stops the skill with nothing written, and tells the user what failed.
6. A continuation goes to the same agent with SendMessage (load it first with ToolSearch `select:SendMessage`), and falls back to a cold dispatch with the same fields on a SendMessage error.

## The Archive Check

`/bpe:plan --archive` dispatches the checker in mode spec after the fold-in and before it shows the diff.
It has no flag and runs for a converged plan and for one that did not converge.
It does not run on a spec with no Feature Status table, because no fold-in ran there.

**Which entries.**
`Entries:` names two groups:

- Each Goals entry that held the item's `Planned (ITEM):` sentences or took a deviation from the notes file.
- Each entry whose Feature Status row names, in its Docs or Code cell, a file the branch changed or a directory above one.
  The changed files are those of `git diff --name-only $(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/goal-state.py base)`.
  When `base` exits 1, only the first group is checked.

**The fields.**
`Spec:` is the scratch spec, the one the fold-in built, so the checker reads the entries as they will read once written.
`Bullets:` is `none`.
`Docs:` is the output of `git ls-files | grep -E '(^|/)CLAUDE\.md$'` joined with commas, or `none` when it prints nothing.
The changed files are those of the same `git diff --name-only` the second group of entries uses; when `base` exits 1, every paragraph of each named file is compared.
`Iteration:` is 1, and there is no confirm pass.

**What the skill does with the block.**
It handles a failed or a missing block as "## What the Dispatching Skill Does" says; a checker that fails twice ends the routine early with nothing written and nothing deleted.

- Each `block` (rule `claim.entry-drift`): one question to the user, with its evidence, asking which side is right.
  - Spec wrong: the sentence is rewritten in the scratch spec as current behavior.
  - Code wrong: the entry gets a `Known gap:` sentence that names the issue the user gives, or says that no issue tracks it yet.
- Each `block` with rule `claim.doc-drift` is not a question: the skill rewrites the sentence as "## Writing CLAUDE.md" in `session-management.md` says, after the spec is written, and lists it.
- Each `info` (rule `claim.unverified`): listed for the user, and it changes nothing in the spec unless the user says so.

For a plan that did not converge, a `Planned (ITEM):` sentence the code has built is reported as built, as "## Comparing a Goals Entry Against the Code" already says.
