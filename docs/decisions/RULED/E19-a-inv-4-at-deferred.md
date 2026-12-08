# E19-a: Does INVARIANTS.md gain INV-4, no outside input reaches a backtracking regex?

ID: E19-a · Date: 2026-12-08 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

Yes. `invariants/INVARIANTS.md` gains INV-4: "Outside input never reaches a backtracking regex: every pattern and path a repository supplies is matched by `models.common.glob` without a regex, and every use of `re` under `Source/` is on the reviewed list in `tests/test_regex_list.py`." Its checks are `tests/drifter/test_glob_cost.py` and `tests/test_regex_list.py`. It is added at DEFERRED in E19's Step 5, and is promoted to ENFORCED-PROVEN once a scratch-branch CI run, pushed on the human's word, shows each test red on a planted violation.

## Forecloses

Not: adding it at ENFORCED-PROVEN within E19 (option b).
Not: leaving the two tests without an invariant row (option c).
Not: widening the wording past `re` today: `fnmatch`, `pathlib` globbing and jsonschema's `pattern` receive no outside input under `Source/`.

## Context

Step 7.9 replaces the regex glob that let a repository's pattern freeze the process (T31). The human chose to add the row at DEFERRED first. Detail: `docs/decisions/OPEN-DECISIONS.md`, row E19-a, and `docs/closed/E19-linear-time-glob/EPIC.md`.
