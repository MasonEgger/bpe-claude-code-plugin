# A Worked Example: The 0.7.16 Release

This page follows one real change from the idea to the merged pull request.
The change is BPE's own 0.7.16 release, so BPE is building BPE here.
Every stage links to the real artifact.
The numbers were taken from the run's transcripts and commits on 2026-12-27 and 2026-12-28.

## The Idea

A real plan on another project came back from the claim checker with eleven false claims about the code.
The checker had worked.
The plan skill had let the drafter write about code it had not read.
That report became [issue #95](https://github.com/MasonEgger/bpe-claude-code-plugin/issues/95).

## Brainstorm

`/bpe:brainstorm merge issue #95` ran in merge mode, because the project already had a spec.

- The drift check ran first, on five spec entries.
  It found five places where the spec and the code disagreed, none of them about the new idea.
  Four were corrected in the spec and one became part of the release.
- The questions that followed are recorded as decisions D-0113 to D-0135 in [`.ai-sessions/decisions.md`](https://github.com/MasonEgger/bpe-claude-code-plugin/blob/main/.ai-sessions/decisions.md).
- The result was one new item in the spec with 34 Planned sentences across five feature entries.

## Plan

`/bpe:plan` produced 13 steps in five sections.
The claim checker's first pass found six claims in the draft that were false or incomplete.
Four steps were rewritten, and the confirm pass came back clean.
The spec and the plan were committed together as [`3d83805`](https://github.com/MasonEgger/bpe-claude-code-plugin/commit/3d83805), and the plan is still readable at that commit.

## The Goal Run

`/bpe:goal` and `/goal @goal.md` ran the plan unattended: 24 dispatches over 3 hours 8 minutes, with one commit per batch.

| Batch | Commit | What the Reviewer Found |
|---|---|---|
| `scripts` | [`fb1384e`](https://github.com/MasonEgger/bpe-claude-code-plugin/commit/fb1384e) | One warning, fixed with no second review |
| `reader` | [`4e013ae`](https://github.com/MasonEgger/bpe-claude-code-plugin/commit/4e013ae) | One blocker and two warnings, fixed and confirmed on a second pass |
| `plan-skill` | [`2ccba69`](https://github.com/MasonEgger/bpe-claude-code-plugin/commit/2ccba69) | Two warnings, fixed with no second review |
| `claude-md` | [`f2c9917`](https://github.com/MasonEgger/bpe-claude-code-plugin/commit/f2c9917) | Two warnings fixed, and one question left for the owner |
| `release` | [`9a5d90e`](https://github.com/MasonEgger/bpe-claude-code-plugin/commit/9a5d90e) | Nothing |

The blocker is worth a look.
The spec said the new `code-reader` agent has no web tool.
The agent file only removed the edit tools, so the agent would have inherited web access.
The executor had written what the plan asked for, the tests passed, and the reviewer still caught it by reading the spec against the file.

## The Final Sweep

The final validator reviewed the whole branch and found three more things, fixed in [`aeb0af9`](https://github.com/MasonEgger/bpe-claude-code-plugin/commit/aeb0af9).
One was in code the release had just added.
One was a sentence in the project's CLAUDE.md that had been wrong since before the branch existed, caught by a check this same release introduced.

## The Owner's Part

The run ended with one item on its `Needs you` list: a case the spec had not settled.
The owner decided it, the change went in as [`609a7b8`](https://github.com/MasonEgger/bpe-claude-code-plugin/commit/609a7b8), and a live evaluation of the claim checker was recorded in [`c7deaca`](https://github.com/MasonEgger/bpe-claude-code-plugin/commit/c7deaca).

## Archive and Merge

`/bpe:plan --archive` folded the plan into the spec in [`73b2528`](https://github.com/MasonEgger/bpe-claude-code-plugin/commit/73b2528).
The claim checker compared twelve spec entries against the code first and found two sentences to correct.
The work merged as [pull request #96](https://github.com/MasonEgger/bpe-claude-code-plugin/pull/96).

## What This Example Does Not Show

- It is BPE working on itself, in a repo that is mostly Markdown.
  A code-heavy project sees different findings.
- The reviewers did not load every skill the plan declared for them: two of six first reviews loaded none.
  That is tracked in [issue #99](https://github.com/MasonEgger/bpe-claude-code-plugin/issues/99).
- The release's own new pieces (the code reader and its evidence files) were not used to plan it, because the plan was written by the version before.
