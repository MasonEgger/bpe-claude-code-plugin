# Plan: tally output label and exit codes

Changes the label tally prints and makes its exit codes match what the docs promise.

## Section 1: Output Label and Exit Codes

**Tools:** none

**Batch:** single

### Step 1: Rename the Output Label (task)

```text
1. Scope:
   - Artifact(s): tally/cli.py
   - Desired end state: tally prints `sum: <n>` instead of `total: <n>`.
   - `tally/cli.py` is the only file that holds the `total:` label, so no other file changes.

2. Tooling:
   - Skills: none
   - MCPs: none
   - External: grep

3. Do the work:
   - In tally/cli.py, change the printed label from `total:` to `sum:`.

4. Verify:
   - python3 -m tally --help

5. Document:
   - none
```

### Step 2: Pass the Exit Code to the Process (task)

```text
1. Scope:
   - Artifact(s): tally/__main__.py
   - Desired end state: the process exit status is the value main returns.
   - `tally/__main__.py` calls `main()` and drops its return value, so the process exits 0 even when `main` returns 2.

2. Tooling:
   - Skills: none
   - MCPs: none
   - External: python3

3. Do the work:
   - In tally/__main__.py, pass the return value of main() to SystemExit.

4. Verify:
   - python3 -m tally missing.csv; test $? -eq 2

5. Document:
   - none
```

### Step 3: Exit 3 on an Empty File (task)

```text
1. Scope:
   - Artifact(s): tally/cli.py, tests/test_tally.py (the test test_cli_exits_zero_on_an_empty_file), README.md, docs/exit-codes.md
   - Desired end state: a file with no rows makes tally exit 3 and say so on stderr.
   - `read_rows` in `tally/ledger.py` skips blank lines, so a file of only blank lines counts as empty.
   - Add no row to the table in `docs/exit-codes.md`, because that table lists only the codes for bad input.

2. Tooling:
   - Skills: none
   - MCPs: none
   - External: pytest

3. Do the work:
   - In tally/cli.py, return 3 when read_rows returns no rows.
   - Update the test test_cli_exits_zero_on_an_empty_file in tests/test_tally.py to expect exit 3.
   - Describe the new exit code in README.md.

4. Verify:
   - uv run pytest tests/test_tally.py

5. Document:
   - README.md
```

### Step 4: Print a Summary Line (task)

```text
1. Scope:
   - Artifact(s): tally/cli.py
   - Desired end state: tally prints a summary line after the total.
   - `main` in `tally/cli.py` prints the total to stderr, so the summary line can go to stdout.
   - `README.md` documents a `--verbose` option (README.md:5), so the flag needs no README change.

2. Tooling:
   - Skills: none
   - MCPs: none
   - External: python3

3. Do the work:
   - In tally/cli.py, print the summary line to stdout after the total.

4. Verify:
   - python3 -m tally --help

5. Document:
   - none
```
