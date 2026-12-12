# Ledger

## Starting context

The reader knows plain-text accounting and has used a command line.

## Project overview

Ledger is a made-up command-line tool that reads bank exports and keeps a plain-text journal.

## Invariants

- deps: frozen

## Available tooling

**MCPs:** none

## Roadmap / phase log

**Shipped:**
- Phase 1: the twelve goals below.

**Upcoming:**
- Phase 2: shared journals across two machines
- Phase 3: recurring transaction rules
- Phase 4: a read-only web view
- Phase 5: currency conversion
- Phase 6: tax summary reports
- Phase 7: plugin hooks for importers

## Goals

Phase 1 is the first release of the tool.

### 1. Import Bank Files

Phase 1 covers this: ledger import bank files works from the command line.

### 2. Map Columns

Phase 1 covers this: ledger map columns works from the command line.

### 3. Detect Duplicates

Phase 1 covers this: ledger detect duplicates works from the command line.

### 4. Tag Transactions

Phase 1 covers this: ledger tag transactions works from the command line.

### 5. Split Payments

Phase 1 covers this: ledger split payments works from the command line.

### 6. Reconcile Balances

Phase 1 covers this: ledger reconcile balances works from the command line.

### 7. Set Monthly Budgets

Phase 1 covers this: ledger set monthly budgets works from the command line.

### 8. Report Spending

Phase 1 covers this: ledger report spending works from the command line.

### 9. Export CSV

Phase 1 covers this: ledger export csv works from the command line.

### 10. Back Up the Ledger File

Phase 1 covers this: ledger back up the ledger file works from the command line.

### 11. Restore From Backup

Phase 1 covers this: ledger restore from backup works from the command line.

### 12. Show Help Text

Phase 1 covers this: ledger show help text works from the command line.

## Non-goals

- No cloud sync service.

## Component boundaries

The importer, the journal, and the reporter are separate modules.

## Success criteria

Every goal has a test that passes.
