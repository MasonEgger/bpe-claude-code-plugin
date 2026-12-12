# Spec Fixtures

`phase-scoped/spec.md` is an invented spec for a made-up command-line tool named Ledger.
It copies nothing from a real project.

It has the shape of a spec that passed the checker before the Goals rules were hard.
Goals is twelve numbered `###` sections for the first phase only.
The Upcoming list holds six one-line items, and there is no Feature Status table and no Planned markers.
All nine canonical sections are present, so every failure comes from the Goals shape.

The checker must fail it with `goals-status-table` and six `upcoming-unplanned` lines.
With the legacy line `<!-- bpe-spec: legacy -->` under the title, the same text exits 0 and prints `spec-legacy`.
