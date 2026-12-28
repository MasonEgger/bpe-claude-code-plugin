## Deviations

### Section 4: CLAUDE.md Checks, Step 3

- Plan said: a CLAUDE.md sentence the code contradicts is always a `warn` with rule `doc.claude-md` in the final sweep.
- Deviated: when the spec has a `paths:` fence and the CLAUDE.md matches no `paths:` glob, the finding is an `info` with `owner_reason: decision` and the run does not edit the file. The owner decided this on 2026-12-28, after the sweep raised the case as an owner item.
- Impact: the Validation entry's sentence on `doc.claude-md` needs this case added when the plan is archived.
