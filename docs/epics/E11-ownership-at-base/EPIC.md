# E11: Judge ownership with the rules at the base

Status: ratified · Owner: Claude (Opus 5.5)

W-row: W0-7 in `docs/state/WORK-ITEMS.md` · Branch: `E11-ownership-at-base`

## Goal

When this Epic closes, every commit in base..head is judged against `ownership.json` as it was at the base, not at the commit being checked (W0-7, S1), so a non-owner who grants themselves ownership and edits in the same push is a violation. It is Phase 6 build order step 3.2, and the tag (4.3) waits on it. The rules come from the head's `ownership.json` only when the base has none (G1) or there is no base, for a root commit (OWN-2). A base copy that is present but broken gives no verdict, `INVALID_MODELS`, exit 2, with a message naming the base commit (OWN-1). To read the base, the `Reader` protocol declares `base` and gives `tree` and `read` an optional commit, in both adapters, `LocalReader` and `Comparison`. `read_sources` reads the base's rule files once into `Sources.base_models`, so `answer()` stays a pure function and `check_ownership` does not change. The read is skipped when `ownership.json` has the same blob id at base and head. Both ways in, `drifter check` and `POST /system/analyze`, give the same answer.

Out of scope, by the human's decision of 2026-12-05: the card puts steps 8.6 (`scope.json` per key) and 8.4 in the same PR. They are not in this Epic, and no `scope.json` per-key rule is built here. The base read is shaped so that 8.6 adds `"scope.json"` to `BASE_FILES` and reads `sources.base_models["scope.json"]`, with no rewrite. The two-push case and INV-2's grade are step 3.3 (OWN-4).

## Relies on

- Models: `docs/diagrams/model-seam.md` (changes: the ownership half of "One check" reads the rules at the base); `docs/diagrams/data-flow.md` (changes: the `read_sources` to ownership arrow, the `read_sources` and ownership check rows, two premises); `docs/diagrams/behavior.md` (changes: the no-verdict ending, the "Drifted and back" line, one premise); `docs/diagrams/dependency.md` (reads: no import changes); `docs/diagrams/models-folder.md` (reads: `ownership.json`'s file is unchanged).
- Rulings: W0-7 (S1 + S4, G1), OWN-1 (a broken base copy is no verdict, naming the base commit), OWN-2 (a root commit is judged with its own copy), OWN-4 (reads: step 3.3 closes the two-push case and the edit of an unowned `ownership.json`).
- Invariants: INV-1 (reads: the goldens stay byte-identical), INV-2 (changes its Check text: the one-push self-grant is closed; its grade stays DEFERRED until step 3.3), INV-3 (reads: no import changes).

## Steps

One commit per step, made after the step's check passes. Every new test is written first and seen red; a guard that cannot be red is seen green before and after the change and is named as a guard.

### Step 1/4: Let the reader read any commit

The `Reader` protocol in `Source/drifter/check.py` declares `base: str | None` and gives `tree` and `read` an optional `commit`, the head when absent. `LocalReader` resolves `base` to a full SHA, as `Comparison` already does (`rev-parse --verify BASE^{commit}`), and lists or reads at any commit; only the head's listing is cached. `Comparison` gains `tree(commit=None)`, which delegates to its existing `tree_at`; `tree_at` stays, because `Frontend/model_drift.py` calls it. Its `read(paths, commit)` exists already.

Tests, written first:
- `tests/drifter/test_cli.py::test_local_reader_reads_a_file_at_a_given_commit`: lists and reads `models/ownership.json` at an earlier commit, and `base` is the full SHA of a `--base` given as `HEAD~1`.
- `tests/connector/test_fetch.py::test_the_remote_reader_reads_a_file_at_a_given_commit`: the same through a fresh clone, by `tree(commit)` and `read(paths, commit)`.

- Files: `Source/drifter/check.py`, `Source/GitHub_Connector/fetch.py`, `tests/drifter/test_cli.py`, `tests/connector/test_fetch.py`
- Check: `python -m pytest tests/drifter/test_cli.py tests/connector/test_fetch.py -q -k reads_a_file_at_a_given_commit` → 2 passed
- Trailer: `Step: 1/4`

### Step 2/4: Judge every commit against ownership.json at the base

`Sources` gains `base_models: dict[str, dict]`, one entry per name in a new `BASE_FILES = ("ownership.json",)`. `read_sources` fills it after the head's models are validated and before the in-scope files are read, so a broken base copy is `INVALID_MODELS` even when an in-scope file would also give `PARSE_FAILED` or `FILE_TOO_LARGE`, as every `/models` fault already wins today: with no base (a root commit, OWN-2) or no `models/ownership.json` in the base's tree (G1), the entry is the head's parsed copy; with the same blob id at base and head, it is the head's parsed copy too, and nothing more is read; otherwise the base's copy is read with `read(paths, base)` and passes `_model` and `_schema_rule`. `answer` passes `sources.base_models["ownership.json"]` to `check_ownership`, which does not change.

Tests, written first. The first is `tests/drifter/test_cli.py::test_a_non_owner_who_grants_themselves_ownership_in_the_same_push_is_a_violation`:
- `test_a_non_owner_who_grants_themselves_ownership_in_the_same_push_is_a_violation`: zed adds himself to bea's rule and edits the path in one commit; red today.
- `test_a_grant_in_one_commit_and_an_edit_in_the_next_are_a_violation_with_the_push_base`: a range of two commits with an explicit `--base`, the grant in the first and the edit in the second. It tells S1 from S2; red today.
- `test_an_owner_the_push_removes_from_the_rule_may_still_edit_in_it`: bea replaces herself with cal in the rule and edits the path in the same push; no violation. Red today.
- `test_a_non_owner_who_removes_the_rule_owning_ownership_json_is_a_violation`: a rule at the base gives `models/ownership.json` to bea; zed deletes that rule and edits nothing else. Red today.
- `test_a_handover_inside_one_push_is_a_violation`: bea adds cal in one commit, cal edits in the next, one push; a violation on cal's commit, the false alert G2 that step 4.4 documents. Red today.
- `test_a_non_owner_who_edits_only_ownership_json_where_no_rule_owns_it_passes`: exit 0 and no violation, because no rule at the base owns the path; step 3.3 (OWN-4) closes it. A guard: green before and after.
- `test_a_base_without_ownership_json_judges_with_the_heads_rules`: the L0 bootstrap (G1). The push that first adds `/models` is judged with its own rules, so the owner's commit passes and a non-owner's edit of a path those rules own is a violation. A guard.
- `test_a_root_commit_judges_only_itself` exists already and is OWN-2's guard: green before and after, unchanged.
- `tests/connector/test_fetch.py::test_an_unchanged_ownership_json_is_not_downloaded_again`: `read_sources` on a clone whose base and head share `ownership.json`'s blob runs two batch fetches (`fetch --stdin`, the `/models` read and the in-scope read), counted by wrapping `_Git.run` as `test_a_skipped_batch_fails_at_once_instead_of_fetching_lazily` does, and never calls `read` with the base commit. Counting promisor packs would not do: a read of a blob the clone already holds adds no pack. A guard of the skip: green before and after, and seen red once with the skip taken out (three fetches), then the skip put back.
- `tests/connector/test_analyze_drift.py::test_a_self_grant_in_one_push_is_the_same_violation_through_the_route`: `POST /system/analyze` gives the violation, byte-identical to `drifter check`'s answer. Red today.

- Files: `Source/drifter/check.py`, `tests/drifter/test_cli.py`, `tests/connector/test_fetch.py`, `tests/connector/test_analyze_drift.py`
- Check: `python -m pytest tests/drifter/test_cli.py tests/connector/test_fetch.py tests/connector/test_analyze_drift.py -q` → all pass, none skipped
- Trailer: `Step: 2/4`

### Step 3/4: Give no verdict for a broken ownership.json at the base (OWN-1)

A base copy that is not readable JSON or breaks `ownership.schema.json` raises `INVALID_MODELS` whose message starts `models/ownership.json at the base SHA40: `, SHA40 being the base commit's full 40-character SHA, followed by the message the head's check gives. A broken copy at the head is still reported first, as today.

Test, written first: `tests/drifter/test_cli.py::test_a_broken_ownership_json_at_the_base_is_invalid_models_naming_the_base`. The base commit holds a broken `ownership.json`, the head repairs it, and the check of the head ends with `INVALID_MODELS`, exit 2, a message naming the base's full SHA: the repairing push gets no verdict, once (OWN-1).

- Files: `Source/drifter/check.py`, `tests/drifter/test_cli.py`
- Check: `python -m pytest tests/drifter/test_cli.py -q -k broken_ownership_json_at_the_base` → 1 passed
- Trailer: `Step: 3/4`

### Step 4/4: Bring the spec, the models and the queue in line (R2, R6)

- `docs/base/specifications.md`: REQ-01's sentence on what the base decides (:152-154) adds that the base's `ownership.json` judges. §3.2 "Comparison" (:250-256) says every commit is judged against `ownership.json` at the base, the head's when the base has none or for a root commit, and states the limit: without `--base` the base is the first parent, so only the head commit is judged. The no-verdict table's `INVALID_MODELS` row (:501) adds `ownership.json` at the base.
- `docs/diagrams/model-seam.md`: the ownership half of "One check" feeds the checker `ownership.json` at the base.
- `docs/diagrams/data-flow.md`: the arrow `Read -- ownership rules --> Own` (:42) reads "ownership.json at the base"; the `read_sources` row and the ownership check row (:95) say so; the premises at :113 and :125 gain the base read.
- `docs/diagrams/behavior.md`: the no-verdict ending names a broken `ownership.json` at the base; "Drifted and back" (:111) says a violation cannot be cleared by editing `ownership.json` in the same push; the premises at :133 (where `INVALID_MODELS` is raised) and :147 re-cite the base read.
- `docs/invariants/INVARIANTS.md`: INV-2's Check says the one-push self-grant is closed by step 3.2 and the two-push case waits for step 3.3; its grade stays DEFERRED.
- `docs/state/WORK-ITEMS.md`: the W0-7 row's Epic column names this Epic, and its text says steps 8.6 and 8.4 are left out by the human's decision of 2026-12-05.

- Files: `docs/base/specifications.md`, `docs/diagrams/model-seam.md`, `docs/diagrams/data-flow.md`, `docs/diagrams/behavior.md`, `docs/invariants/INVARIANTS.md`, `docs/state/WORK-ITEMS.md`
- Check: `git grep -c "ownership.json at the base" -- docs/base/specifications.md docs/diagrams/model-seam.md docs/diagrams/data-flow.md docs/diagrams/behavior.md docs/invariants/INVARIANTS.md` → five lines, one per file, each count 1 or more
- Trailer: `Step: 4/4`

## Done criteria

Each line is a command and the output that means done. The auditor re-runs every line at HEAD.

Baseline, the same for every Epic:

1. CI green: `gh run list --commit $(git rev-parse HEAD) --limit 1 --json conclusion --jq ".[0].conclusion"` → `success`
2. Spec lines updated: `git diff --stat fccc4ce...HEAD -- docs/base/specifications.md` (fccc4ce is this Epic's base) → the lines of REQ-01, §3.2 "Comparison" and the `INVALID_MODELS` row are in the diff
3. No open row for this Epic: `git grep -n "E11" -- docs/decisions/OPEN-DECISIONS.md` → prints nothing
4. The human accepts. The one line that is the human's word and not a command: it comes after lines 1 to 3 and the Epic's own lines pass.

This Epic's own:

5. The card's tests pass: `python -m pytest -q tests/drifter/test_cli.py tests/connector/test_fetch.py tests/connector/test_analyze_drift.py -k "reads_a_file_at_a_given_commit or grants_themselves_ownership_in_the_same_push or grant_in_one_commit_and_an_edit or removes_from_the_rule or removes_the_rule_owning or handover_inside_one_push or edits_only_ownership_json or base_without_ownership_json or root_commit_judges_only_itself or not_downloaded_again or self_grant_in_one_push or broken_ownership_json_at_the_base"` → 13 passed
6. `check_ownership` is unchanged: `diff <(git show fccc4ce:Source/drifter/check.py | sed -n "/^def check_ownership/,/^def _changed/p") <(sed -n "/^def check_ownership/,/^def _changed/p" Source/drifter/check.py)` (bash) → prints nothing
7. No `scope.json` per-key rule is built: `git grep -n "BASE_FILES = " -- Source/drifter/check.py` → one line, `BASE_FILES = ("ownership.json",)`
8. pytest is green: `python -m pytest -q` → 0 failed (`tests/connector/test_golden.py` may skip only when the fixture repository cannot be reached)
9. The goldens are byte-identical, and their test runs: `python -m pytest tests/connector/test_model_golden.py -q -rs` → all passed, 0 skipped; and `git diff --stat fccc4ce HEAD -- docs/contract` → prints nothing
10. Lint and imports: `ruff check` → `All checks passed!`; `PYTHONPATH=Source lint-imports` → 5 kept, 0 broken
11. The docs say which copy judges: `git grep -c "ownership.json at the base" -- docs/base/specifications.md docs/diagrams/model-seam.md docs/diagrams/data-flow.md docs/diagrams/behavior.md docs/invariants/INVARIANTS.md` → five lines, one per file
12. The W-row names this Epic: `git grep -n "E11-ownership-at-base/EPIC.md" -- docs/state/WORK-ITEMS.md` → the W0-7 row

## Open questions

The human answered four in the grilling of 2026-12-05; each is now a fact of this Epic, and none needs a row:

- Does a push to `main` after a squash merge judge the right author? Accepted as a known property, nothing built. GitHub makes the PR's author the squash commit's git author and turns every other author into a `Co-authored-by` trailer (GitHub staff, isaacs/github#1303, 2020-03-06; changelog 2022-09-15), and co-authors do not count (spec §3.2). So a self-grant anywhere in the PR is one commit by a non-owner and is caught; an owner who opens a PR holding a non-owner's commits passes; a non-owner who opens one holding an owner's commits is flagged.
- Which email does that commit carry? Accepted as a known property, nothing built, and an item for step 4.4's adopter docs. A squash merge in GitHub's web interface uses the PR author's web commit email, which is a `users.noreply.github.com` address (`ID+USERNAME@users.noreply.github.com`) when they keep their email private, and cannot then be changed (docs.github.com: "Merging a pull request", step 5; "Setting your commit email address"; "Email addresses reference"). An owner listed in `ownership.json` by another email is flagged on the push to `main`.
- A non-owner who edits only `ownership.json`, where no rule at the base owns that path: it passes, and its test says step 3.3 (OWN-4) closes it.
- G2, a handover inside one push, is a false alert: accepted; step 4.4 documents it.
- `drifter check` without `--base` judges only the head commit against its first parent (`Source/drifter/cli.py:37`): the default stays, and the spec states the limit (Step 4). Step 4.2's Action passes the push's base.

The human also chose, in the same session: `Sources.base_models` keyed by file name with `BASE_FILES` (not an ownership-only field); `LocalReader` resolves `--base` to a full SHA; OWN-1's message is `models/ownership.json at the base SHA40: ` followed by the head check's message; the W-row is W0-7.

## Review

RATIFY · design-reviewer at 442e323 · 2026-12-05

- The three findings of the run at 28c2292 are answered on disk (`git diff 28c2292 442e323`):
  - Step 2's skip guard now counts the batch fetches by wrapping `_Git.run`, with the skip removed once to see it red. A scratch run at 442e323 on the `served` fixture (`tests/connector/test_fetch.py:39-64`) shows the count can be red: `read_sources(cmp)` runs 2 `fetch --stdin` calls; one more `cmp.read(["models/ownership.json"], cmp.base)` makes 3, and the base and head blob ids are equal. (EPIC.md, Step 2)
  - The premise row now limits "adds a pack" to blobs the clone does not hold yet. (DESIGN.md:46)
  - REQ-01's cite is now `:152-154`. That holds: `docs/base/specifications.md:152-154` is the sentence on what the base decides. (EPIC.md, Step 4)
  - The earlier non-blocking points are answered too. Step 2 puts the base read before the in-scope read, which keeps `/models` faults first, as `check.py:308-314` does today. Step 4 re-cites `behavior.md:133`.
- Each premise and cite holds at 442e323:
  - `check.py:62-77` (the `Reader` protocol), `:99` (`answer` passes the head's `ownership.json`), `:298-314` (`read_sources` validates the models before `_read_files`) and `:403-409` (`LocalReader` keeps `base` as given).
  - `fetch.py:53-58`, `:73-109`, `:91-95`, `:97-104` and `:266-269`.
  - `model_drift.py:54` and `:88` call `tree_at`; `cli.py:37`; `test_javascript_analysis.py:20-37` has `base = None`.
  - `test_cli.py:484` and the tests Step 2 names to copy, `test_fetch.py:79` and `:98`.
  - The cites into the models and the spec: `data-flow.md:42`, `:95`, `:113` and `:125`; `behavior.md:111`, `:133` and `:147`; `specifications.md:152-154`, `:250-256` and `:501`.
  - `LocalReader.base` is read only by `log()` (`check.py:441`), so resolving it changes no output.
  - The contract's `INVALID_MODELS` text needs no edit (`pod-contract.openapi.yml:376`).
- The filled-copy check prints nothing for `EPIC.md` or `DESIGN.md`. Every step names its files, one check with its output, and its trailer. Every Done line is a command with its output, except line 4, the human's.
- The Done lines at 442e323:
  - Done 3 and Done 6 print nothing.
  - Done 5 selects only `test_a_root_commit_judges_only_itself` today, so 9 new tests in Step 2, 2 in Step 1 and 1 in Step 3, plus that one, give 13.
  - Done 9 gives 32 passed with no skips, and the contract diff is empty.
  - Done 10 gives `All checks passed!` and 5 kept, 0 broken.
  - Done 7, 11 and 12 print nothing yet, as they should before the build.
  - Done 8 gives 551 passed and 0 failed today, the baseline in `DESIGN.md:47`.
- Nothing contradicts a higher level. The Epic follows these rulings:
  - W0-7: S1, with the head's copy when the base has none (G1).
  - OWN-1: no verdict, naming the base commit, and no fallback.
  - OWN-2: a root commit is judged with its own copy.
  - OWN-4: step 3.3 handles the two-push case.
  - The human's decision of 2026-12-05 leaves out steps 8.6 and 8.4. The Epic records it, and Step 4 writes it into the W0-7 row.
  - Every test and doc on the card (`step-3.2.md`, "Done when" and "Same PR") is in Step 2, Step 3 or Step 4.
  - The Epic changes three models, and `DESIGN.md` exists.
- Not required, for the builder:
  - Step 4's check and Done 11 grep for the plain phrase "ownership.json at the base". Step 4 itself writes "`ownership.json` at the base" for `behavior.md`, and the backticks would break the match. Write the phrase without backticks at least once in each file, or let the grep allow them (`git grep -cE "ownership\.json\`? at the base"`).
  - Done 2, as in the template, uses `--stat`, which names the file but not the lines. The auditor needs `git diff fccc4ce...HEAD -- docs/base/specifications.md` to see the three lines.
  - Resolving `--base` in `LocalReader.__init__` moves a bad `--base` from a git failure in `log()`, after `/models` is validated, to one before any read. That order is untested, and the exit code on a git failure is still the open call CLI-1.
- Open questions: every line is the human's answer from the grilling of 2026-12-05, or a choice made in the same session. None needs a row in `OPEN-DECISIONS.md`.

Earlier run:

REVISE · design-reviewer at 28c2292 · 2026-12-05

- The skip's guard cannot be red, so it does not guard the skip. `test_an_unchanged_ownership_json_is_not_downloaded_again` expects three promisor packs, not four, but a second read of a blob the clone already holds adds no pack: on the `served` fixture, `read_sources(cmp)` then `cmp.read(["models/ownership.json"], cmp.base)` leaves 3 packs before and 3 after (run at 28c2292 with a scratch test). Without the skip, the base read still runs `git fetch`, but git finds the blob already local and adds no pack. To RATIFY, Step 2 must say that the test counts the batch fetches (wrap `fetch_module._Git.run` as `test_a_skipped_batch_fails_at_once_instead_of_fetching_lazily` does, `tests/connector/test_fetch.py:80-95`: two `fetch --stdin` calls with the skip, three without) or spies on `read` being called with the base. It must also be seen red with the skip removed. (`tests/connector/test_fetch.py:98-107`; `Source/GitHub_Connector/fetch.py:97-108`)
- The DESIGN premise "each read adds one" fails as stated. It holds only for blobs the clone does not hold yet (same scratch run). To RATIFY, `DESIGN.md`'s premise row must narrow it to that case. (`DESIGN.md:46`)
- Step 4 cites REQ-01's sentence on the base at `:151-153`. The sentence is at `docs/base/specifications.md:152-154`, which is where the card puts it too. To RATIFY, correct the cite. (`EPIC.md:67`)
- Holding, checked at 28c2292: every DESIGN premise and `file:line` (`check.py:62-77`, `:99`, `:298-314`, `:403-409`; `fetch.py:51-58`, `:73-109`, `:91-95`, `:266-269`; `model_drift.py:54`, `:88`; `cli.py:37`; `test_javascript_analysis.py:20-37`; `test_cli.py:484`), and the line cites into the models (`data-flow.md:42`, `:95`, `:113`, `:125`; `behavior.md:111`, `:147`; `specifications.md:250-256`, `:501`). The filled-copy check prints nothing for both files. Today Done 5's `-k` selects only `test_a_root_commit_judges_only_itself`, so 12 new tests plus 1 gives 13. Done 6 prints nothing. Done 9 gives 32 passed, 0 skipped, and the contract diff is empty. Done 10 gives `All checks passed!` and 5 kept, 0 broken. Done 3 prints nothing. The Step 2 and Step 4 checks are not yet met (123 passed today with no new tests; the phrase "ownership.json at the base" has no matches yet). No code builds `Sources(...)` outside `read_sources` (`check.py:314`). The contract's `INVALID_MODELS` text still covers a broken base copy (`pod-contract.openapi.yml:376`). Nothing contradicts W0-7, OWN-1, OWN-2 or OWN-4.
- Not required for RATIFY: the Epic does not say whether the base read comes before or after the in-scope read. That decides whether a broken base copy or a `PARSE_FAILED` in-scope file is reported first. Also, the premise at `behavior.md:133`, on where `INVALID_MODELS` is raised, gains a new source in `read_sources` that Step 4 does not re-cite.
- Open questions: every line is the human's answer from the grilling of 2026-12-05. None needs a row in `OPEN-DECISIONS.md`.
