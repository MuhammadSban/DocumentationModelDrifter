# E19: A linear-time glob matcher

Status: closed · Owner: Kaan Kanadasi, with Claude (Opus 5.5)
Closed 2026-12-08: a fresh auditor passed Done 1 and 5 to 21 at `9817386`, the head of PR #78 (CI run 48089919239); Done 2 and 3 pass at `95babb5`, after local `main` was brought up to `origin/main` and the human filed E19-a to E19-d, and the human accepted on 2026-12-08.

W-row: W7-9 in `docs/state/WORK-ITEMS.md` · Branch: `E19-linear-time-glob`

## Goal

When this Epic closes, `models.common.glob` matches with our own matcher and no regex, so a hostile pattern can no longer freeze the process. This closes threat T31 (`docs/diagrams/threat-model.md`), Phase 6 build order step 7.9, a release gate.

The problem today. `glob` (`Source/models/common.py:66-93`) rewrites a pattern into a backtracking regex. An attacker controls both the pattern (`scope.json` include and exclude, `ownership.json` patterns) and the file name (a file in their public repository). With both, they can make `re` backtrack for minutes. `re` holds the interpreter lock, so neither the 80 s deadline nor step 5.1 can stop it. `glob` is reached by `in_scope` and the ownership `_match` (`Source/drifter/check.py:241-252`, `:338-344`), by `/models/view` (`Source/Frontend/model_viewer.py:699-707`) and by `mapping-v1.1.yaml`'s patterns (`Source/GitHub_Connector/rules.py:41-45`, `:66`). That covers the hosted service, the CLI and the Action.

After this Epic:

- `glob(pattern)` keeps its name, its cache and every meaning it has today. It returns a `Glob` whose `.match(path)` gives `True` or `None`.
- A pattern with no wildcard matches by string equality. Any other pattern fills a table of (token, path position) answers, one row per token, each row held as one integer. That takes at most len(pattern) × (len(path) + 1) cells, a row at a time.
- The callers do not change. `rules.py`'s type hint changes from `re.Pattern` to `Glob`.
- A pattern over 4096 characters in `scope.json` or `ownership.json` is `INVALID_MODELS`, through the schema check that already runs. This is a second guard only.
- Three new tests keep the fix in place: a side-by-side test against the old regex, a timing test that cannot hang CI, and a list of every regex in `Source/`.

Adopters and the hosted service need this before the tag.

Out of scope, from the card: a process with a CPU limit per check, a staged rollout, the third-party `regex` module, RE2, atomic groups and a match timeout. Also out of scope: `docs/decisions/RULED/`, `docs/contract/`, `E08-javascript-extraction` and the W5-3-JS lines.

The design is in `DESIGN.md`. The human's decisions of 2026-12-08, given in the session and recorded as answered rows E19-a to E19-d in `docs/decisions/OPEN-DECISIONS.md`:

- **E19-a:** add INV-4 at DEFERRED.
- **E19-b:** the limit is 4096, matched by the bit-row matcher, with a timing case at the limit.
- **E19-c:** T31's row points to the timing test instead of quoting the inputs.
- **E19-d:** an ordinary check stays under 1 s of CPU on fixed inputs, which the literal fast path makes possible.

## Relies on

Everything this Epic reads or changes, found by looking before the steps are written. Line numbers are at `origin/main` `6baa3b5`.

- Code:
  - `Source/models/common.py` (changes: `glob` at `:66-93` and `import re` at `:7`; reads: `literal` at `:61-63`, which is unchanged).
  - `Source/GitHub_Connector/rules.py` (changes: `import re` at `:6`, the type hint at `:22`, the import at `:15`).
  - `Source/models/scope.schema.json` and `Source/models/ownership.schema.json` (change: `maxLength`).
  - `Source/drifter/check.py` (reads, unchanged: `in_scope` and `_matches` at `:241-252`, `_match` at `:338-344`, the `_schema_rule` calls at `:366`, `:392`, `:438`, `:465`, `_schema_rule` at `:569-577`, `DEFAULT_SCOPE`, and the unvalidated scope of the console's page at `:165-169`).
  - `Source/Frontend/model_viewer.py` (reads, unchanged: `_is_code` at `:699-707`).
  - `Source/models/ownership_model.py` (reads: `literal(path)` as a proposed pattern at `:115`, which fits the 4096 limit for a real path, E19-b).
  - Every other file under `Source/` with a use of `re` (reads: `GitHub_Connector/analysis.py:34-35`, `GitHub_Connector/runs.py:14`, `Tester/api.py:22`, `drifter/report.py:228`).
  - `docs/contract/mapping-v1.1.yaml` (reads, unchanged).
- Tests:
  - `tests/drifter/test_patterns.py` and `tests/ownership/test_ownership_model.py` (read: must stay green and unedited).
  - `tests/drift/test_drift.py` (changes: new cases appended).
  - `tests/connector/test_golden.py` and `tests/connector/test_model_golden.py` (read).
  - `tests/test_threat_model.py` (reads: must stay green).
  - New: `tests/drifter/test_glob_equivalence.py`, `tests/drifter/test_glob_cost.py` and `tests/test_regex_list.py`.
  - `pyproject.toml` (reads: `addopts = "-rfEs"` at `:31`).
- Models:
  - `docs/diagrams/dependency.md` (changes: `models.common`'s public names at `:93`; reads: layer 4 at `:64`, where no edge changes).
  - `docs/diagrams/behavior.md` (changes: the "No verdict" row at `:80`; reads: the no-verdict premise at `:156`).
  - `docs/diagrams/models-folder.md` (changes: the `scope.json` and `ownership.json` classes at `:19` and `:49`).
  - `docs/diagrams/data-flow.md` (reads, unchanged: `read_sources` already "reads and validates the 4 files in /models" at `:31`).
  - `docs/diagrams/model-seam.md` (reads, unchanged).
  - At level 8: `docs/diagrams/threat-model.md` (changes: T31's threat row at `:297`, which stops quoting the inputs (E19-c), its countermeasure row at `:346`, and the threat profile's counts).
- Spec: `docs/base/specifications.md` (changes: section 3.2's glob paragraph, `:329-333`). `docs/base/structure.md` (reads: no line names the glob).
- Rulings: none under `RULED/` names the glob. The meaning of a pattern is phase4.md Q3, as cited by the spec at 3.2 and by `glob`'s own comment. The human's answers E19-a to E19-d (above).
- Invariants:
  - INV-1 (reads: goldens byte-identical).
  - INV-3 (reads: `rules.py`'s import of `Glob` comes from `models.common`, already imported).
  - INV-4 (new, E19-a: "Outside input never reaches a backtracking regex", at DEFERRED).
  - INV-2 is untouched.
- State: `docs/state/WORK-ITEMS.md` (changes: the W7-9 row in Wave 7).

## Steps

One commit per step, made after the step's check passes.

Conventions used below:

- `P` stands for `python -m pytest -q -p no:cacheprovider`, run in the environment of `CLAUDE.md`'s Commands.
- `X` stands for `--deselect tests/drifter/test_cli.py::test_a_closed_stdout_exits_2_with_one_line`, which fails on main on Windows and is not this Epic's.
- Skip lines are matched by reason, never counted.
- Every new test is written first and seen red before the code that makes it pass.

### Step 1/5: Add the matcher beside the old glob, and prove they agree

Built at `eadba90` with the test at `tests/common/test_glob_equivalence.py`; Step 2 moves it to `tests/drifter/`.

`Source/models/common.py` gains `class Glob`: the tokens, the literal fast path and the bit rows, as `DESIGN.md` describes. Every bit operation carries a comment in the house format saying what it does to the table row. `glob` still returns the regex in this step, so no caller changes yet.

`tests/drifter/test_glob_equivalence.py` holds a verbatim copy of today's `glob` as the oracle, and three tests:

- `test_the_matcher_agrees_on_short_pairs`: 50,000 pairs, patterns up to 8 characters, paths up to 12, seed 19.
- `test_the_matcher_agrees_on_long_pairs`: 10,000 pairs, patterns up to 64 characters, paths up to 256, seed 1964.
- `test_the_oracle_is_the_live_glob`, which checks that the copy builds the same regex text as `models.common.glob(p).pattern` for every generated pattern.

The two batches share one alphabet: `a`, `b`, `/`, `.`, a newline, `*`, `?` and `\`. Each pair must get the same answer from the oracle and from `Glob`, with zero disagreements, and each test's failure message lists the first disagreeing pairs.

Seen red first: an `ImportError`, since `Glob` does not exist yet.

- Files: `Source/models/common.py`, `tests/drifter/test_glob_equivalence.py`
- Check: `P tests/drifter/test_glob_equivalence.py tests/drifter/test_patterns.py tests/ownership/test_ownership_model.py` → a last line with `passed` and no `failed`
- Trailer: `Step: 1/5`

### Step 2/5: Make glob return the matcher, delete the regex, and list every regex left

Two tests are written first and seen red.

`tests/drifter/test_glob_cost.py`, red by its 5 s timeout:

- It defines `WORST_PATTERN` and the worst-case path on one line each.
- Each case runs in a child process started with `subprocess.run(..., timeout=5)`. The child gets `PYTHONPATH` set to the `Source/` beside the test file, so it imports the checkout under test and never an installed copy. The child prints `time.process_time()` for each case.
- `test_the_worst_cases_answer_in_under_a_second` runs, in one child, T31's worst case and four worst cases at the limit. Each limit case is a 4096-character pattern built from `*`, `?`, `/`, `**/` and literals, matched against a 4096-character path of its own shape. Each case's time must be under 1 s.
- `test_an_ordinary_check_answers_in_under_a_second` is E19-d. It matches the larger scope `default_scope()` returns (`Source/drifter/check.py:255-261`: the Python and JavaScript include patterns, plus `tests/**`, `**/node_modules/**`, `**/vendor/**` and `**/third_party/**`), taken in the child from `default_scope(["a.js"])` so the test uses the code's own patterns, plus 200 `literal()` rules against 5,000 paths from a fixed seed, with depth 1 to 8 and names up to 40 characters. Every pattern meets every path, path by path. The total must be under 1 s.
- A `TimeoutExpired` fails the test with a message that names the 5 s limit.

`tests/test_regex_list.py`, red because `models/common.py`'s `re.compile` is not on its list. It works as `DESIGN.md` describes.

Then the code changes:

- `glob` returns `Glob(pattern)`, under the same `lru_cache`.
- The regex code and `import re` leave `models/common.py`.
- `rules.py` imports `Glob` beside `glob`. Its hint at `:22` becomes `list[tuple[Glob, Category]]`, and `import re` goes.
- `test_the_oracle_is_the_live_glob` is deleted, since the code it compared against is gone. The oracle copy and both batches stay.
- `git mv tests/common/test_glob_equivalence.py tests/drifter/test_glob_equivalence.py`, and the new timing file goes to `tests/drifter/` too. They live in `tests/drifter/`, next to `tests/drifter/test_patterns.py`, not in `tests/common/`: the /tester page runs `tests/common/` on the hosted server as its "Shared tests" group (`Source/Tester/unit_tests.py:15-20`).

- Files: `Source/models/common.py`, `Source/GitHub_Connector/rules.py`, `tests/drifter/test_glob_cost.py`, `tests/test_regex_list.py`, `tests/drifter/test_glob_equivalence.py` (moved from `tests/common/test_glob_equivalence.py`)
- Check: `P tests/common/ tests/drifter/test_glob_equivalence.py tests/drifter/test_glob_cost.py tests/test_regex_list.py tests/drifter/test_patterns.py tests/ownership/test_ownership_model.py tests/connector/` → a last line with `passed` and no `failed`. If any skip line appears, its reason is `the fixture repository on GitHub cannot be reached` or `structural.schema.json is not written yet`.
- Trailer: `Step: 2/5`

### Step 3/5: Refuse a pattern over 4096 characters

`"maxLength": 4096` goes on `scope.schema.json`'s `include` and `exclude` items and on `ownership.schema.json`'s `pattern`.

`tests/drift/test_drift.py` gains two tests:

- `test_a_pattern_over_4096_characters_is_invalid_models`, parametrized with ids `scope-include`, `scope-exclude`, `ownership-head` and `ownership-base`. The last is an ownership.json at the base, whose message also names the base commit (OWN-1). Each case expects `INVALID_MODELS` and a message naming the file.
- `test_a_pattern_of_4096_characters_is_read`: a check with 4096-character patterns in all three places that ends with a verdict.

Seen red first: the four cases fail, because no schema refuses them yet.

- Files: `Source/models/scope.schema.json`, `Source/models/ownership.schema.json`, `tests/drift/test_drift.py`
- Check: `P tests/drift/test_drift.py -k "4096_characters"` → a last line starting `5 passed`
- Trailer: `Step: 3/5`

### Step 4/5: Say it in the spec and the models

Spec (R2): `docs/base/specifications.md` 3.2 gains, after the glob paragraph's syntax sentence: "A pattern is at most 4096 characters: a longer one in scope.json or ownership.json is INVALID_MODELS. The matcher uses no regex and answers in time at most the pattern's length times the path's."

Models (R6), each line `DESIGN.md` lists under "Changes per model":

- `dependency.md:93` gains `Glob`.
- `behavior.md:80`'s When cell gains "a pattern in scope.json or ownership.json over 4096 characters".
- `models-folder.md:19` and `:49` become "patterns: mapping-v1.1.yaml glob, at most 4096 characters".

- Files: `docs/base/specifications.md`, `docs/diagrams/dependency.md`, `docs/diagrams/behavior.md`, `docs/diagrams/models-folder.md`
- Check: `git grep -l "4096 characters" -- docs/base/specifications.md docs/diagrams/behavior.md docs/diagrams/models-folder.md && git grep -c "Glob" -- docs/diagrams/dependency.md` → the three paths, then `docs/diagrams/dependency.md:N` with N at least 1
- Trailer: `Step: 4/5`

### Step 5/5: Record T31 as mitigated, add INV-4, and mark W7-9 built

`docs/diagrams/threat-model.md`:

- T31's threat row (`:297`) no longer quotes the attack pattern or the file-name length. It says "the exact inputs are kept in `tests/drifter/test_glob_cost.py`" and keeps the measured times (E19-c). Its code location becomes the new `Glob`.
- T31's countermeasure row (`:346`) gets the status "fully mitigated", with proof `tests/drifter/test_glob_cost.py` and `tests/test_regex_list.py`.
- The threat profile moves T31 from "Not mitigated" to "Fully mitigated". Both rows are recounted from the profile that `main` holds when this step is built, since the local branch `threat-model-t32-t05` also edits that profile.

`docs/invariants/INVARIANTS.md` gains INV-4 as E19-a words it, at DEFERRED. The Check cell names the two tests and says that a scratch-branch CI run, pushed on the human's word, promotes it.

`docs/state/WORK-ITEMS.md`: the W7-9 row says built, with the local counts, awaiting CI.

- Files: `docs/diagrams/threat-model.md`, `docs/invariants/INVARIANTS.md`, `docs/state/WORK-ITEMS.md`
- Check: `P tests/test_threat_model.py && grep "^| T31 |" docs/diagrams/threat-model.md` → a pytest last line with `passed` and no `failed`, then T31's two rows, the second naming `fully mitigated` and `tests/drifter/test_glob_cost.py`
- Trailer: `Step: 5/5`

## Done criteria

Each line is a command and the output that means done. The auditor re-runs every line at HEAD. Commands run in Git Bash from the repository's root. `P` and `X` are as in Steps, and `B` is `$(git merge-base origin/main HEAD)`.

Baseline, the same for every Epic:

1. CI green: `gh run list --commit $(git rev-parse HEAD) --limit 1 --json conclusion --jq ".[0].conclusion"` → `success`
2. Spec lines updated: `git diff --stat main...HEAD -- docs/base/specifications.md` → one file changed, section 3.2's glob paragraph (Step 4)
3. No open row for this Epic: `git grep -n "E19" -- docs/decisions/OPEN-DECISIONS.md` → prints nothing. Rows E19-a to E19-d are answered but stay in the file until the human files them under `RULED/`; then the whole section "A linear-time glob matcher (build order step 7.9)" leaves the file, its heading, Detail line, which names E19, and table included. That is the human's write, not a step of this Epic, and it comes before line 4.
4. The human accepts. The one line that is the human's word and not a command: it comes after lines 1 to 3 and the Epic's own lines pass.

This Epic's own:

5. The worst cases and an ordinary check answer in under 1 s of CPU time each, measured in the child: `P tests/drifter/test_glob_cost.py` → a last line starting `2 passed`
6. Restoring the old glob makes the timing test fail within 10 s, not hang: `T=$(mktemp -d)/old; git worktree add -q --detach "$T" HEAD && git -C "$T" checkout "$B" -- Source/models/common.py Source/GitHub_Connector/rules.py && (cd "$T" && s=$(date +%s); timeout 10 python -m pytest -q -p no:cacheprovider tests/drifter/test_glob_cost.py -k worst_cases; echo "exit=$? seconds=$(( $(date +%s) - s ))"); git worktree remove --force "$T"` → a `FAILED tests/drifter/test_glob_cost.py::test_the_worst_cases_answer_in_under_a_second` line whose message names the 5 s limit, then `exit=1` (not `124`) with `seconds` under 10
7. The side-by-side test agreed with the old glob, in both batches, before the old code was deleted: `S=$(git log --format=%H --grep="^Step: 1/5$" "$B"..HEAD | tail -1); git show "$S:Source/models/common.py" | grep -c "re.compile"; T=$(mktemp -d)/s1; git worktree add -q --detach "$T" "$S" && (cd "$T" && python -m pytest -q -p no:cacheprovider tests/common/test_glob_equivalence.py | tail -1); git worktree remove --force "$T"` (at the Step 1 commit the file is still at `tests/common/`, where Step 1 built it; Step 2 moves it) → `1`, then a last line starting `3 passed`
8. It still agrees at HEAD, in both batches: `P tests/drifter/test_glob_equivalence.py` → a last line starting `2 passed`
9. The meanings are pinned and green: `P tests/drifter/test_patterns.py tests/ownership/test_ownership_model.py` → a last line with `passed` and no `failed`, and `git diff --stat "$B" HEAD -- tests/drifter/test_patterns.py tests/ownership/test_ownership_model.py` → prints nothing
10. All goldens are byte-identical: `git diff --stat "$B" HEAD -- docs/contract/` → prints nothing, and `P tests/connector/test_golden.py tests/connector/test_model_golden.py` → a last line with `passed` and no `failed`. In CI, line 1, the fixture repository is reachable; a local skip carries the reason `the fixture repository on GitHub cannot be reached`.
11. Every use of `re` in `Source/` is on the list: `P tests/test_regex_list.py` → a last line starting `1 passed`, and `git grep -nE "^\s*(import re\b|from re import)|\bre\.(compile|match|search|fullmatch|sub|split|findall|finditer|escape)\b" -- Source/models/common.py Source/GitHub_Connector/rules.py` → prints nothing
12. A new use of `re` that is not on the list turns the test red, whatever its name: `T=$(mktemp -d)/plant; git worktree add -q --detach "$T" HEAD && printf '\nimport re as _r\n_X = _r.compile("x")\n' >> "$T/Source/models/common.py" && printf '\nfrom re import search as _s\n_Y = _s("x", "y")\n' >> "$T/Source/drifter/report.py" && (cd "$T" && python -m pytest -q -p no:cacheprovider tests/test_regex_list.py; echo "exit=$?"); git worktree remove --force "$T"` → one `FAILED` line whose message names both `models/common.py` and `drifter/report.py`, then `exit=1`. CI runs `pytest` on every push (`.github/workflows/ci.yml`), so such a use turns CI red.
13. The length rule answers `INVALID_MODELS`: `P tests/drift/test_drift.py -k "4096_characters"` → a last line starting `5 passed`
14. The callers are unchanged: `git diff --stat "$B" HEAD -- Source/drifter/check.py Source/Frontend/model_viewer.py` → prints nothing
15. The models say it: `git grep -l "4096 characters" -- docs/diagrams/behavior.md docs/diagrams/models-folder.md` → both paths, and `git grep -n "Glob" -- docs/diagrams/dependency.md` → the `models` row
16. T31 is recorded as mitigated: `grep "^| T31 |" docs/diagrams/threat-model.md` → its countermeasure row says `fully mitigated` and names `tests/drifter/test_glob_cost.py`, and `P tests/test_threat_model.py` → a last line with `passed` and no `failed`
17. The exact attack inputs appear in the timing test only: `git grep -l -F "$(sed -n 's/^WORST_PATTERN = r\{0,1\}"\(.*\)"$/\1/p' tests/drifter/test_glob_cost.py)"` → `tests/drifter/test_glob_cost.py` only
18. The whole suite is green: `P X` → a last line with `passed` and no `failed` or `error`. Every skip line carries one of the reasons `the fixture repository on GitHub cannot be reached`, `structural.schema.json is not written yet`, `a symlink test: not on Windows, proven in CI` or `a junction test: Windows only`.
19. Imports and lint hold: `ruff check` → `All checks passed!`, and `PYTHONPATH=Source lint-imports` → every contract `KEPT`
20. INV-4 is in INVARIANTS as E19-a words it: `grep -n "^| INV-4" docs/invariants/INVARIANTS.md` → one row, "Outside input never reaches a backtracking regex", grade `DEFERRED`, naming `tests/drifter/test_glob_cost.py` and `tests/test_regex_list.py`
21. Every bit operation of the matcher is commented: `sed -n '/^class Glob/,/^[^ #]/p' Source/models/common.py | grep -nP "\x3c\x3c|\x3e\x3e| & | \| |\^|~| \+ "` (the `sed` keeps only the body of `class Glob`; the hex escapes stand for the shift operators; the pattern catches every shift, AND, OR, XOR, NOT and addition) → every printed line that operates on a row or a mask holds, or directly follows, a comment in the house format (`# verb ...`) that says what the operation does to the table row. Lines doing index arithmetic in the tokenizer, such as `i + 1`, are exempt. The auditor checks this by reading the printed lines.

## Open questions

1. A proposed ownership rule can break the length limit: `propose_ownership` writes `literal(path)` (`Source/models/ownership_model.py:115`). Answered by the human, 2026-12-08, row E19-b: the limit is 4096, met by the bit-row matcher, with a timing case at the limit.
2. The exact attack inputs are quoted at `docs/diagrams/threat-model.md:297`. Answered by the human, 2026-12-08, row E19-c: Step 5 replaces them with a pointer to `tests/drifter/test_glob_cost.py`.
3. What bound shows that an ordinary check is not noticeably slower? Answered by the human, 2026-12-08, row E19-d: the larger scope `default_scope()` returns, with JavaScript (`Source/drifter/check.py:255-261`), plus 200 `literal()` rules against 5,000 paths of depth 1 to 8 and names up to 40 characters, under 1 s of CPU time in the child. The literal fast path was approved to meet it: 0.19 s on the prototype, against 18.6 s without.
4. Is INV-4 added? Answered by the human, 2026-12-08, row E19-a: yes, at DEFERRED, promoted after a scratch-branch CI proof on the human's word.
5. Does the regex list cover `re` only? Answered with E19-a: yes. The row's text says that `fnmatch`, `pathlib`'s globbing and jsonschema's `pattern` get no outside input today.

## Review

REVISE · design-reviewer at fb15b36 · 2026-12-08

What holds. The filled-copy check prints nothing for `EPIC.md` and `DESIGN.md` (`docs/templates/README.md:14`). Every step names its files, a check with its output and its trailer. Every Done line but 4 is a command with an expected output. `DESIGN.md` exists, as the Epic changes models in `docs/diagrams/` and proposes an invariant. Nothing contradicts a higher level: the length rule fits the contract's meaning of the code, "INVALID_MODELS: a /models file fails its schema" (`docs/contract/pod-contract.openapi.yml:376`), and the shared matcher stays as phase4.md Q3 says (`docs/base/phase4.md:182-197`). Every cited path exists, and `git diff --stat 6baa3b5 fb15b36` touches no cited file outside `docs/`. These cites hold: `Source/models/common.py:7`, `:61-63`, `:66-93`; `Source/GitHub_Connector/rules.py:6`, `:15`, `:22`, `:41-45`, `:66`; `Source/drifter/check.py:83`, `:241-252`, `:338-344`, `:366`, `:392`, `:438`, `:465`, `:569-577`; `Source/Frontend/model_viewer.py:699-707`; `Source/models/ownership_model.py:115`; `pyproject.toml:31`; `.github/workflows/ci.yml:25` (3.12.16); `docs/diagrams/dependency.md:64`, `:93`; `behavior.md:80`, `:156`; `models-folder.md:19`, `:49`; `data-flow.md:31`; `docs/base/specifications.md:329-333`; `docs/diagrams/threat-model.md:297`, `:346`, `:365`. The `DESIGN.md` premises hold when their commands are run: the `re` grep finds the five uses outside `glob` plus `rules.py`'s type-only `re.Pattern`, with no `from re import` and no `import re as`; the `.pattern`/`fullmatch`/`.search(` grep finds only `OwnershipRule.pattern`; neither schema has `maxLength`; the goldens are the two `docs/contract/` files; the matcher's token semantics match the regex `glob` builds today. Done 11's `git grep` works and prints the four `common.py` lines and `rules.py:6` today. Today's whole suite, `P X` on Windows with Python 3.13.13: `656 passed, 6 skipped, 1 deselected`, every skip "a symlink test: not on Windows, proven in CI".

What must change for RATIFY:

- Open questions 1, 2, 3 and 5 have no sourced answer and no row in `docs/decisions/OPEN-DECISIONS.md`. Only E19-a, for question 4, exists. Each needs a row, or question 5 a sentence added to E19-a, before RATIFY. Question 1 sets the limit that Step 3 builds. Question 2 decides Step 5's edit to `threat-model.md:297` and Done 17. Question 3 decides Step 2's second timing case.
- When question 2 is ruled, Done 17 must give a single expected output. Today it reads "... only, unless the answer to Open question 2 keeps the copy", so the auditor cannot tell what passes.
- Minor, fix in the same revision: the unvalidated-scope cite is `Source/drifter/check.py:165-169`, not `:165-168`. "reads a scope nothing has validated" is line 169. It appears in Relies on and in `DESIGN.md`'s intended structure and premises.

Recommended, not blocking:

- Step 2 should say how the timing test's child finds `models`. Nothing installs it in CI (`ci.yml` installs `requirements.txt` and `requirements-dev.txt` only), and `tests/conftest.py` puts `Source/` on the path for the parent only. The child should get `PYTHONPATH` set to the `Source/` beside the test file. Otherwise, under `pip install -e .`, Done 6's worktree child can import the main checkout's matcher instead of the restored old glob.

REVISE · design-reviewer at 5933824 · 2026-12-08

What holds.

- The earlier REVISE's findings are all addressed. Open questions 1 to 5 each end with a sourced answer: rows E19-b, E19-c, E19-d and E19-a, all marked answered by the human (`docs/decisions/OPEN-DECISIONS.md:35-38`). Question 5 is answered by E19-a's own text. Done 17 now gives one expected output. The cite is now `check.py:165-169`, and line 169 says "reads a scope nothing has validated". Step 2 and `DESIGN.md:102` now set the child's `PYTHONPATH` to the `Source/` beside the test file.
- The filled-copy check prints nothing for both files (`docs/templates/README.md:14`).
- `git diff --stat 6baa3b5 HEAD` touches only `docs/`, so the code cites the earlier run checked still hold. Re-read at HEAD: `common.py:7`, `:61-63`, `:66-93`; `rules.py:15`, `:22`; `check.py:165-169`, `:386-395`; `dependency.md:93` (it has no `Glob` today, so Step 4's grep can tell); `behavior.md:80`; `models-folder.md:19`, `:49`; `specifications.md:329-333`; `threat-model.md:297`, `:346`, `:365`, `:367`; and the grades in `INVARIANTS.md:9-10`. Every listed test path exists, and `tests/common/` exists. No test name in `test_drift.py` contains `4096_characters` today, so Step 3's `-k` selects exactly the five new cases.
- The bit-row algorithm in `DESIGN.md:24-48` is correct, reasoned token by token against `common.py:66-93`. Path position p is bit n-p, so a character stands on bits 1 to n and bit 0 is the end. The bottom row `1` is `\Z`. Literal and `?` read `row << 1` masked, which is "path[j] fits and the rest matches from j+1". `**` is `.*` under DOTALL: any later match position, so the lowest set bit upward, capped at n by the row's width. `**/` is `(?:.*/)?`: the row itself (the empty choice) OR the bits at or above any `/` whose next position matches, which is the lowest set bit of `(row << 1) & slash` upward. `*` is `[^/]*`. Each seed sits in a run of non-`/` bits, and adding it carries to one past the run's top, so `(allowed + seeds) ^ allowed` sets the seed up to the run's top, plus that one bit, which `& allowed` removes. A second seed in the same run is cleared by the XOR, which is why `| seeds` is needed. `row |` keeps the empty match. Taking bit n anchors the start (`re.match`). The tokenizer's order and the trailing backslash match `common.py:74-91`. A short `python -I` check of a direct transcription, 60,000 random short pairs over the Epic's alphabet, gave 0 disagreements with the old regex. That is supporting only: Step 1's test is the proof.
- Done 17's `sed` extracts the pattern from both CRLF and LF files in Git Bash, and `core.autocrlf` is `true` here. `timeout` and `mktemp` are GNU coreutils in Git Bash. `git grep -P` runs (exit 1, no match), so Done 21 is not refused. Today only `docs/diagrams/threat-model.md` holds the attack pattern [reworded: the fragment named the attack's shape; E19-c keeps inputs out of docs], which Step 5 removes.
- Nothing contradicts a higher level. `DESIGN.md` exists, as it must, because the Epic changes three models and adds an invariant.

What must change for RATIFY:

- Steps 4 and 5 each give two check commands joined by "and" (EPIC.md:148, :164). `docs/epics/README.md:20` asks for one check command per step. Join each pair into one command line with `&&`, with its outputs in order, as E15 did (`docs/closed/E15-language-engine-measurements/EPIC.md:177`).
- Done 3's note (EPIC.md:175) covers the rows only. The section's Detail line, `OPEN-DECISIONS.md:31`, also contains `E19`, so Done 3 still prints a line after rows E19-a to E19-d leave. Say that the whole section, with its Detail line, leaves with the rows. Otherwise the handling is adequate. The Epic says plainly that Done 3 holds only after the human files the rulings, and Done 4 already orders the human's acceptance after line 3. E12 closed this way, with its rows ruled and removed (`docs/closed/E12-delegated-rule-ownership/EPIC.md:145`). Note for the human: each row's Blocks cell says "nothing", but in fact each blocks E19's close through Done 3. Only the human edits that file.

Recommended, not blocking:

- Done 21 is a reading check. Its grep finds the left and right shifts [reworded from the two operator tokens, which the filled-copy check reads as a placeholder], `& ~`, `^` and `& -`, but not the `+` and `|` of the `*` rule. So "every bit operation is commented" is checked only in part. Either widen the pattern, or say that the auditor reads every line of `Glob`.
- Done 6 runs both cost tests against the old glob, inside a 10 s outer `timeout`. The worst-case child alone uses the 5 s child timeout, and pytest's start-up and the ordinary-check test add to it. If the run passes 10 s, the line prints `exit=124` and fails. Consider `-k worst_cases` in Done 6, or a 15 s outer limit.
- Done 7 takes `S` from `--grep="^Step: 1/5$"`. A second commit with that trailer would give `S` two SHAs. Add `| tail -1`, or say that Step 1 has one commit.
- Done 5, 7, 8, 11 and 13 say `N passed`, but pytest's last line is `N passed in X.XXs`. Write "a last line starting `N passed`".
- `DESIGN.md:132`'s 10,000-pair batch is unmeasured beyond 3,000 pairs on the oracle. A rare backtracking pair, with 64-character patterns against 256-character paths, would show up in Step 1 as a slow test, not a hang of CI. Watch its time when Step 1 is built.

REVISE · design-reviewer at c9a41bf · 2026-12-08

What holds.

- Both blocking findings of the REVISE at 5933824 are addressed. Steps 4 and 5 each give one check command, joined with `&&`, with outputs in order (EPIC.md:148, :164; `docs/epics/README.md:20`). Done 3 now says the whole section "A linear-time glob matcher (build order step 7.9)" leaves, Detail line included (EPIC.md:175); `git grep -n "E19" -- docs/decisions/OPEN-DECISIONS.md` prints `:31` and `:35-38` today, all inside that section (`:29-38`). The rows' Blocks cells now say "E19's close, through its Done 3".
- The recommended ones are addressed: Done 6 runs `-k worst_cases` (EPIC.md:181), Done 7 takes `| tail -1`, the oldest Step 1 commit (EPIC.md:182), and Step 3 and Done 5, 7, 8, 11 and 13 say "a last line starting `N passed`". Done 21 is widened; see the finding below.
- The filled-copy check (`docs/templates/README.md:14`) prints nothing for `EPIC.md` or `DESIGN.md`.
- `DESIGN.md` is unchanged since 5933824 (`git diff 5933824 c9a41bf -- docs/epics/E19-linear-time-glob/DESIGN.md` prints nothing), so the bit-row check at 5933824 stands. `git diff --stat 6baa3b5 HEAD` touches only `docs/`. Re-read at HEAD, all hold: `common.py:7`, `:61-63`, `:66-93`; `rules.py:6`, `:15`, `:22`, `:41-45`, `:66`; `check.py:165-169`, `:241-252`, `:338-344`, `:366`, `:392`, `:438`, `:465`, `:569-577`; `model_viewer.py:699-707`; `ownership_model.py:115`; `pyproject.toml:31`; `dependency.md:64`, `:93` (no `Glob` yet); `behavior.md:80`, `:156`; `models-folder.md:19`, `:49`; `data-flow.md:31`; `specifications.md:329-333`; `threat-model.md:297`, `:346`. No `4096 characters` is in the spec or models yet, and no test name has `4096_characters`, so the checks of Steps 3 and 4 can tell. The four skip reasons Done 18 lists exist (`tests/common/test_seam.py:72`, `tests/connector/test_golden.py:27`, `tests/drifter/test_cli.py:1575`, `:1658`), and so does the test that `X` deselects (`tests/drifter/test_cli.py:1527`).
- Open questions 1 to 5 each end with a sourced answer, from rows E19-a to E19-d (`docs/decisions/OPEN-DECISIONS.md:35-38`). None needs a new row.
- Nothing contradicts a higher level. `DESIGN.md` exists, as it must.
- The bracketed rewording in the 5933824 verdict is acceptable. It is marked, it keeps the finding's meaning, and the filled-copy check gate needs it. Nothing in that verdict hangs on the exact tokens.

What must change for RATIFY:

- Done 21's widened grep (EPIC.md:196) also matches lines that are not bit operations, so its expected output cannot hold as written. Run on today's `common.py`, it prints `:18` (`int | None`, a type union), `:58` (`+ "\n"`, string concatenation) and `:63` (`"\\" + c`). None of these is in `glob`, so all three stay after Step 2. None has a comment about the table row. `Glob`'s tokenizer will add index arithmetic such as `i + 1`. Limit the check to the bit-row code, for example by running the same grep over `class Glob`'s body only, through `sed -n '/^class Glob/,/^[^ #]/p'`, and say that only operations on a row or mask need the comment. Or keep the grep and make the expected output name the exemptions: type unions, string concatenation and index arithmetic.

RATIFY · design-reviewer at cc315df · 2026-12-08

- The blocking finding of the REVISE at c9a41bf is fixed. Done 21 (EPIC.md:196) now greps only the body of `class Glob`, through `sed -n '/^class Glob/,/^[^ #]/p'`, requires the comment only on lines that operate on a row or a mask, and exempts the tokenizer's index arithmetic. Run on today's `common.py`, it prints nothing (exit 1), so `:18`, `:58` and `:63` are out of its reach. Run on a scratch copy with a sketch `class Glob` placed before `glob`, it printed only lines inside the class: the shift, AND, OR, XOR and addition lines, the tokenizer's `i + 1` and a `bool | None` return hint, which is not a row operation and so needs no comment. The range stops at the next top-level line (`@lru_cache` or `def`), which holds no operator.
- `git diff c9a41bf HEAD` changes only `EPIC.md`: Done 21 and the c9a41bf verdict. `DESIGN.md` and `Source/` are unchanged, so the bit-row check at 5933824 and the cites re-read at c9a41bf stand. Spot-checked at HEAD, all hold: `common.py:7`, `:61-63`, `:66-93`; `rules.py:6`, `:15`, `:22`; `check.py:165-169`; `ownership_model.py:115`; `dependency.md:93` (no `Glob` yet); `OPEN-DECISIONS.md:29-38`.
- The filled-copy check (`docs/templates/README.md:14`) prints nothing for `EPIC.md` or `DESIGN.md`.
- Each of the five steps names its files, one check command with the output that means done, and its trailer (`docs/epics/README.md:20`). Every Done line but 4, the human's acceptance, is a command with its expected output. Done 21 and the reading part of Done 16 and 20 rest on the auditor's reading, as earlier reviewers accepted.
- Open questions 1 to 5 each end with a sourced answer, rows E19-a to E19-d (`docs/decisions/OPEN-DECISIONS.md:35-38`). None needs a new row. Done 3 holds only once the human files those rows under `RULED/` and the section leaves, as the Epic says.
- Nothing contradicts a higher level. `DESIGN.md` exists, as it must, because the Epic changes three models and adds an invariant.

Recommended, not blocking:

- Done 21's `grep -n` numbers lines from `class Glob`, not from the file, and does not print the comment line above. The auditor should read the matching lines in `common.py` itself, from the `class Glob` line plus the printed number minus 1.
- `DESIGN.md:132`'s note from 5933824 still applies: watch the time of the 10,000-pair batch when Step 1 is built.

RATIFY · design-reviewer at 7974224 · 2026-12-08

- The review covers `git diff 2267a10 7974224`. It changes only `EPIC.md`, `DESIGN.md` and rows E19-a and E19-c of `docs/decisions/OPEN-DECISIONS.md`, and only to move the two glob tests' paths and set Status back to draft.
- Every path to the two files now says `tests/drifter/`, in Relies on, Steps 1 to 5, Done 5, 6, 8, 16, 17 and 20, Open question 2, and `DESIGN.md`'s tests section and INV-1 and INV-4 rows. `tests/common/` stays in three places on purpose: Step 1's history line (EPIC.md:81), Step 2's `git mv` and its Files note (EPIC.md:119, :121), and Done 7 (EPIC.md:185). The other `tests/common/` hits are inside the earlier verdicts. Done 7 is right to keep it: `git show eadba90 --stat` lists `tests/common/test_glob_equivalence.py`, so the worktree at the Step 1 commit holds the file there.
- Step 2's check (EPIC.md:122) still runs `tests/common/`, which holds only `test_common.py` and `test_seam.py` once the move is made (`git ls-tree 7974224 tests/common/`). It also names both moved files.
- The reason given is accurate. `Source/Tester/unit_tests.py:15-20` at 7974224 is `GROUPS`, with `"common": "Shared tests"` and no `drifter` key, and `run_group` runs the group's folder under `tests/` in a subprocess (`:26-35`). `tests/tester/test_unit_tests.py:13` asserts that every test name starts with `test_common::` or `test_seam::`.
- The move causes no clash. `tests/` has no `__init__.py` and `pyproject.toml` sets no `--import-mode`, so pytest imports by basename, and no other `test_glob_equivalence.py` or `test_glob_cost.py` exists in the tree. `tests/drifter/` has no conftest. `tests/conftest.py` puts `Source/` on the path for every folder, and `tests/drifter/test_patterns.py:3` imports `models.common` the same way the moved test does. `tests/drifter/` sits as deep as `tests/common/`, so the timing child's "`Source/` beside the test file" resolves to the same place.
- Rows E19-a and E19-c name `tests/drifter/test_glob_cost.py`. `git grep "tests/common/test_glob" 7974224`, excluding `EPIC.md`, prints nothing.
- The filled-copy check (`docs/templates/README.md:14`), run with `git grep` on both files at 7974224 instead of the working copy, prints nothing. Each step keeps one check command and its trailer. Every Done line but 4 is a command with one expected output. Done 7's added note sits before the arrow and does not change its output (`1`, then `3 passed`).
- Open questions 1 to 5 still end with sourced answers, rows E19-a to E19-d. Nothing contradicts a higher level.

Recommended, not blocking:

- Step 2's check does not run `tests/tester/test_unit_tests.py`, the test this move fixes. Only Done 18's full suite covers it. Adding it to Step 2's check would show the fix at the step that makes it.
- Step 1's Files and Check now name `tests/drifter/test_glob_equivalence.py`, so they no longer run as written at `eadba90`. The history line at EPIC.md:81 explains this, and Done 7 covers that commit.
