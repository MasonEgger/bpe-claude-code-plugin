# Claim Check Protocol

The contract between the skills that check claims and `bpe:claim-checker`.
`/bpe:plan`, merge-mode `/bpe:brainstorm`, and `/bpe:plan --archive` dispatch the checker; `/bpe:retrofit --resync` uses only "## Comparing a Goals Entry Against the Code".
The findings schema stays in `validator-protocol.md` ("## Findings schema (canonical)"); this file says only how the claim checker fills it.

## Roles

1. `/bpe:plan`, merge-mode `/bpe:brainstorm`, and `/bpe:plan --archive` dispatch `bpe:claim-checker` cold and act on its block.
2. `bpe:claim-checker` reads the draft or the spec, runs probes, and returns one findings block.
   It never edits a file, never commits, and never dispatches an agent.
3. `/bpe:retrofit --resync` dispatches no checker.
   It does the comparison itself, in its own session, by the rule under "## Comparing a Goals Entry Against the Code".

## What a Claim Is

A claim is a sentence that states how existing code behaves, that something exists (a path, a function, a flag, a heading), or what a change leaves untouched.
"Code" means any file in the repo that an agent or a program acts on, prose included.
A claim about code that an earlier step of the same plan creates is checked against that step's text.

A plan has three kinds of error:

- A false claim about existing code.
- A change that reaches files the step does not name.
- An instruction that breaks a rule of the section it edits.

## Dispatch Fields

The prompt carries these fields and nothing else.
It holds none of the drafter's reasoning.

- `Mode:` is `plan` or `spec`.
- `Draft:` is the absolute path of the draft plan.md (mode plan).
- `Spec:` is the absolute path of spec.md (mode spec).
- `Entries:` is a comma-separated list of Goals entry headings (mode spec).
- `Bullets:` is the quoted Invariants and Rules Every Feature Follows bullets to check, or `none` (mode spec).
- `Iteration:` is 1, or 2 for a confirm pass.
- `Rewritten steps:` lists each rewritten step as "<section heading> / Step N" (confirm pass only).
- `Previous findings:` is the validated block from pass 1 (confirm pass only).

A confirm pass exists only in mode plan.

## Plan Mode

Read the draft.
List every claim each step makes, and verify each one with a read, a grep, or a command in a scratch copy.
Report each false claim, and each claim that could not be verified.

For a step that changes a contract, grep the old wording across the repo.
Report each file that holds it and that the step does not name.

For a step that edits a section, read that section for rules it states about itself.
Report an instruction that breaks one.

On iteration 2, check every claim in the rewritten steps only.

## Spec Mode

Read the named entries and bullets in the spec.
Compare each sentence by "## Comparing a Goals Entry Against the Code".
Report each mismatch, and each sentence that could not be verified.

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
`Iteration:` is 1, and there is no confirm pass.

**What the skill does with the block.**
It handles a failed or a missing block as "## What the Dispatching Skill Does" says; a checker that fails twice ends the routine early with nothing written and nothing deleted.

- Each `block` (rule `claim.entry-drift`): one question to the user, with its evidence, asking which side is right.
  - Spec wrong: the sentence is rewritten in the scratch spec as current behavior.
  - Code wrong: the entry gets a `Known gap:` sentence that names the issue the user gives, or says that no issue tracks it yet.
- Each `info` (rule `claim.unverified`): listed for the user, and it changes nothing in the spec unless the user says so.

For a plan that did not converge, a `Planned (ITEM):` sentence the code has built is reported as built, as "## Comparing a Goals Entry Against the Code" already says.
