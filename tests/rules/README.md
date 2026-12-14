# Rule Inventory

`inventory.json` is the one committed inventory of every rule the plugin's skills, references, agents, templates, and hook docs state.
It is development material and does not ship.
`inventory.md` is its rendered view, one table per source file.
Edit the JSON, then rerender the view.

## Commands

Run the checks (the inventory test is part of `just check`):

```bash
uv run pytest tests/test_rule_inventory.py
```

Rerender the view after any edit to `inventory.json`:

```bash
python3 tests/rules/render_inventory.py --output tests/rules/inventory.md
```

Print the `owner` rows as a `Needs you` list:

```bash
python3 tests/rules/render_inventory.py --owner
```

## Keys

The file is an object with four keys.

- `sources`: the repo paths whose sections are all covered.
- `pending_sources`: paths that have rows while their coverage is still being built.
  Every row check runs on them, and the coverage check does not.
  The list is empty when the inventory is done, and a path is never in both lists.
- `rules`: the rows.
- `no_rules`: one object per section that was read and states no rule, with `source`, `section`, and `occurrence` where needed.
  A section is either a row's section or a `no_rules` entry, never both.

A row has these keys.

- `id`: kebab-case, unique.
- `source`: the file's repo path.
- `section`: the heading line as written, with its `#` marks, or an empty string for text before the file's first heading (frontmatter and an intro).
  Where a file repeats a heading line, the row adds `occurrence`, 2 for the second and so on.
- `quote`: an exact substring of the source, at least 20 characters long, that occurs exactly once in the file and sits under the section the row names.
  A quote may start on the heading line.
- `class`: `enforced`, `checkable`, or `judgment`.

Each class adds keys.

- `enforced` adds `gate`: a script path with an optional rule name after a colon (`bpe/scripts/check-artifacts.py:plan-step-order`), or a test (`tests/test_x.py::test_name`).
- `checkable` adds `decision` (`not-gated` or `owner`) and `reason`; an `owner` row also adds `evidence`, a repo path or an issue number such as `#65`.
- `judgment` adds `reason`.

## Counts

As of 2026-12-13, with all 30 sources covered and `pending_sources` empty:

| Class | Rows |
|---|---|
| `enforced` | 529 |
| `checkable`, `not-gated` | 1194 |
| `checkable`, `owner` | 21 |
| `judgment` | 1092 |
| Total | 2836 |

The 21 `owner` rows state 6 distinct rules, because a rule that several files state gets a row in each:
the one-commit rule (9 rows), the delta snapshot before a fix (5 rows), the todo check-off (3 rows), the summary timestamp (2 rows), the summary slug (1 row), and the saved block before `validate-findings.py` has run (1 row).
`python3 tests/rules/render_inventory.py --owner` prints one item per row, so each of those rules prints once per file that states it.

## What Counts as One Row

A row is one normative statement: a must, a never, an only, an exactly, a required field or format, or a numbered procedure step that can be done wrong.
Rationale, examples, and measurements are not rows.
A section that states no rule goes in `no_rules`.

## The Three Classes

- `enforced`: code fails when the rule is broken.
- `checkable`: a script could decide the rule, and only prose states it today.
- `judgment`: the rule needs a reader, or it concerns conduct that no script sees.
  The reason says why a script cannot decide it.

## What Counts as a Gate

The gate has to fail when the rule itself is broken.
A test that only pins the wording of a sentence is not a gate, so a rule that only such a test covers is `checkable` or `judgment`.
Before an `enforced` row goes in, read the script rule or the test and confirm it fails on a violation.

## The Two Decisions

Every `checkable` row has a decision.

A rule fits the gating criteria, and so is an `owner` row, when all three hold:

1. A script can decide it by exact comparison from an artifact, a report, or state that already exists.
2. The check can run at a point that already runs (a script a skill or the orchestrator already calls, the `artifact-check` hook, or a test) without denying a tool call.
3. A recorded run broke it, cited as a session summary, an eval note, or an issue.

A rule that meets the first two and has no recorded failure is `not-gated`, with the reason "no recorded failure".
A rule that fails the first or second criterion is `not-gated`, and its reason names the criterion.
An `owner` row is never added to a plan's scope, and no issue is filed for it.
`render_inventory.py --owner` prints the `owner` rows as the `Needs you` list for the closing message of a run.

## Coverage

The test fails when a `##` or `###` section of a source in `sources`, read outside code fences, has neither a row nor a `no_rules` entry.
The text before a file's first heading needs no entry.
It also fails when a row's quote is no longer in its file exactly once and under its section, so a changed sentence forces the inventory to change with it.
