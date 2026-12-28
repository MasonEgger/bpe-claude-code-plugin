# Model Tiers

A model comes from one of two places.
A skill or an agent names it in its own frontmatter, or the skill has no `model:` line and runs on the session's model.
Five skills carry no `model:` line (`apply-review`, `brainstorm`, `plan`, `retrofit`, and `review`), so choose the session model with `/model` before invoking one of them.
Nothing in the plugin reads a per-user model setting.

## Shipped Tiers

- Session model: `apply-review`, `brainstorm`, `plan`, `retrofit`, `review`.
- `sonnet`: `commit-message`, `execute-plan`, `gh-issue`, `goal`, `handoff`, `init`, `new-issue`, `session-summary`, `wtf-wid`.
- Agents: `validator`, `claim-checker`, and `code-reader` ship `opus`; `step-executor` and `cheap-research` ship `sonnet`.
- `final-validator` carries no `model:` line: it runs on the model of the session that dispatches it, which in a goal run is the orchestrator's.

Frontmatter names family aliases only (`opus`, `sonnet`, `haiku`), which resolve to the latest model in each family.
`tests/test_skill_models.py` keeps this list and the frontmatter in step.

## Recommended Tier Map

Dated advice, not a setting.
Each row says which model to pick with `/model` before a skill, or what an agent ships with.
This section is re-evaluated when a model generation ships or a recommendation proves out (or fails) in use; a stale date here is a defect.

### 2026-11-09 (Opus 5.5 unpinned, Fable narrowed to spec-shaping and the final sweep)

| Skill or agent | Advice | Why |
|---|---|---|
| `brainstorm`, `plan`, `retrofit` | run `/model claude-fable-5-2` before invoking | Spec-shaping lives in ambiguity, where Fable keeps the edge |
| `review`, `apply-review` | run `/model opus` before invoking | Opus 5.5 is reliable again for decision review |
| `validator` | ships with `opus`; nothing to choose | Per-batch adversarial review, and Opus 5.5 now holds the judgment it wants |
| `claim-checker` | ships with `opus`; nothing to choose | Checks claims cold for `/bpe:plan` and merge-mode `/bpe:brainstorm`, and is pinned so a Fable session does not spawn a Fable checker |
| `code-reader` | ships with `opus`; nothing to choose | A wrong quote becomes a false plan step, and the pin keeps a Fable session from spawning a Fable reader |
| `step-executor`, `execute-plan`, `cheap-research`, and the mechanical skills | ships with `sonnet`; nothing to choose | Bounded execution against a decision-complete plan and fast lookups; the shipped sonnet tiers hold |
| `final-validator` | inherits the goal session's model: run `/model claude-fable-5-2` (or `/model opus`) before `/goal @goal.md` | Where Fable returns in validation: one end-of-run sweep, not per-step review |

The `claim-checker` row was added on 2026-12-21 with 0.7.13.
The `code-reader` row was added with 0.7.16.

The sweep is as strong as the session that runs the loop.
A goal session on a Sonnet model gives a Sonnet sweep, so start the run on Opus or Fable.
A default subagent model set in Claude Code's own settings overrides the inheritance.
The executor and the per-batch validator keep their pins whatever the session runs.

Why the unpin: Opus 5.5 proved reliable on bounded work, retiring the 2026-08-08 rollback to pinned Opus 4.8 (#37, #42).
The direction now is to use Fable less and later: spec-shaping and the end-of-run sweep, not per-step execution or validation.
