# ABOUTME: Entry point for python -m tally.
# ABOUTME: Forwards the process arguments to tally.cli.main and exits with its code.
"""Run the tally CLI."""

from tally.cli import main

raise SystemExit(main())
