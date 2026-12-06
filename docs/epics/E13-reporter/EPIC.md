# E13: The reporter, drifter report

Status: ratified · Owner: Claude (Fable 5.2)

W-row: W4-3 in `docs/state/WORK-ITEMS.md` · Branch: `E13-reporter`

## Goal

When this Epic closes, `drifter report answer.json` turns a saved answer of `drifter check` into GitHub annotations, a job summary and an exit code. One public function in a new `Source/drifter/report.py` does it, reached through a new `report` subcommand in `Source/drifter/cli.py`. Every string from the answer is escaped, once for workflow commands and once for the summary's markdown, and the output is capped: 10 annotations per level, 200 rows per table, 512 KiB for the summary. Red or green comes from `aligned`, never from empty lists: aligned exits 0, drift exits 1 (0 with `--advisory`), and no verdict, or a file that is missing, empty or not an answer, exits 2 under a summary headed "No verdict". `Source/drifter/check.py` is untouched, `report.py` does not import it, and the stdout of `drifter check` stays byte-identical. It is Phase 6 build order step 4.1; the reusable workflow (4.2) and the tag (4.3) wait on it, and an adopting repository's pull requests need it to show a verdict.

The spec for this Epic is the card: the human's text for step 4.1 as edited on 2026-12-06, kept outside the repository at `phase6-steps/live-2026-12-06/step-4.1.v2.md` in the folder that holds this checkout. `DESIGN.md` beside this file fixes every string, escape and cap the card leaves to the design; the steps below build from it.

Out of scope, each another step's: the workflow file `drifter.yml` and the `|| true` on its check step (4.2); the version bump (4.3, REL-1); the crash of `drifter check` on a name that is not UTF-8 (7.8); the guide for adopters (4.4). The card cuts "a module-level summary for large diffs".

## Relies on

Everything this Epic reads or changes, found by looking before the steps are written.

- Models: `docs/diagrams/dependency.md` (changes: the CLI node, the Core row of the layer table, the Public names of `drifter`, line 3 of the `layers` contract, one "Left out" bullet, one premise); `docs/diagrams/behavior.md` (changes: "The same check from the CLI" gains the endings of `drifter report`, and its premises); `docs/diagrams/data-flow.md` (changes: one cell, the consumers of `answer`; the diagram is unchanged); `docs/diagrams/model-seam.md` and `docs/diagrams/models-folder.md` (reads: neither names the CLI's output).
- Rulings: ACT-3 (reads: drift may be green in advisory mode, no verdict never is); REL-1 (reads: the first release is 1.2.0, set by step 4.3; this Epic reads the version from the package metadata and names no number); ACT-1 and ACT-2 (reads: they are step 4.2's; ACT-2's "no verdict is exit 2" is the code this Epic gives a missing answer); CLI-1 and VOL-1 (reads: open rows of `docs/decisions/OPEN-DECISIONS.md`, neither this Epic's; CLI-1 is why a crashed check leaves no JSON, VOL-1 is why `aligned` can be true beside listed differences).
- Invariants: INV-1 (reads: the answer's bytes do not change; the reporter is deterministic); INV-3 (changes: the `layers` contract of `.importlinter` gains `drifter.report` on its core line; the invariant's wording and its check command are unchanged).

## Steps

One commit per step, made after the step's check passes. Every test is new, in `tests/drifter/test_report.py`, written first and seen red, and drives the reporter only through `drifter.cli.main(["report", PATH, ...])`: it observes captured stdout, the file named by `GITHUB_STEP_SUMMARY` and the return code. Expected strings are written out in the test from `DESIGN.md` section 3, never built by calling a helper of `report.py`. Unless a test says otherwise the answer is a JSON file the test writes, and the version fixture of `DESIGN.md` section 1 is on.

### Step 1/4: Report a saved answer: the endings, the messages and the exit codes

`Source/drifter/report.py` (new) and the `report` subcommand, with `--advisory`. No escaping and no caps yet. Tests, in this order:

- `test_a_drifted_checkout_reports_its_changed_elements_as_errors_and_exits_1`: a temporary repository with one added function; the stdout of `drifter check` is saved to a file and reported. One `::error file=src/app.py::` line with the ADDED sentence, the summary's structural table holds the element, exit 1. One of two tests whose answer comes from a real check; the other is the rule-change test below.
- `test_added_removed_and_modified_give_the_three_agreed_sentences`, parametrized blocking and `--advisory`: exactly the three sentences, at `::error` and at `::warning`; the REMOVED line has no `file=`.
- `test_a_change_outside_the_contracts_enum_is_no_verdict`: a difference with `change` `CHANGED`: "No verdict", exit 2.
- `test_three_tolerated_differences_give_one_notice_without_a_file_and_exit_0`: `aligned` true with 3 differences: stdout holds exactly one annotation, the card's `::notice` line; the summary lists all 3; exit 0.
- `test_an_aligned_answer_with_nothing_found_has_no_annotation`: the heading, `0 violations, 0 differences`, the version line; exit 0.
- `test_a_no_verdict_answer_prints_no_verdict_with_its_code_and_exits_2`: one `::error`, the heading and `MODELS_NOT_FOUND: ...`.
- `test_a_missing_empty_or_broken_answer_file_is_no_verdict`, parametrized: no file, an empty file, a traceback's text, a JSON list, `aligned` true beside a violation, `aligned` false with three empty lists: each "No verdict", exit 2.
- `test_differences_beside_a_violation_are_warnings_that_may_be_within_volatility`: `aligned` false, one violation, one difference, blocking: one `::error` for the violation, one `::warning` for the difference with the volatility phrase, exit 1.
- `test_advisory_exits_0_on_drift_and_2_on_no_verdict`.
- `test_a_rule_change_violation_is_an_error_on_ownership_json_and_a_table_row`, parametrized over an ordinary commit and a merge commit, the answer coming from `drifter check` on a temporary repository as in `tests/drifter/test_cli.py` (`test_a_non_owner_who_adds_themselves_to_a_rule_in_a_push_of_its_own_is_a_violation` and `test_a_rules_change_made_only_in_a_merge_commit_is_judged_on_the_merges_author`): `::error file=models/ownership.json::` and a row of the violations table.
- `test_without_a_step_summary_file_the_summary_goes_to_stdout_and_no_file_is_written`, and `test_with_a_step_summary_file_the_summary_is_appended_and_stdout_holds_only_annotations`.
- `test_the_summary_ends_with_the_version_from_the_package_metadata`, and `test_without_an_installed_package_the_version_line_says_so`, which makes `importlib.metadata.version` raise `PackageNotFoundError` itself, so it passes whether or not the package is installed.
- `test_the_golden_summary_matches_byte_for_byte`, parametrized over the four cases of `DESIGN.md` section 3.
- `test_the_same_answer_twice_gives_identical_bytes`.

Guards, green before and after: `test_an_aligned_checkout_prints_the_answer_and_exits_0` and `test_two_runs_print_the_same_bytes` in `tests/drifter/test_cli.py` pin the stdout of `drifter check`.

- Files: `Source/drifter/report.py` (new), `Source/drifter/cli.py` (the subcommand and the header comment), `tests/drifter/test_report.py` (new)
- Check: `python -m pytest tests/drifter/test_report.py tests/drifter/test_cli.py -q` → all pass, none skipped
- Trailer: `Step: 1/4`

### Step 2/4: Escape every string, for workflow commands and for the summary

The two escapes of `DESIGN.md` section 4, and bytes written with `errors="backslashreplace"`. Tests:

- `test_a_path_holding_a_forged_command_gives_exactly_the_escaped_annotations`: a difference whose `file` and `id` hold a line feed followed by `::error::pwned`, and a violation whose `author` holds `%` and a carriage return: stdout is exactly the expected lines, and no line but the expected ones starts with `::`.
- `test_a_file_name_with_a_pipe_and_a_link_is_plain_text_in_the_summary`: a `file` holding a pipe and `](https://example.com)`: the row is exactly the escaped row, with four cells.
- `test_html_and_a_line_feed_in_a_value_stay_inside_one_row`: a value with the less-than sign, `&` and a line feed.
- `test_a_no_verdict_message_is_escaped_and_its_code_is_not`: code `MODELS_NOT_FOUND` and a message holding `_`, a pipe and a line feed: the summary's line is `MODELS_NOT_FOUND: ` and the escaped message, on one line (`DESIGN.md` section 4).
- `test_a_name_that_is_not_utf_8_is_written_with_backslashes`: a `file` given in the JSON as the escape for a lone surrogate: exit 1 and the bytes `\udc80` in both outputs, no exception.

- Files: `Source/drifter/report.py`, `tests/drifter/test_report.py`
- Check: `python -m pytest tests/drifter/test_report.py -q` → all pass, none skipped
- Trailer: `Step: 2/4`

### Step 3/4: Cap the annotations, the rows and the bytes

The three caps of `DESIGN.md` section 5. Tests:

- `test_over_the_cap_a_level_shows_nine_findings_and_an_and_n_more_line`: one violation and 12 differences, `aligned` false. Blocking: one `::error` (the violation), then at `::warning` the first 9 differences in order and `… and 3 more, see the job summary`. With `--advisory`: at `::warning` the violation, the first 8 differences, `… and 4 more, see the job summary`. The human's answer of 2026-12-06 (Open questions).
- `test_a_table_of_250_rows_shows_200_and_and_50_more`.
- `test_one_over_long_row_leaves_the_summary_under_the_byte_cap`: one difference whose `id` is 600,000 characters among four short ones: the summary is at most 524,288 bytes, holds the four short rows and `… and 1 more, see answer.json`.
- `test_an_over_long_no_verdict_message_is_cut_under_the_byte_cap`.
- `test_the_count_line_gives_the_full_counts_when_rows_are_cut`: 250 structural differences: the second block of the summary is `0 violations, 250 differences (250 structural, 0 behavioral)`.

- Files: `Source/drifter/report.py`, `tests/drifter/test_report.py`
- Check: `python -m pytest tests/drifter/test_report.py -q` → all pass, none skipped
- Trailer: `Step: 3/4`

### Step 4/4: Bring the import contract, the models, the spec and the queue in line (R2, R5, R6)

- `.importlinter`: line 3 of `layers` becomes `drifter.check | drifter.report` (`DESIGN.md` section 2). A protected file: through the permission prompt.
- `docs/diagrams/dependency.md`: the six edits of `DESIGN.md` section 2.
- `docs/diagrams/behavior.md`: "The same check from the CLI" gains a paragraph and a table of the endings of `drifter report` (ending, exit code, annotations, summary heading), and two premise rows citing `Source/drifter/report.py` and the tests.
- `docs/diagrams/data-flow.md`: the consumers cell of the `answer` row gains "saved to a file, the input of `drifter report`".
- `docs/base/specifications.md`: the sentence above the exit-code table in §5.2 ("Exit codes of drifter check, which the GitHub Action passes or fails on") and the CLI bullet in §7.1 ("check prints the answer and sets the exit code") each gain `drifter report`: it reads a saved answer, writes annotations and the job summary, and exits 0, 1 or 2 by the same table, 0 on drift with `--advisory`. No other spec line is made untrue: the Action itself is step 4.2's.
- `docs/state/WORK-ITEMS.md`: the W4-3 row names step 4.1 of the Phase 6 build order and this Epic's path, says "the `report` subcommand in `cli.py`" where it said "one flag in `cli.py`", and marks the module-level summary as cut by the card. The two W5-3-JS lines under Next action are another person's and are not touched.

- Files: `.importlinter`, `docs/diagrams/dependency.md`, `docs/diagrams/behavior.md`, `docs/diagrams/data-flow.md`, `docs/base/specifications.md`, `docs/state/WORK-ITEMS.md`
- Check: `PYTHONPATH=Source lint-imports --no-cache` → ends `Contracts: 5 kept, 0 broken.`
- Trailer: `Step: 4/4`

## Done criteria

Each line is a command and the output that means done. The auditor re-runs every line at HEAD. `fbab320` is this Epic's base. `T` stands for `python -m pytest tests/drifter/test_report.py -q -k`, and "passes" for: at least one test selected, all pass, none skipped.

Baseline, the same for every Epic:

1. CI green: `gh run list --commit $(git rev-parse HEAD) --limit 1 --json conclusion --jq ".[0].conclusion"` → `success`
2. Spec lines updated: `git diff --stat fbab320...HEAD -- docs/base/specifications.md` → one line naming the file, and a summary line
3. No open row for this Epic: `git grep -n "E13" -- docs/decisions/OPEN-DECISIONS.md` → prints nothing
4. The human accepts. The one line that is the human's word and not a command: it comes after lines 1 to 3 and the Epic's own lines pass.

This Epic's own, lines 5 to 19 being the card's "Done when" list in its order:

5. A drifted fixture shows its changed elements in the summary, with `::error` annotations and exit 1: `T "drifted_checkout_reports_its_changed_elements"` → passes
6. A path holding a forged command gives exactly the expected annotations: `T "forged_command_gives_exactly_the_escaped_annotations"` → passes
7. Aligned with 3 tolerated differences: one `::notice`, no file, the agreed text, exit 0, all 3 in the summary: `T "three_tolerated_differences_give_one_notice"` → passes
8. A file name holding a pipe and a link shows as plain text in the summary: `T "pipe_and_a_link_is_plain_text"` → passes
9. A no-verdict answer and an empty answer file each print "No verdict", with the code for the first, and exit 2: `T "no_verdict_with_its_code_and_exits_2 or missing_empty_or_broken_answer_file"` → passes
10. One over-long row leaves the summary under the 512 KiB cap: `T "over_long_row_leaves_the_summary_under_the_byte_cap"` → passes
11. The summary opens with the full counts, also when rows are cut: `T "count_line_gives_the_full_counts_when_rows_are_cut"` → passes
12. `aligned` false, one difference and one violation: the violation is the `::error`, the difference a `::warning`: `T "differences_beside_a_violation_are_warnings"` → passes
13. With `--advisory`, drift exits 0 and no verdict exits 2: `T "advisory_exits_0_on_drift_and_2_on_no_verdict"` → passes
14. With `GITHUB_STEP_SUMMARY` unset, the summary goes to stdout and no file is written: `T "without_a_step_summary_file"` → passes
15. Over the cap, a level shows 9 findings and "… and N more", as the human answered on 2026-12-06 (Open questions): `T "over_the_cap_a_level_shows_nine_findings"` → passes
16. The same answer twice gives byte-identical annotations and summary: `T "twice_gives_identical_bytes"` → passes
17. ADDED, REMOVED and MODIFIED give the three agreed sentences, at `::error` and at `::warning`; a change outside the enum is No verdict: `T "three_agreed_sentences or outside_the_contracts_enum"` → passes
18. A rule-change violation is `::error file=models/ownership.json` and a table row, also when it names a merge commit: `T "rule_change_violation_is_an_error_on_ownership_json"` → passes
19. The four golden summaries match byte for byte, and 250 rows show 200 and "… and 50 more, see answer.json": `T "golden_summary_matches_byte_for_byte or table_of_250_rows"` → passes
20. pytest is green: `python -m pytest -q` → 0 failed (`tests/connector/test_golden.py` may skip only when the fixture repository cannot be reached)
21. Lint: `ruff check` → `All checks passed!`
22. Imports: `PYTHONPATH=Source lint-imports --no-cache` → ends `Contracts: 5 kept, 0 broken.`
23. `check.py` is untouched: `git diff --stat fbab320 HEAD -- Source/drifter/check.py` → prints nothing
24. The contract keeps the reporter and the check apart: `git grep -n "drifter.check | drifter.report" -- .importlinter` → one line
25. The spec names the reporter: `git grep -c "drifter report" -- docs/base/specifications.md` → 2 or more
26. The behavior and data-flow models name the reporter: `git grep -c "drifter report" -- docs/diagrams/behavior.md docs/diagrams/data-flow.md` → two lines, one per file
27. The module map names the reporter: `git grep -c "drifter.report" -- docs/diagrams/dependency.md` → 3 or more (the Core row, the contracts row and the new premise row each hold it)
28. The command's header names it: `git grep -n "^# .*report" -- Source/drifter/cli.py` → one line or more
29. The W-row names this Epic: `git grep -n "E13-reporter/EPIC.md" -- docs/state/WORK-ITEMS.md` → the W4-3 row
30. The W-row no longer says a flag: `git grep -n "one flag in" -- docs/state/WORK-ITEMS.md` → prints nothing

## Open questions

None is open. Settled before the draft:

- The card's Done lines 8 and 11 disagree: line 8 puts the differences beside a violation at `::warning`; line 11 expects, from a blocking fixture with 1 violation and 12 differences, the violation and 8 differences together at `::error`. The human answered in the drafting session on 2026-12-06: line 8 wins. With a violation listed, differences are `::warning` in both modes. Line 11's numbers are tested with `--advisory`, where both share `::warning` (the violation, 8 differences, "… and 4 more"), and blocking, where the same answer gives one `::error` and, at `::warning`, 9 differences and "… and 3 more". Done line 15 and `DESIGN.md` section 3 say so. Answer: line 8 wins; source: the card as corrected, `phase6-steps/live-2026-12-06/step-4.1.v2.md:108` ("corrected 2026-12-06"), diffed against `step-4.1.v2-before-line11.md:108`.
- Where the version comes from, whether `.importlinter` needs a line, and the exact fixed strings: the human left these three to the design (the drafting session's brief, 2026-12-06). `DESIGN.md` sections 1, 2 and 3 settle them, and section 3 marks each string as the card's or the design's. Answer: the version from `importlib.metadata`, holding against `pyproject.toml:9` and `PackageNotFoundError` where not installed (checked by this review); one changed line in `.importlinter` (`.importlinter:18` today reads `drifter.check`); strings as `DESIGN.md` section 3; the no-verdict golden `DESIGN.md:177` now agrees with the escape, which exempts the checked `code` (`DESIGN.md:185`, since 575ad5c).

## Review

RATIFY · design-reviewer at 9ae4f5c · 2026-12-06

- The one finding of the review at 60fcd3d is fixed. `DESIGN.md:220` now cites `.github/workflows/ci.yml:21`, and that line is `- run: pip install -r requirements.txt -r requirements-dev.txt`. The only other change since 60fcd3d is this Review section (`git diff 60fcd3d 9ae4f5c --stat`).
- Every claim holds at 9ae4f5c. The filled-copy check prints nothing for either file. These anchors say what is claimed: `check.py:102-122,210-235`; `cli.py:67-69,133-136`, and its header comment does not name `report` yet; `.importlinter:18` (`drifter.check`); `pyproject.toml:9` (`0.1.0`); `pod-contract.openapi.yml:339-379`; `dependency.md:16,62,104,123`; `behavior.md:94`; `data-flow.md:97`; `specifications.md:561,647`; `WORK-ITEMS.md:221` ("one flag in `cli.py`"); `test_cli.py:56,156,656,740`; and the E12 Epic, whose Goal (`:15`) gives an admin-less violation `owners: []`. `model-seam.md` and `models-folder.md` do not name the CLI's output. The card `step-4.1.v2.md` differs from `step-4.1.v2-before-line11.md` only at line 108, and its "Done when" items match Done lines 5 to 19 in order. ACT-1, ACT-2, ACT-3, REL-1, INV-1, INV-3, CLI-1 and VOL-1 say what the Epic cites them for. Re-runs gave these results: `python -m pytest -q` gave `583 passed`; `tests/drifter/test_cli.py` gave `131 passed`; `ruff check` gave `All checks passed!`; `PYTHONPATH=Source lint-imports --no-cache` gave `Contracts: 5 kept, 0 broken.`; the "KEPT (1 ignored import)" count was `2`; and `metadata.version('drifter')` raised `PackageNotFoundError`. I also ran a scratch copy of `Source/` with `.importlinter:18` changed to `drifter.check | drifter.report` and `cli.py` importing a stub `report.py`. It gave `5 kept, 0 broken`. When the stub also imported `drifter.check`, it gave `Entry points, services, core, generators BROKEN` and `4 kept, 1 broken`. Before the build, Done lines 3, 24 and 28 print nothing, lines 25 to 27 count nothing, and line 30 matches only the W4-3 row. Each `-k` expression in Done lines 5 to 19 and in the "Must stay true" rows matches a test that Steps 1 to 3 name.
- Not blocking: Step 1's drifted-checkout test takes its element id from a real check. If the builder picks a function name that holds `_`, an expected summary row written without escapes breaks at Step 2. Step 2's check would show it red.
- The open questions have sourced answers, and no row in `OPEN-DECISIONS.md` is needed.

Superseded, REVISE · design-reviewer at 60fcd3d · 2026-12-06

- One cited line fails. `DESIGN.md:220` gives `.github/workflows/ci.yml:22` as the source for "CI installs only the two requirements files". Line 22 is `- run: pytest`. The install is on line 21, `- run: pip install -r requirements.txt -r requirements-dev.txt` (`grep -n install .github/workflows/ci.yml` prints `21:`, and the line is the same at `fbab320`). The premise is true, but its anchor is wrong. For RATIFY, `DESIGN.md:220` must cite `.github/workflows/ci.yml:21`. The old Review entries below repeat `ci.yml:22`. They are history and need no change.
- Both findings of the review at 575ad5c are fixed. `DESIGN.md:29` and the Step 1 bullet now say the test makes `importlib.metadata.version` raise `PackageNotFoundError` itself, so it does not depend on how the runner was set up. `DESIGN.md:48` has the premise row quote `drifter.check \| drifter.report`, so Done line 27 gets its three lines: the Core row, the contracts row and the premise row.
- Every other claim holds at 60fcd3d. The filled-copy check prints nothing for either file. These anchors say what is claimed: `check.py:87,102-122,210-235`; `cli.py:67-69,133-136`; `.importlinter:18`; `pyproject.toml:9`; `pod-contract.openapi.yml:339-379`, with the four codes at `:373`; `dependency.md:16,62,104,123`; `behavior.md:94`; `data-flow.md:97`; `specifications.md:561,647`; `WORK-ITEMS.md:221`; `test_cli.py:56,156,656,740`; and the Goal of the closed E12 Epic, which says an admin-less violation has `owners: []`. The card at `phase6-steps/live-2026-12-06/step-4.1.v2.md` differs from `step-4.1.v2-before-line11.md` only at line 108. ACT-1, ACT-2, ACT-3, REL-1, INV-1, INV-3, CLI-1 and VOL-1 say what the Epic cites them for, and no row of `OPEN-DECISIONS.md` names E13. Re-runs: `python -m pytest -q` gave `583 passed`; `ruff check` gave `All checks passed!`; `PYTHONPATH=Source lint-imports --no-cache` gave `Contracts: 5 kept, 0 broken.`; the "KEPT (1 ignored import)" count was `2`; `metadata.version('drifter')` raised `PackageNotFoundError`. On a scratch copy of `Source/` with only line 18 set to `drifter.check | drifter.report` and `cli.py` importing a stub `report.py`, the run gave `5 kept, 0 broken`. With the stub importing `drifter.check`, it gave `Entry points, services, core, generators BROKEN` and `4 kept, 1 broken`. Each `-k` expression in Done lines 5 to 19, and in the "Must stay true" rows, matches a test that Steps 1 to 3 name. Done lines 3 and 28 print nothing before the build. The only match for Done line 30 is the W4-3 row.
- The open questions have sourced answers, and no row in `OPEN-DECISIONS.md` is needed.

Superseded, REVISE · design-reviewer at 575ad5c · 2026-12-06

- The test `test_without_an_installed_package_the_version_line_says_so` depends on the environment. `DESIGN.md:29` says it "lets the real lookup fail". The setup in `CLAUDE.md`, Commands, runs `pip install -e .`, and `DESIGN.md:221` shows that an installed package returns `0.1.0`. So the test passes in CI (`.github/workflows/ci.yml:22` installs only the requirements files) but fails wherever the package is installed. Step 1's check and Done line 20 would then depend on how the runner was set up. For RATIFY, `DESIGN.md:29` and the Step 1 bullet must say that the test makes `metadata.version` raise `PackageNotFoundError` (for example with monkeypatch) and does not rely on the package being absent.
- Done line 27 (`git grep -c "drifter.report" -- docs/diagrams/dependency.md` → 3 or more (the Core row, the contracts row and the new premise row each hold it)) is met only if the new premise row names `drifter.report`. Of the six edits in `DESIGN.md:43-48`, only the Core row (`:44`) and the contracts row (`:46`) are sure to contain it; the Public names and "Left out" edits write a bare `report`. For RATIFY, either `DESIGN.md:48` says the premise row quotes the new line `drifter.check \| drifter.report`, or Done line 27 expects 2 or more.
- Both findings of the review at 127707f are fixed. `DESIGN.md:185` exempts the no-verdict `code`, because it is checked against the four contract names (`docs/contract/pod-contract.openapi.yml:372`), and it still escapes `message`, so it agrees with the golden at `DESIGN.md:177`. Step 2 names `test_a_no_verdict_message_is_escaped_and_its_code_is_not` as the test that pins this. Step 1's first bullet now reads "One of two tests whose answer comes from a real check". The exemption is narrower than the card's "escapes every string" (`step-4.1.v2.md:19,68`), but a checked enum name cannot carry markup, and `MODELS\_NOT\_FOUND` would render the same. Not blocking.
- Every other claim holds at 575ad5c. The filled-copy check prints nothing for either file. The card's line 108 differs from `step-4.1.v2-before-line11.md:108` only by the correction the Open questions cite. The anchors hold: `check.py:87,102-122,210-235`; `cli.py:67-69,133-136`; `.importlinter:18`; `pyproject.toml:9`; `ci.yml:22`; `dependency.md:16,62,104,123`; `behavior.md:94`; `data-flow.md:97`; `specifications.md:561,647`; `WORK-ITEMS.md:221`; and `test_cli.py:56,156,656,740`. ACT-1, ACT-2, ACT-3, REL-1, INV-1, INV-3, CLI-1 and VOL-1 say what the Epic cites them for. Re-run results: `python -m pytest -q` gave 583 passed; `tests/drifter/test_cli.py` gave 131 passed, none skipped; `ruff check` gave All checks passed!; `PYTHONPATH=Source lint-imports --no-cache` gave Contracts: 5 kept, 0 broken.; and `metadata.version('drifter')` raised `PackageNotFoundError`. On a scratch copy of `Source/` with line 18 set to `drifter.check | drifter.report` and a stub `report.py` imported by `cli.py`, the run gave 5 kept; with `report.py` importing `drifter.check`, it gave `Entry points, services, core, generators BROKEN` and 4 kept, 1 broken. Before the build, Done lines 3 and 28 print nothing, and every `-k` expression in Done 5 to 19 matches a test that Steps 1 to 3 name.
- The open questions have sourced answers, and no row in `OPEN-DECISIONS.md` is needed.

Superseded, REVISE · design-reviewer at 127707f · 2026-12-06

- The no-verdict golden summary contradicts the summary escape. Section 4 escapes "every value from the answer", `_` included, but the golden at `DESIGN.md:177` prints the code unescaped as `MODELS_NOT_FOUND: models/scope.json is missing`. All four codes contain `_` (`docs/contract/pod-contract.openapi.yml:372`). The golden passes at Step 1, which has no escaping, and then breaks at Step 2, or the builder has to pick one rule on their own. For RATIFY, choose one: (a) `DESIGN.md:185` exempts `code` from the summary escape because it is a closed contract enum, or (b) the golden at `DESIGN.md:177` and the Step 1 test `test_a_no_verdict_answer_prints_no_verdict_with_its_code_and_exits_2` expect `MODELS\_NOT\_FOUND`. In either case, say in Step 2 which test pins it.
- Step 1 contradicts itself. Its first test is called "The only test whose answer comes from a real check", but `test_a_rule_change_violation_is_an_error_on_ownership_json_and_a_table_row` in the same step also takes its answer from `drifter check` on a temporary repository. For RATIFY, reword the first bullet, for example "one of two tests whose answer comes from a real check".
- Every other claim holds. The filled-copy check prints nothing for either file. These anchors exist on disk: `Source/drifter/check.py:87,102-122,210-235`, `Source/drifter/cli.py:67-69,133-136`, `docs/contract/pod-contract.openapi.yml:339-379`, `pyproject.toml:9`, `.importlinter:18` (layers line 3), `.github/workflows/ci.yml:22`, `docs/diagrams/dependency.md:16,62,92,104,123`, the section `docs/diagrams/behavior.md:94`, the `answer` row `docs/diagrams/data-flow.md:97`, `docs/base/specifications.md:561,647`, `docs/state/WORK-ITEMS.md:221` ("one flag in `cli.py`") and the four named tests in `tests/drifter/test_cli.py:56,156,656,740`. ACT-2, ACT-3, REL-1, INV-1, INV-3, CLI-1 and VOL-1 say what the Epic cites them for. Re-run at 127707f: `python -m pytest -q` gave 583 passed, `ruff check` gave All checks passed!, `PYTHONPATH=Source lint-imports --no-cache` gave Contracts: 5 kept, 0 broken., and the `drifter` metadata lookup raised `PackageNotFoundError`. Before the build, the Done grep lines 3, 24 and 28 match as intended: lines 3 and 28 print nothing, and line 24's literal `|` pattern matches `DESIGN.md:36`.
- The open questions have sourced answers, and no new row in `OPEN-DECISIONS.md` is needed.
