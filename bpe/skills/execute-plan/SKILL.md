---
name: execute-plan
description: Implement the next unchecked step from plan.md by executing its sub-steps as written (RED-GREEN-REFACTOR for Feature steps; Scope/Tooling/Do/Verify/Document for Task steps)
model: sonnet
disable-model-invocation: true
---

# Execute Plan Command

1. Read @plan.md and @todo.md
   - These files complement each other. @todo.md should track the current state of the implementation of @plan.md
2. Read `${CLAUDE_PLUGIN_ROOT}/references/session-management.md`, the canonical reference for the records rules used in this step and in step 11 below.
   Follow its "### `/bpe:execute-plan` Startup":
   1. Read `.ai-sessions/notes.md` when it exists, because it holds the plan's deviations and owner items so far.
      When the file does not exist, skip it.
   2. Run `git log -5 --format='%h %s'` for orientation only.
   3. If `.ai-sessions/handoffs/` contains any `.md` files, do not consume them here. Mention to the user that `/bpe:handoff continue` is the entry point for picking up a leftover handoff; it reads the file, primes the session, and handles cleanup.
3. **Invoke relevant skills via the Skill tool**: For the project's tech stack (per CLAUDE.md and @plan.md), invoke each matching skill via the `Skill` tool BEFORE proceeding to step 4. Examples:
   - Python project → invoke `python:python` (or `python` if unscoped)
   - Temporal project → invoke `temporal:temporal-developer`
   - Available skills are listed in the available-skills system reminder.
   - Also invoke the `Skills` listed in the `**Tools:**` block of the step's plan section, in addition to the stack-derived skills.

   Bias toward invoking. If a skill plausibly matches the stack, invoke it; double-loading is harmless, skipping is not. Auto-loaded CLAUDE.md rules (e.g. python.md arriving as a system-reminder) are NOT the same as invoking the skill; the skill carries additional toolchain, workflow, and reference guidance that only loads on invocation.

   Before moving to step 4, make an explicit decision in user-facing text: either "Invoked: <skill names>" or "No matching skill for this stack." Only ask the user if you are genuinely unsure which skill applies.
4. Open @todo.md and select the first unchecked item to work on.
5. Open @plan.md and locate the specific step being implemented
   - Find the detailed numbered prompts for this step (e.g., "1. RED: Write tests...", "2. GREEN: Implement..." for a Feature step; "1. Scope: ...", "2. Tooling: ...", "3. Do: ..." for a Task step)
   - Follow these prompts EXACTLY in the specified order
   - Do NOT deviate from the file paths, test scenarios, or implementation approach specified
6. If you have any questions about the task at hand, ask the user.
7. Implement the plan for this item as specified in @plan.md:
   - Follow the numbered sub-steps as written, with the specific file paths and test scenarios they name (RED/GREEN/REFACTOR for Feature steps; Scope/Tooling/Do/Verify/Document for Task steps)
   - Focus tests on YOUR application logic, not framework or library behavior
   - Verify tests and linting pass and the program builds/runs

   Note: plan.md may mix Feature and Task steps within one plan. Honor whichever sub-step shape the current step declares; the numbered sub-steps ARE the procedure, regardless of template.
8. **Check the diff against the spec's fences.**
   Read three parts of @spec.md, skipping any that is absent (specs written before they existed have none): `## Invariants`, `## Non-goals`, and the `**Deferred:**` list under `## Roadmap / phase log`.
   Then check `git diff HEAD --name-only` plus the untracked paths from `git status --short` (a new file counts as a changed one), and the diff itself:
   - `- deps: frozen`: the diff must not touch a dependency manifest or lockfile (pyproject.toml, uv.lock, package.json, package-lock.json, Cargo.toml, Cargo.lock, go.mod, go.sum, or their equivalents).
   - `- paths: <globs>`: every changed file must match one of the globs.
   - Every other Invariants bullet: read it and confirm the diff does not violate it.
   - Non-goals and Deferred entries: the diff must not implement anything listed there.

   A violation is not something to patch around. Stop, report exactly which fence and which files, leave @todo.md unchecked, and ask the user; the fix is a spec change (promote the Deferred item, amend the Invariant) or a plan change, and it is theirs to make.
9. **Update documentation as specified** in the @plan.md prompts for this step
10. **Do not check the item off over a known defect.**
    Before you update @todo.md, name to yourself any defect you know of in the step's work: an untested path, a hard-coded value the step should have made real, a case the step's text asks for and the code skips.
    Fix each one first.
    When one cannot be fixed (a spec fence, a decision the plan does not settle), stop, leave the item unchecked, and tell the user what stands and why.
11. **Record what the step taught.**
    When the step departed from the plan, append a deviation entry to `.ai-sessions/notes.md` in the format of "Notes File (notes.md)" in the reference, creating the file when it does not exist.
    When the step taught something that would change later work, propose the edit per "### Keeping a Lesson" in the reference, naming the file and the edit, and make it only on a yes.
    A step with neither touches no file here.
12. Update @todo.md and mark off the item that was completed
13. Ask the user if there is anything else they want you to do or review for this session.
