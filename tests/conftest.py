# ABOUTME: Pytest configuration shared by every test under tests/.
# ABOUTME: Keeps pytest out of tests/fixtures/, whose projects hold deliberately seeded defects.
"""Collection rules for the repo's test run."""

# The seeded fixture project under tests/fixtures/seeded/base/ carries its own tests. They run only
# inside a copied tmp repo (see tests/eval/fixture_repo.py), never in place, so collection skips the tree.
collect_ignore_glob = ["fixtures/*"]
