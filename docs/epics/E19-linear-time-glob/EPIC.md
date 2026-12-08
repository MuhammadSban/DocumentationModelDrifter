# E19: A linear-time glob matcher

Status: draft · Owner: Kaan Kanadasi, with Claude (Opus 5.5)

W-row: W7-9 in `docs/state/WORK-ITEMS.md` · Branch: `E19-linear-time-glob`

## Goal

When this Epic closes, `models.common.glob` matches with our own matcher and no regex, so a hostile pattern can no longer freeze the process. This closes threat T31 (`docs/diagrams/threat-model.md`), Phase 6 build order step 7.9, a release gate.

The problem today. `glob` (`Source/models/common.py:66-93`) rewrites a pattern into a backtracking regex. An attacker controls both the pattern (`scope.json` include and exclude, `ownership.json` patterns) and the file name (a file in their public repository). With both, they can make `re` backtrack for minutes. `re` holds the interpreter lock, so neither the 80 s deadline nor step 5.1 can stop it. `glob` is reached by `in_scope` and the ownership `_match` (`Source/drifter/check.py:241-252`, `:338-344`), by `/models/view` (`Source/Frontend/model_viewer.py:699-707`) and by `mapping-v1.1.yaml`'s patterns (`Source/GitHub_Connector/rules.py:41-45`, `:66`). That covers the hosted service, the CLI and the Action.

After this Epic:

- `glob(pattern)` keeps its name, its cache and every meaning it has today. It returns a `Glob` whose `.match(path)` gives `True` or `None` in time at most len(pattern) × (len(path) + 1).
- The callers do not change. `rules.py`'s type hint changes from `re.Pattern` to `Glob`.
- A pattern over 256 characters in `scope.json` or `ownership.json` is `INVALID_MODELS`, through the schema check that already runs. This is a second guard only.
- Three new tests keep the fix in place: a side-by-side test against the old regex, a timing test that cannot hang CI, and a list of every regex in `Source/`.

Adopters and the hosted service need this before the tag.

Out of scope, from the card: a process with a CPU limit per check, a staged rollout, the third-party `regex` module, RE2, atomic groups and a match timeout. Also out of scope: `docs/decisions/RULED/`, `docs/contract/`, `E08-javascript-extraction` and the W5-3-JS lines. The design is in `DESIGN.md`.

## Relies on

Everything this Epic reads or changes, found by looking before the steps are written. Line numbers are at `origin/main` `6baa3b5`.

- Code:
  - `Source/models/common.py` (changes: `glob` at `:66-93` and `import re` at `:7`; reads: `literal` at `:61-63`, which is unchanged).
  - `Source/GitHub_Connector/rules.py` (changes: `import re` at `:6`, the type hint at `:22`, the import at `:15`).
  - `Source/models/scope.schema.json` and `Source/models/ownership.schema.json` (change: `maxLength`).
  - `Source/drifter/check.py` (reads, unchanged: `in_scope` and `_matches` at `:241-252`, `_match` at `:338-344`, the `_schema_rule` calls at `:366`, `:392`, `:438`, `:465`, `_schema_rule` at `:569-577`, and the unvalidated scope of the console's page at `:165-169`).
  - `Source/Frontend/model_viewer.py` (reads, unchanged: `_is_code` at `:699-707`).
  - `Source/models/ownership_model.py` (reads: `literal(path)` as a proposed pattern at `:115`; see Open question 1).
  - Every other file under `Source/` with a use of `re` (reads: `GitHub_Connector/analysis.py:34-35`, `GitHub_Connector/runs.py:14`, `Tester/api.py:22`, `drifter/report.py:228`).
  - `docs/contract/mapping-v1.1.yaml` (reads, unchanged).
- Tests: `tests/drifter/test_patterns.py` and `tests/ownership/test_ownership_model.py` (read, must stay green, unedited). `tests/drift/test_drift.py` (changes: new cases appended). `tests/connector/test_golden.py` and `tests/connector/test_model_golden.py` (read). `tests/test_threat_model.py` (reads, must stay green). New: `tests/common/test_glob_equivalence.py`, `tests/common/test_glob_cost.py` and `tests/test_regex_list.py`. `pyproject.toml` (reads: `addopts = "-rfEs"` at `:31`).
- Models:
  - `docs/diagrams/dependency.md` (changes: `models.common`'s public names at `:93`; reads: layer 4 at `:64`, where no edge changes).
  - `docs/diagrams/behavior.md` (changes: the "No verdict" row at `:80`; reads: the no-verdict premise at `:156`).
  - `docs/diagrams/models-folder.md` (changes: the `scope.json` and `ownership.json` classes at `:19` and `:49`).
  - `docs/diagrams/data-flow.md` (reads, unchanged: `read_sources` already "reads and validates the 4 files in /models" at `:31`).
  - `docs/diagrams/model-seam.md` (reads, unchanged).
  - At level 8: `docs/diagrams/threat-model.md` (changes: T31's rows, its STRIDE cells if their wording names the hole, and the threat profile's counts).
- Spec: `docs/base/specifications.md` (changes: section 3.2's glob paragraph, `:329-333`). `docs/base/structure.md` (reads: no line names the glob).
- Rulings: none names the glob. The meaning of a pattern is phase4.md Q3, as cited by the spec at 3.2 and by `glob`'s own comment.
- Invariants: INV-1 (reads: goldens byte-identical). INV-3 (reads: `rules.py`'s import of `Glob` comes from `models.common`, already imported). INV-4 (proposed, changes: the new row "outside input never reaches a backtracking regex", the human's call, row E19-a in `docs/decisions/OPEN-DECISIONS.md`). INV-2 is untouched.
- State: `docs/state/WORK-ITEMS.md` (changes: the new W7-9 row in Wave 7).

## Steps

One commit per step, made after the step's check passes.

Conventions used below:

- `P` stands for `python -m pytest -q -p no:cacheprovider`, run in the environment of `CLAUDE.md`'s Commands.
- `X` stands for `--deselect tests/drifter/test_cli.py::test_a_closed_stdout_exits_2_with_one_line`, which fails on main on Windows and is not this Epic's.
- Skip lines are matched by reason, never counted.
- Every new test is written first and seen red before the code that makes it pass.

### Step 1/5: Add the matcher beside the old glob, and prove they agree

`Source/models/common.py` gains `class Glob` (the tokens and `match`, as `DESIGN.md` describes). `glob` still returns the regex in this step, so no caller changes yet.

`tests/common/test_glob_equivalence.py` holds:

- a verbatim copy of today's `glob` as the oracle;
- a seeded generator of at least 10,000 pattern and path pairs;
- `test_the_matcher_agrees_with_the_old_glob_on_every_pair`, which compares the oracle with `Glob(...)`;
- `test_the_oracle_is_the_live_glob`, which checks that the copy builds the same regex text as `models.common.glob(p).pattern` for every generated pattern.

Seen red first: an `ImportError`, since `Glob` does not exist yet.

- Files: `Source/models/common.py`, `tests/common/test_glob_equivalence.py`
- Check: `P tests/common/test_glob_equivalence.py tests/drifter/test_patterns.py tests/ownership/test_ownership_model.py` → a last line with `passed` and no `failed`
- Trailer: `Step: 1/5`

### Step 2/5: Make glob return the matcher, delete the regex, and list every regex left

Two tests are written first and seen red:

- `tests/common/test_glob_cost.py`, red by its 5 s timeout. It defines `WORST_PATTERN` and the worst-case path on one line each. Each case runs in a child process started with `subprocess.run(..., timeout=5)` with `PYTHONPATH` set to the `Source/` folder beside the test file, so the child imports the checkout under test and never an installed copy, and the child prints `time.process_time()`. `test_the_worst_case_answers_in_under_a_second` asserts under 1 s. `test_an_ordinary_scope_answers_in_under_a_second` matches the default scope's patterns against a few thousand realistic paths and asserts under 1 s. A `TimeoutExpired` fails the test with a message that names the 5 s limit.
- `tests/test_regex_list.py`, red because `models/common.py`'s `re.compile` is not on its list. It works as `DESIGN.md` describes. It reports every unlisted use in one failure message, each named by file and line.

Then the code changes:

- `glob` returns `Glob(pattern)`, under the same `lru_cache`.
- The regex code and `import re` leave `models/common.py`.
- `rules.py` imports `Glob` beside `glob`. Its hint at `:22` becomes `list[tuple[Glob, Category]]`, and `import re` goes.
- `test_the_oracle_is_the_live_glob` is deleted, since the code it compared against is gone. The oracle copy and the agreement test stay.

- Files: `Source/models/common.py`, `Source/GitHub_Connector/rules.py`, `tests/common/test_glob_cost.py`, `tests/test_regex_list.py`, `tests/common/test_glob_equivalence.py`
- Check: `P tests/common/ tests/test_regex_list.py tests/drifter/test_patterns.py tests/ownership/test_ownership_model.py tests/connector/` → a last line with `passed` and no `failed`. If any skip line appears, its reason is `the fixture repository on GitHub cannot be reached` or `structural.schema.json is not written yet`.
- Trailer: `Step: 2/5`

### Step 3/5: Refuse a pattern over 256 characters

`"maxLength": 256` goes on `scope.schema.json`'s `include` and `exclude` items and on `ownership.schema.json`'s `pattern`.

`tests/drift/test_drift.py` gains `test_a_pattern_over_256_characters_is_invalid_models`. It is parametrized with ids `scope-include`, `scope-exclude`, `ownership-head` and `ownership-base`. The last one is an ownership.json at the base, whose message also names the base commit (OWN-1). Each case expects `INVALID_MODELS` and a message naming the file. The file also gains `test_a_pattern_of_256_characters_is_read`, a check with 256-character patterns in all three places that ends with a verdict.

Seen red first: the four cases fail, because no schema refuses them yet.

- Files: `Source/models/scope.schema.json`, `Source/models/ownership.schema.json`, `tests/drift/test_drift.py`
- Check: `P tests/drift/test_drift.py -k "256_characters"` → `5 passed`
- Trailer: `Step: 3/5`

### Step 4/5: Say it in the spec and the models

- Spec (R2): `docs/base/specifications.md` 3.2, after the glob paragraph's syntax sentence. It gains: "A pattern is at most 256 characters: a longer one in scope.json or ownership.json is INVALID_MODELS. The matcher uses no regex and answers in time at most the pattern's length times the path's."
- Models (R6), each line `DESIGN.md` lists under "Changes per model":
  - `dependency.md:93` gains `Glob`;
  - `behavior.md:80`'s When cell gains "a pattern in scope.json or ownership.json over 256 characters";
  - `models-folder.md:19` and `:49` become "patterns: mapping-v1.1.yaml glob, at most 256 characters".

- Files: `docs/base/specifications.md`, `docs/diagrams/dependency.md`, `docs/diagrams/behavior.md`, `docs/diagrams/models-folder.md`
- Check: `git grep -l "256 characters" -- docs/base/specifications.md docs/diagrams/behavior.md docs/diagrams/models-folder.md` → those three paths, and `git grep -c "Glob" -- docs/diagrams/dependency.md` → at least `1`
- Trailer: `Step: 4/5`

### Step 5/5: Record T31 as mitigated, the invariant as ruled, and W7-9 as built

`docs/diagrams/threat-model.md`:

- T31's countermeasure row gets the status "fully mitigated", with proof `tests/common/test_glob_cost.py` and `tests/test_regex_list.py`.
- Its threat row's code location becomes the new `Glob`.
- The threat profile moves T31 from "Not mitigated" to "Fully mitigated", recounting both rows from the profile that `main` holds when this step is built. The local branch `threat-model-t32-t05` also edits that profile.

`docs/invariants/INVARIANTS.md` gets INV-4 only as row E19-a is ruled, word for word and at the grade the ruling gives. If it is not ruled when this step is reached, the step stops (R1).

`docs/state/WORK-ITEMS.md`: the W7-9 row says built, with the local counts, awaiting CI.

- Files: `docs/diagrams/threat-model.md`, `docs/invariants/INVARIANTS.md`, `docs/state/WORK-ITEMS.md`
- Check: `P tests/test_threat_model.py` → a last line with `passed` and no `failed`, and `grep "^| T31 |" docs/diagrams/threat-model.md` → two rows, the second naming `fully mitigated` and `tests/common/test_glob_cost.py`
- Trailer: `Step: 5/5`

## Done criteria

Each line is a command and the output that means done. The auditor re-runs every line at HEAD. Commands run in Git Bash from the repository's root. `P` and `X` are as in Steps, and `B` is `$(git merge-base origin/main HEAD)`.

Baseline, the same for every Epic:

1. CI green: `gh run list --commit $(git rev-parse HEAD) --limit 1 --json conclusion --jq ".[0].conclusion"` → `success`
2. Spec lines updated: `git diff --stat main...HEAD -- docs/base/specifications.md` → one file changed, section 3.2's glob paragraph (Step 4)
3. No open row for this Epic: `git grep -n "E19" -- docs/decisions/OPEN-DECISIONS.md` → prints nothing
4. The human accepts. The one line that is the human's word and not a command: it comes after lines 1 to 3 and the Epic's own lines pass.

This Epic's own:

5. T31's worst case answers in under 1 s of CPU time, measured in the child, and so does an ordinary scope: `P tests/common/test_glob_cost.py` → `2 passed`
6. Restoring the old glob makes the timing test fail within 10 s, not hang: `T=$(mktemp -d)/old; git worktree add -q --detach "$T" HEAD && git -C "$T" checkout "$B" -- Source/models/common.py Source/GitHub_Connector/rules.py && (cd "$T" && s=$(date +%s); timeout 10 python -m pytest -q -p no:cacheprovider tests/common/test_glob_cost.py; echo "exit=$? seconds=$(( $(date +%s) - s ))"); git worktree remove --force "$T"` → a `FAILED tests/common/test_glob_cost.py::test_the_worst_case_answers_in_under_a_second` line whose message names the 5 s limit, then `exit=1` (not `124`) with `seconds` under 10
7. The side-by-side test agreed with the old glob before the old code was deleted: `S=$(git log --format=%H --grep="^Step: 1/5$" "$B"..HEAD); git show "$S:Source/models/common.py" | grep -c "re.compile"; T=$(mktemp -d)/s1; git worktree add -q --detach "$T" "$S" && (cd "$T" && python -m pytest -q -p no:cacheprovider tests/common/test_glob_equivalence.py | tail -1); git worktree remove --force "$T"` → `1`, then a last line `2 passed`
8. It still agrees at HEAD: `P tests/common/test_glob_equivalence.py` → `1 passed`
9. The meanings are pinned and green: `P tests/drifter/test_patterns.py tests/ownership/test_ownership_model.py` → a last line with `passed` and no `failed`, and `git diff --stat "$B" HEAD -- tests/drifter/test_patterns.py tests/ownership/test_ownership_model.py` → prints nothing
10. All goldens are byte-identical: `git diff --stat "$B" HEAD -- docs/contract/` → prints nothing, and `P tests/connector/test_golden.py tests/connector/test_model_golden.py` → a last line with `passed` and no `failed` (in CI, line 1, the fixture repository is reachable; a local skip carries the reason `the fixture repository on GitHub cannot be reached`)
11. Every use of `re` in `Source/` is on the list: `P tests/test_regex_list.py` → `1 passed`, and `git grep -nE "^\s*(import re\b|from re import)|\bre\.(compile|match|search|fullmatch|sub|split|findall|finditer|escape)\b" -- Source/models/common.py Source/GitHub_Connector/rules.py` → prints nothing
12. A new use of `re` that is not on the list turns the test red, whatever its name: `T=$(mktemp -d)/plant; git worktree add -q --detach "$T" HEAD && printf '\nimport re as _r\n_X = _r.compile("x")\n' >> "$T/Source/models/common.py" && printf '\nfrom re import search as _s\n_Y = _s("x", "y")\n' >> "$T/Source/drifter/report.py" && (cd "$T" && python -m pytest -q -p no:cacheprovider tests/test_regex_list.py; echo "exit=$?"); git worktree remove --force "$T"` → one `FAILED` line whose message names both `models/common.py` and `drifter/report.py`, then `exit=1`. CI runs `pytest` on every push (`.github/workflows/ci.yml`), so such a use turns CI red.
13. The length rule answers `INVALID_MODELS`: `P tests/drift/test_drift.py -k "256_characters"` → `5 passed`
14. The callers are unchanged: `git diff --stat "$B" HEAD -- Source/drifter/check.py Source/Frontend/model_viewer.py` → prints nothing
15. The models say it: `git grep -l "256 characters" -- docs/diagrams/behavior.md docs/diagrams/models-folder.md` → both paths, and `git grep -n "Glob" -- docs/diagrams/dependency.md` → the `models` row
16. T31 is recorded as mitigated: `grep "^| T31 |" docs/diagrams/threat-model.md` → its countermeasure row says `fully mitigated` and names `tests/common/test_glob_cost.py`, and `P tests/test_threat_model.py` → a last line with `passed` and no `failed`
17. The exact attack inputs appear in the timing test only: `git grep -l -F "$(sed -n 's/^WORST_PATTERN = r\{0,1\}"\(.*\)"$/\1/p' tests/common/test_glob_cost.py)"` → `tests/common/test_glob_cost.py` only, unless the answer to Open question 2 keeps the copy in `docs/diagrams/threat-model.md`
18. The whole suite is green: `P X` → a last line with `passed` and no `failed` or `error`; every skip line carries one of the reasons `the fixture repository on GitHub cannot be reached`, `structural.schema.json is not written yet`, `a symlink test: not on Windows, proven in CI` or `a junction test: Windows only`
19. Imports and lint hold: `ruff check` → `All checks passed!`, and `PYTHONPATH=Source lint-imports` → every contract `KEPT`
20. INVARIANTS holds what E19-a ruled: `grep -n "^| INV-4" docs/invariants/INVARIANTS.md` → the ruled row word for word, or nothing if the ruling was not to add one

## Open questions

1. A proposed ownership rule can break the new limit. `propose_ownership` writes `literal(path)` (`Source/models/ownership_model.py:115`). A path whose escaped form is over 256 characters, legal in git, gives an `ownership.json` that `drifter init` writes and the next check refuses as `INVALID_MODELS`. What should happen? Options: raise the limit (for example 4096) and accept a slower worst case for long patterns; keep 256 and have `propose_ownership` leave such a path out, or own its folder instead; or keep 256 and accept the edge case. Open: no file answers it (spec 3.2 at `docs/base/specifications.md:329-333` says only that init proposes exact paths, and no `RULED/` id sets a path or pattern length); the human's call, needs a row in `docs/decisions/OPEN-DECISIONS.md`. It blocks Step 3, since the limit's value is the answer. Row added: E19-b.
2. The exact attack inputs are already on `main`. T31's threat row in `docs/diagrams/threat-model.md` quotes the exact pattern and the file-name length. The brief says they belong in the timing test only. Does Step 5 replace them in that row with a pointer to `tests/common/test_glob_cost.py`? Open: no file answers it; the instruction that the inputs live in the timing test only is in the human's brief, not on disk, and `docs/diagrams/threat-model.md:297` still quotes the pattern. The human's call, needs a row in `docs/decisions/OPEN-DECISIONS.md`. It blocks Step 5 and Done 17. Row added: E19-c.
3. How slow may an ordinary scope get? The card wants the timing test to check that "a normal check is not noticeably slower". The draft's check is the default scope's patterns against a few thousand paths in under 1 s of CPU time in the child. Is that bound what the card means, or is a comparison with the old regex wanted? Open: "not noticeably slower" is on the step card only, which is not on disk, and neither the spec nor a `RULED/` id sets a speed bound for matching. The human's call, needs a row in `docs/decisions/OPEN-DECISIONS.md`. It blocks Step 2. Row added: E19-d.
4. The INVARIANTS row. Adding "outside input never reaches a backtracking regex", checked by `tests/common/test_glob_cost.py` and `tests/test_regex_list.py`, is the human's call: row E19-a in `docs/decisions/OPEN-DECISIONS.md`. Has its row: E19-a (`docs/decisions/OPEN-DECISIONS.md`, added at `fb15b36`), blocking Step 5 only.
5. The regex-list test reads `re` only. Other regex-backed APIs exist: `fnmatch`, `pathlib`'s `glob` and `match`, and jsonschema's `pattern` keyword. Today `Source/` passes them no outside input: `GitHub_Connector/course.py:134` is `rglob("*.py")` on a fixed pattern, and no schema uses `pattern`. Is the list's scope, `re` only, enough for the invariant? The facts hold: `grep -rnE "fnmatch|\.rglob\(|\.glob\(" Source --include=*.py` finds only `Source/GitHub_Connector/course.py:134`, `rglob("*.py")` on a fixed pattern; no schema in `Source/models/*.schema.json` uses the `pattern` keyword (the one `"pattern"` at `Source/models/ownership.schema.json:21` is a property name). Whether the invariant's wording covers only `re` is part of E19-a's wording, so it is the human's call: needs a row of its own, or a sentence added to row E19-a, in `docs/decisions/OPEN-DECISIONS.md`. Added as a sentence to row E19-a.

## Review

REVISE · design-reviewer at fb15b36 · 2026-12-08

What holds. The filled-copy check prints nothing for `EPIC.md` and `DESIGN.md` (`docs/templates/README.md:14`). Every step names its files, a check with its output and its trailer. Every Done line but 4 is a command with an expected output. `DESIGN.md` exists, as the Epic changes models in `docs/diagrams/` and proposes an invariant. Nothing contradicts a higher level: the length rule fits the contract's meaning of the code, "INVALID_MODELS: a /models file fails its schema" (`docs/contract/pod-contract.openapi.yml:376`), and the shared matcher stays as phase4.md Q3 says (`docs/base/phase4.md:182-197`). Every cited path exists, and `git diff --stat 6baa3b5 fb15b36` touches no cited file outside `docs/`. These cites hold: `Source/models/common.py:7`, `:61-63`, `:66-93`; `Source/GitHub_Connector/rules.py:6`, `:15`, `:22`, `:41-45`, `:66`; `Source/drifter/check.py:83`, `:241-252`, `:338-344`, `:366`, `:392`, `:438`, `:465`, `:569-577`; `Source/Frontend/model_viewer.py:699-707`; `Source/models/ownership_model.py:115`; `pyproject.toml:31`; `.github/workflows/ci.yml:25` (3.12.16); `docs/diagrams/dependency.md:64`, `:93`; `behavior.md:80`, `:156`; `models-folder.md:19`, `:49`; `data-flow.md:31`; `docs/base/specifications.md:329-333`; `docs/diagrams/threat-model.md:297`, `:346`, `:365`. The `DESIGN.md` premises hold when their commands are run: the `re` grep finds the five uses outside `glob` plus `rules.py`'s type-only `re.Pattern`, with no `from re import` and no `import re as`; the `.pattern`/`fullmatch`/`.search(` grep finds only `OwnershipRule.pattern`; neither schema has `maxLength`; the goldens are the two `docs/contract/` files; the matcher's token semantics match the regex `glob` builds today. Done 11's `git grep` works and prints the four `common.py` lines and `rules.py:6` today. Today's whole suite, `P X` on Windows with Python 3.13.13: `656 passed, 6 skipped, 1 deselected`, every skip "a symlink test: not on Windows, proven in CI".

What must change for RATIFY:

- Open questions 1, 2, 3 and 5 have no sourced answer and no row in `docs/decisions/OPEN-DECISIONS.md`. Only E19-a, for question 4, exists. Each needs a row, or question 5 a sentence added to E19-a, before RATIFY. Question 1 sets the limit that Step 3 builds. Question 2 decides Step 5's edit to `threat-model.md:297` and Done 17. Question 3 decides Step 2's second timing case.
- When question 2 is ruled, Done 17 must give a single expected output. Today it reads "... only, unless the answer to Open question 2 keeps the copy", so the auditor cannot tell what passes.
- Minor, fix in the same revision: the unvalidated-scope cite is `Source/drifter/check.py:165-169`, not `:165-168`. "reads a scope nothing has validated" is line 169. It appears in Relies on and in `DESIGN.md`'s intended structure and premises.

Recommended, not blocking:

- Step 2 should say how the timing test's child finds `models`. Nothing installs it in CI (`ci.yml` installs `requirements.txt` and `requirements-dev.txt` only), and `tests/conftest.py` puts `Source/` on the path for the parent only. The child should get `PYTHONPATH` set to the `Source/` beside the test file. Otherwise, under `pip install -e .`, Done 6's worktree child can import the main checkout's matcher instead of the restored old glob.
