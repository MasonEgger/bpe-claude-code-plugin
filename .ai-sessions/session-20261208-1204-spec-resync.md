# Session Summary: Resync spec.md to the Canonical Layout

**Date**: 2026-12-08
**Duration**: about 90 minutes
**Conversation Turns**: about 12 (two `/bpe:retrofit` invocations, a context answer, three rounds of questions)
**Estimated Cost**: not measured
**Model**: claude-fable-5-2, with one turn on claude-opus-5-5 from the retrofit skill's pin; three drafting agents on opus

## Key Actions

- `/bpe:retrofit` with no flag refused, as designed; `/bpe:retrofit --resync` then migrated spec.md from the pre-0.7 layout (a 0.6.0 redesign spec with four release packages appended) to the nine canonical sections.
- Moved every old section except the tool-candidates cache, verbatim, into six new files: a `spec-package.md` in each of the five plan archives' directories that had a package, and `.ai-sessions/research/fable-era-audit.md`.
- Rebuilt `## Goals` as a Feature Status table, 13 cross-feature rules, and 15 feature entries describing the plugin as it behaves at 0.7.5, drafted by three read-only agents from the skills, agents, scripts, and references, then assembled and checked.
- Wrote Starting context (the owner's answer, verbatim and dated), Project overview, 16 Invariants, Available tooling, the Roadmap, Non-goals, Component boundaries, and Success criteria.
- Went through every open issue with the owner. All five items are to be done before other work resumes, in this order: 0.7.5 follow-ups (#66), skill models (#64), 0.7.6 acceptance cases (#68, filed today), deterministic gates (#65), review renderer (#17).
- Decided #64: drop the `opus` pin from the five spec-shaping and review skills so they run on the session's model; the ten `sonnet` pins stay.
- Updated the one test that pinned the old layout, CLAUDE.md's convention line, and four references in `model-profiles.md` to a numbered goal the spec no longer has.

## Prompt Inventory

| Prompt/Command | Action Taken | Outcome |
|---|---|---|
| `/bpe:retrofit` | Refused: spec.md exists | Named `--resync` and `--replace` |
| `/bpe:retrofit --resync` | Structure migration and Goals rebuild | Scratch spec, checker exit 0 with no warnings |
| "The bugs are already filed" | Tied every Known gap to an open issue | No new gaps invented |
| "Go through each issue and decide" | Two rounds of questions on #17, #58, #64, #65, #66, and 0.7.6 | Five Upcoming items in order; #58 to close; #68 filed |
| "Apply now" | Applied on branch `resync-spec` | `just check` exit 0 |

## Efficiency Insights

**What went well:**
- A drafting agent found that the checker's Planned marker rejects an item name with parentheses, before any of 24 markers were written with issue numbers in them.
- Building the archive files by script showed that every old section had a destination and that 100,969 of 103,487 characters moved verbatim.

**What could improve:**
- The first assembled draft gave the first Upcoming item only Known gap sentences, which `/bpe:plan` cannot plan from. Check each Upcoming item for Planned sentences before showing a draft.
- The resync was first scheduled for after 0.7.6. Running it now meant the 0.7.5 package moved to its archive before any 0.7.6 plan read it; the 0.7.6 scope now lives in #68 and in Planned sentences.

**Course corrections:**
- The Upcoming items lost their parenthesized issue numbers and "profiles and gates" split into two items after the owner's answers.

## Observations

- The drafting agents listed about 25 stale or contradictory claims in shipped files. The owner skipped the question on what to do with them, so none is filed yet.
- spec.md is 103 KB, under the 128 KB mark where resync offers to split entries out.

## Follow-Ups

- Ask the owner again about the stale claims; the list is in this session's transcript and has not been written to an issue.
- Close #58 with a note on where each of its five items went (approved).
- `/bpe:plan` on the `0.7.5 follow-ups` item is the next planning step.

## Suggested Skills for Next Session

- `plugin-dev:skill-development`, `plugin-dev:agent-development`: the 0.7.5 follow-ups touch the playbook and all three agent files.
- `python:python`: the stand-in validator harness and the run-report notes.
