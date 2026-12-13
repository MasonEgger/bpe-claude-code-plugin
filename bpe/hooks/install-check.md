# Install-Check Hook

A `SessionStart` command hook that warns when the marketplace checkout holds a newer version of this plugin than the installed copy.
The hook body is `hooks/install-check.py`; this file documents its behavior.
It makes no network call, denies nothing, and changes no file.
It can warn only from 0.7.10 onward, since an older installed copy has no such hook.

## What It Compares

The `version` in the running plugin's `.claude-plugin/plugin.json` against the `version` of the same plugin in the marketplace checkout.
Versions compare as tuples of integers, so 0.7.10 is newer than 0.7.9.

Each path comes from a fixed place:

- The running plugin's root is the parent of the hook's own `hooks/` directory (`${CLAUDE_PLUGIN_ROOT}`).
  An installed root has the form `<plugins>/cache/<marketplace>/<plugin>/<version>/`, which names the plugins directory, the marketplace, and the plugin.
- The checkout is the marketplace's `installLocation` in `<plugins>/known_marketplaces.json`.
- The plugin's directory in the checkout is the `source` path of its entry in the checkout's `.claude-plugin/marketplace.json` (`./bpe` here), and the version is in that directory's `.claude-plugin/plugin.json`.

## When It Speaks

It speaks only when the checkout's version is newer and the session's repo is a BPE repo.
The repo test is the one `artifact-check` uses: the hook loads `artifact-check.py` by path and reuses its `repo_root` and `is_bpe_repo`, so a repo counts when its root holds a 0.7-layout `spec.md`.

The output is one JSON object on stdout, exit 0.
`systemMessage` is the line the user sees: it names both versions and the command `claude plugin update <plugin>@<marketplace>` (`bpe@bpe` for this plugin).
`hookSpecificOutput` carries `hookEventName: "SessionStart"` and `additionalContext`, which holds the same line plus a sentence saying that a rule quoted from the installed copy may be out of date.
That both fields reach their readers is an assumption the 2026-12-11 check on `artifact-check` supports; a live check before the release confirms it (`.ai-sessions/research/install-check-0.7.10.md`).

## Silent Cases

The hook prints nothing and exits 0 when:

- the versions are equal, or the installed one is newer;
- `known_marketplaces.json` is missing, does not parse, or has no entry for the marketplace;
- the checkout directory or its `marketplace.json` is missing, does not parse, or does not list the plugin;
- either `plugin.json` is missing or does not parse, or either `version` is not dot-separated integers;
- a JSON file is over 1,000,000 bytes (a size guard that keeps the hook inside its timeout);
- the plugin root is not under `cache/<marketplace>/<plugin>/<version>/`, which is the case in a `--plugin-dir` session;
- the session is outside a git work tree, or in a repo with no `spec.md` or a pre-0.7 spec;
- stdin is not a JSON object with a string `cwd`;
- any exception is raised.

## Limits

`claude plugin update` refreshes the checkout and the plugin together, so the warning fires only after a marketplace refresh that did not update the plugin.
With no network call, the hook cannot see a release the checkout does not hold.
`SessionStart` also fires after `/clear` and a compaction, so a long session may see the line again.

## Registration

`hooks/hooks.json` registers `python3 "${CLAUDE_PLUGIN_ROOT}/hooks/install-check.py"` under `SessionStart` with `timeout` 10.
The git calls run under one 8 second deadline, under the hook's 10.
