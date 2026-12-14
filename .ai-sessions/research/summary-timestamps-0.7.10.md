# Summary Timestamps in 0.7.10

Two session summaries in the 0.7.10 rule inventory run carried invented timestamps in their filenames.
Both stamps were later than the commit that added the file.

## What the Commits Show

| Commit | Commit time | Subject | Filename at commit | Stamp |
|---|---|---|---|---|
| `2c327bb` | 16:21 | Inventory the validator protocol through its stops | `session-20261213-1730-goal-batch-inventory-b.md` | 17:30 |
| `3c65b76` | 17:50 | Inventory the rest of the validator protocol | `session-20261213-2100-goal-batch-inventory-c.md` | 21:00 |

The commit times come from `git log --format='%h %cd %s' --date=format:%H:%M`.
The filenames come from `git show --stat --name-only` on each commit.

## The Rule They Broke

`bpe/references/session-management.md`, "Naming Convention", says: "**Timestamp**: Generate via `date +%Y%m%d-%H%M`. Do not substitute `date` invocations or shell time variables."
A summary stamped after its own commit cannot have come from `date` at the time it was written.
The same file finds the newest summary by sorting filenames, so a future stamp also hides every later summary.

## What Was Done

The commit that finalizes batch inventory-d, the one after `3c65b76`, renames them with `git mv`.
The first becomes `session-20261213-1621-goal-batch-inventory-b.md`.
The second becomes `session-20261213-1750-goal-batch-inventory-c.md`.
Neither file's contents changed.

## What a Script Could Check

A script could compare a summary's filename stamp with the time of the commit that added it, and fail a stamp later than the commit.
The inventory row `sm-nc-timestamp` records this as an owner item and cites this note as its evidence.
