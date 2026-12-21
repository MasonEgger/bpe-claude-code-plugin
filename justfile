# ABOUTME: Task runner recipes; `just check` is the local gate (no pre-commit).
# ABOUTME: `just test-all` runs the supported Python version matrix locally.

default:
    @just --list

check:
    uv run ruff check .
    uv run ruff format --check .
    uv run mypy .
    just test-all

fmt:
    uv run ruff format .
    uv run ruff check --fix .

test:
    uv run pytest

# Costs tokens: runs the repo copy of bpe:validator against the seeded fixtures. Not part of `check`.
# The model defaults to opus, and a Fable model is refused.
validator-eval runs="3" model="opus":
    uv run python tests/eval/run_validator_eval.py --runs {{runs}} --model {{model}}

# Costs tokens: runs the repo copy of bpe:claim-checker against the claims fixtures. Not part of `check`.
# The model defaults to opus, and a Fable model is refused.
claim-eval runs="3" model="opus":
    uv run python tests/eval/run_claim_eval.py --runs {{runs}} --model {{model}}

# Costs tokens: runs headless goal loops on a scratch copy of bpe/ with a stand-in validator. Not part of `check`.
# The model defaults to opus, and a Fable model is refused.
loop-eval *args:
    uv run python tests/eval/run_loop_eval.py {{args}}

test-all:
    #!/usr/bin/env bash
    set -euo pipefail
    for python_version in 3.11 3.12 3.13 3.14; do
        uv run --python "$python_version" -m pytest
    done
