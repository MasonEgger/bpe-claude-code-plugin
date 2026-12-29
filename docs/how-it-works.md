# How BPE Works

This page explains what happens when you run BPE: which files it writes, which agents do which job, and what the unattended loop does while you are away.
For a first run, start with "Trying BPE" in the [README](../README.md).
For the words used here, see the [glossary](glossary.md).

## The Short Version

BPE splits a piece of work into three stages and gives each stage its own file.

```mermaid
flowchart LR
    I["Your idea"] --> B["/bpe:brainstorm"]
    B --> S["spec.md<br/>what the project is"]
    S --> P["/bpe:plan"]
    P --> PL["plan.md and todo.md<br/>the steps, as prompts"]
    PL --> E["/bpe:execute-plan<br/>or /bpe:goal"]
    E --> C["Commits"]
    C --> A["/bpe:plan --archive"]
    A --> S
```

Most of the effort goes into the spec and the plan.
The execute stage only builds what those two files say.
A mistake in the spec is built faithfully, because the reviewer checks the code against that same spec.

## The Three Files

- `spec.md` is permanent.
  It describes the whole project as it behaves today, one entry per feature, and it is edited in place for the life of the project.
  It also holds the rules every change must respect: the Invariants, the Non-goals, and the Deferred list.
  Those three are called the fences.
- `plan.md` is temporary.
  It turns one slice of the spec into numbered steps, and each step is a prompt an agent follows literally: exact file paths, exact test cases, exact commands.
- `todo.md` is one checkbox per step.
  It is rendered from the plan by a script, never written by hand.

Work that is specified but not built yet sits in the spec as sentences that start with `Planned (item):`.
A plan builds one item's Planned sentences.
When the plan is done, `/bpe:plan --archive` removes the prefix so the sentences read as current behavior, and deletes `plan.md` and `todo.md`.

## Who Does What

Your own session runs the skills.
The skills hand narrow jobs to subagents, each started fresh with only the fields it needs.

| Agent | Model | Job | Can It Edit the Repo? |
|---|---|---|---|
| `bpe:code-reader` | opus | Quotes the existing code a plan section touches, before the plan is drafted | No |
| `bpe:claim-checker` | opus | Checks what a draft plan or a spec entry claims about the code | No |
| `bpe:step-executor` | sonnet | Writes the code and the tests for one batch of steps, applies review fixes, and makes the commit | Yes, the only one |
| `bpe:validator` | opus | Reviews one batch's uncommitted diff and returns findings | No |
| `bpe:final-validator` | your session's model | Reviews the whole branch once, at the end of a run | No |
| `bpe:cheap-research` | sonnet | Looks things up on the web for the spec and plan skills | No |

The arrangement copies how a team ships software.
A junior developer implements, a senior developer reviews, and someone makes one full pass before release.
The reviewer always runs on a stronger model than the writer.

## Brainstorm

`/bpe:brainstorm` asks one question at a time and records each answer in `.ai-sessions/decisions.md` with an id such as `D-0042`.
Every spec sentence that states a decision ends with its id, so you can trace a rule back to the question that produced it.

On a project that already has a spec, the same command runs in merge mode.
Before it asks anything, it has the claim checker compare the entries your change touches against the code.
That is the drift check, and each mismatch is put to you: is the spec wrong, or is the code wrong?

For an existing project with no spec, `/bpe:retrofit` builds one from the repo and a shorter set of questions.

## Plan

`/bpe:plan` does more than write steps.

1. It reads only the part of the spec the plan needs, printed by a script.
2. It outlines the plan's sections and starts one code reader per section, all at once.
   Each reader writes quoted lines of code, with file and line, to an evidence file outside the repo.
3. It drafts each section from that evidence.
   A sentence that says how existing code behaves carries the `path:line` it came from.
4. It hands the draft to the claim checker, cold.
   The checker opens each cited line and reports every claim the code does not support.
5. It rewrites the steps the checker named and sends them back, for up to two confirm passes.
6. Only then does `plan.md` reach the repo.

The reason is simple: the executor follows the plan literally, so a false sentence in the plan becomes wrong code and a wasted review round.

## Execute, One Step at a Time

`/bpe:execute-plan` implements the next unchecked step in your own session while you watch.
A Feature step runs test first: write the failing tests, write the code, wire it in, refactor.
A Task step is a checklist for work where a test adds nothing, such as config or docs.
You commit when you are happy with it.

## Execute, Unattended

`/bpe:goal` checks that the repo is ready and writes `goal.md`.
You then run `/goal @goal.md`, and your session becomes the orchestrator.
It makes one dispatch at a time and never edits a file itself.

Steps are grouped into batches, usually one plan section each.
This is what happens to one batch:

```mermaid
sequenceDiagram
    participant O as Orchestrator (your session)
    participant X as Executor (sonnet)
    participant V as Validator (opus)
    O->>X: implement the batch
    X-->>O: report, work uncommitted, tests green
    O->>V: review the diff (pass 1)
    V-->>O: findings: block, warn, or clean
    alt findings to fix
        O->>X: fix these findings
        X-->>O: fix report
        opt fix was not small and contained
            O->>V: confirm (pass 2, 3, at most 4)
            V-->>O: findings
        end
    end
    O->>X: finalize
    X-->>O: one signed commit, pushed
```

After the last batch, the final validator reviews the whole branch.
It runs the code and tries to break it, re-reads every fix that no validator saw, and checks the project's CLAUDE.md against the files the branch changed.
Its fixes land in one more commit.
The run ends with a `Needs you` list: the things only you can decide.

## What Keeps It Honest

An agent's word is never taken for the important things.
Scripts decide them.

- An executor's report is accepted only when `validate-report.py` matches it against a test run that a script recorded.
- A validator's findings are accepted only when `validate-findings.py` passes them, and only when they name the exact tree they reviewed.
- The tree is fingerprinted before and after every read-only agent runs, so a reviewer that changed the repo is caught.
- `spec.md`, `plan.md`, and `todo.md` are checked by `check-artifacts.py` after every write and at the end of every turn, through a hook.
- The executor commits exactly once per batch, never amends, and never commits on `main`.

## When It Stops

A run stops in a small number of ways, and each one says what to do next.

- A serious finding that survives four review passes.
  You read the finding, fix or rule on it, and resume.
- An agent reports a failure, or a script rejects a report twice.
- The context window is nearly full.
  This one is a pause: run `/clear`, then `/goal @goal.md`.

To resume after any stop, run `/goal @goal.md` again.
The loop's state lives in a file, so it picks up at the first unchecked step.

Commit your own edits before you resume.
A resumed run treats uncommitted changes as a half-finished batch and resets them.

## Coming Back Later

The spec is what lets you return to a project after months.

1. Run `/bpe:brainstorm` with the new idea.
   It checks the entries you are about to change against the code, then adds Planned sentences for the change.
2. Run `/bpe:plan`, then execute.
3. Run `/bpe:plan --archive`.

Each pass leaves the spec describing the project as it is, so the next one starts from the truth.

## Where the Details Live

- [Why BPE works the way it does](why.md): the reasoning behind all of this.
- [Glossary](glossary.md): every term used above.
- [A worked example](worked-example.md): one real change, from the idea to the merged pull request.
- [The plugin README](../bpe/README.md): each command, agent, script, and hook in reference form.
- `bpe/references/`: the contracts the agents themselves read.
