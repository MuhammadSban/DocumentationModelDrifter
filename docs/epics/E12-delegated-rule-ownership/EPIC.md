# E12: Delegated ownership of the rules

Status: ratified · Owner: Claude (Opus 5.5)

W-row: W0-8 in `docs/state/WORK-ITEMS.md` · Branch: `E12-delegated-rule-ownership`

## Goal

When this Epic closes, a change to `models/ownership.json` is judged by who may make it (OWN-4), not as an ordinary path. A rule's owners at the base may change that rule's owners. Anyone may add a rule after all the others, because the first matching rule wins and a new last rule claims only paths no rule owns (OWN-6). Every other change (a rule removed, inserted before another, moved, or its pattern rewritten) needs a rules admin: an owner, at the base, of the admin rule, the first rule whose pattern is exactly `models/ownership.json`. So a non-owner who adds themselves to a rule is a violation in the push that does it, and the two-push self-grant that step 3.2 (Epic E11) left open is closed. `drifter init` writes the admin rule first in `ownership.json` and the line `/models/` followed by that email in a CODEOWNERS file, both for the person who runs it (OWN-5); `POST /system/generate` writes neither and the goldens do not move. Both ways in, `drifter check` and `POST /system/analyze`, give the same answer. It is Phase 6 build order step 3.3, and the tag (4.3) waits on it.

The judge in its smallest form, as agreed in the grilling of 2026-12-06:

- It runs only when `ownership.json` at the base and at the head differ (`Sources.base_models` against `Sources.models`, which E11 already reads). No new read.
- Rules are matched by exact pattern text, by position: the change is "owners only, or rules added at the end" when the head's first N patterns are the base's N patterns in the same order. Anything else is structural. Owners are compared as lowercase sets.
- Allowed: an owners change of rule i, to rule i's owners at the base and the rules admins (OWN-4); an added last rule, to anyone (OWN-6); a structural change, to the rules admins only. On a base with no admin rule nobody may make a structural change, and its violation names `owners: []`.
- Judged per range: every author of a non-merge commit in base..head that touches `models/ownership.json` must be allowed every change between base and head. When no non-merge commit touches it, the authors of the merge commits in the range are judged instead (grilling Q1 (b)).
- A violation is one per judged commit not allowed: the commit, its author, the path `models/ownership.json`, and as `owners` the people allowed every change (the admins, plus the owners every changed rule shares). No contract schema changes.
- `check_ownership` stops judging `models/ownership.json` as an ordinary path; the rules judge is the only thing that judges it.

Out of scope: judging commit by commit; `git log -c` to see what a merge changes (tried in the grilling and dropped, Q15); `scope.json` per key (steps 8.6 and 8.4); a notice from `drifter check` when there is no admin rule (OWN-5, D3.1); changing init's refusal codes, which are CLI-1's and step 7.8's to change.

## Relies on

- Models: `docs/diagrams/model-seam.md` (changes: the ownership half of "One check" gains the rules judge); `docs/diagrams/data-flow.md` (changes: the ownership check's rows and arrow, the `drifter init` writer row, a premise); `docs/diagrams/behavior.md` (changes: the Drift row's cause, "Proposed to Baselined" at :110, which calls `/models` the only write into the repository, "Drifted and back", the init premise); `docs/diagrams/models-folder.md` (changes: the `drifter init` row of "Who writes /models"); `docs/diagrams/dependency.md` (changes: the accDescr at :10 and the label at :40, which call the developer committing /models the only write into the repository; no import changes).
- Rulings: OWN-4 (delegated ownership; supersedes OWN-3 in part and W0-7's "Not: S3"), OWN-6 (anyone may add a rule after all the others; supersedes OWN-4 in that part), OWN-7 (the evil-merge limit is S4's; INV-2 names it and S4), CON-1 (the two contract sentences this Epic makes untrue are Team 15 deviations in spec §5.1; no contract file changes), OWN-5 (init writes the admin rule and the CODEOWNERS line; no notice from check; supersedes W0-7's line on init), OWN-3 (reads: INV-2's full promise, before the tag), W0-7 (reads: S1 + S4, G1), OWN-1 and OWN-2 (reads: the base read is E11's and unchanged), D7.4 (reads: a forged email is S4's; INV-2 names S4), CLI-1 (reads: an open row, init's exit codes stay).
- Invariants: INV-1 (reads: the goldens stay byte-identical), INV-2 (changes: its Check text, its rulings and the tests it names; the grade is the human's to approve), INV-3 (reads: no import changes).

## Steps

One commit per step, made after the step's check passes. Every new test is written first and seen red, each through the CLI's `main()` on a temporary repository unless it says otherwise; a guard that cannot be red is seen green before and after the change and is named as a guard. Test names below are the names to use.

### Step 1/3: Judge a change to ownership.json by who may make it

`Source/drifter/check.py` gains `ADMIN_PATTERN = "models/ownership.json"` and `check_rules(base_rules, head_rules, commits)`, which returns violations as described in the Goal; `answer` adds them to the `ownership` list, sorted by commit then path as today. `check_ownership` skips the path `ADMIN_PATTERN`. Merges stay unjudged in `check_ownership`.

Base rules used below, called RULES: `models/**` owned by cal, then the admin rule owned by ana, then `src/**` and `docs/**` owned by bea. With `models/**` first, today's check gives `models/ownership.json` to cal as an ordinary path, so each test below that uses RULES is red today.

New tests in `tests/drifter/test_cli.py`, written first:

- `test_a_non_owner_who_adds_themselves_to_a_rule_in_a_push_of_its_own_is_a_violation`: base `docs/**` owned by bea, no admin rule. Zed adds himself to it in a push of its own: exit 1, one violation, path `models/ownership.json`, owners `["bea@x.com"]` (exit 0 today). Then zed edits `docs/a.md`, and the check from the original base, as a pull request's check sees it, gives two violations: the grant commit on `models/ownership.json` and the edit on `docs/a.md` (grilling Q4). Red today.
- `test_an_owner_of_a_rule_may_add_a_teammate_to_it`: on RULES, bea adds dan to `docs/**`: exit 0. Red today.
- `test_a_non_rules_admin_who_inserts_removes_or_reorders_rules_is_a_violation`, parametrized over insert-before, remove and reorder: on RULES, cal does each: exit 1, one violation on `models/ownership.json`, owners `["ana@x.com"]`. Red today (cal owns the path through `models/**`).
- `test_a_rules_admin_may_insert_remove_or_reorder_rules`, the same three changes by ana: exit 0. Red today.
- `test_anyone_may_add_a_rule_after_all_the_others`: on RULES, zed adds `lib/**` owned by zed as the last rule: exit 0. Red today.
- `test_on_a_base_with_no_admin_rule_anyone_may_add_the_first_one_a_stated_limit`: base `docs/**` owned by bea; zed adds the admin rule, owned by zed, as the last rule: exit 0. The stated limit of OWN-5: a repository set up before this step. A guard: green today and after.
- `test_a_structural_change_on_a_base_with_no_admin_rule_is_a_violation_naming_nobody`: base `docs/**` and `src/**` owned by bea, no admin rule; bea removes `src/**`: exit 1, owners `[]` (grilling Q3). Red today.
- `test_a_rules_change_made_only_in_a_merge_commit_is_judged_on_the_merges_author`: zed merges `main` into his branch with `--no-commit`, adds himself to bea's `docs/**` inside the merge, and commits it; no non-merge commit in the range touches `ownership.json`. Exit 1, one violation on the merge commit, author zed (grilling Q1 (b)). Red today.
- `test_an_evil_merge_beside_an_allowed_change_to_the_same_rule_passes_a_stated_limit`: bea, on her own branch, adds cal to `docs/**`; zed merges bea's branch into his and adds himself to `docs/**` inside the merge; the check of zed's head from the base before both: exit 0. Bea is allowed the whole change to her rule, so the merge is not judged. A guard: green today and after.
- `test_a_base_older_than_the_target_tip_can_flag_an_accepted_rule_change_a_stated_limit`: base `docs/**` owned by bea and `src/**` owned by cal, no admin rule. On `main` bea adds dan to `docs/**`; on a branch from the base cal adds eve to `src/**`, then merges `main` in. Checked from the old base: exit 1, two violations on `models/ownership.json`, bea's and cal's, owners `[]`: each must be allowed the other's change (grilling Q2, the cost of judging per range). Red today.

New test in `tests/connector/test_analyze_drift.py`, written first:

- `test_a_non_owner_adding_themselves_to_a_rule_is_the_same_violation_through_the_route`: `POST /system/analyze` gives the violation on `models/ownership.json`, byte-identical to `drifter check`'s answer. Red today.

Existing tests whose expected answer changes, because the grant commit now also breaks the rules: `test_a_non_owner_who_grants_themselves_ownership_in_the_same_push_is_a_violation` and `test_a_grant_in_one_commit_and_an_edit_in_the_next_are_a_violation_with_the_push_base` in `test_cli.py`, and `test_a_self_grant_in_one_push_is_the_same_violation_through_the_route`, each gaining one violation on `models/ownership.json`. `test_a_non_owner_who_edits_only_ownership_json_where_no_rule_owns_it_passes` pinned the hole this step closes and is removed; the first new test replaces it. Every other ownership test stays as it is.

- Files: `Source/drifter/check.py`, `tests/drifter/test_cli.py`, `tests/connector/test_analyze_drift.py`
- Check: `python -m pytest tests/drifter/test_cli.py tests/connector/test_analyze_drift.py -q` → all pass, none skipped
- Trailer: `Step: 1/3`

### Step 2/3: drifter init writes the admin rule and the CODEOWNERS line (OWN-5)

`generate_models` gains a keyword `admin: str | None = None`; when given, `ownership.json` starts with the admin rule `{"owners": [admin], "pattern": "models/ownership.json"}` before the proposed rules. `POST /system/generate` does not pass it. `drifter init` reads `git config user.email` in the checkout, lowercases it, and passes it. With no email set it writes nothing, prints `drifter: set git user.email; init names you as the first rules admin` on stderr and exits 1, the code its other refusal uses (grilling Q9, Q13). After writing `/models`, init appends the line `/models/` and the email to the first of `.github/CODEOWNERS`, `CODEOWNERS` and `docs/CODEOWNERS` that exists, the order GitHub reads them in, keeping every line, or creates `.github/CODEOWNERS` when none exists. A file that already has a line whose pattern is `/models/` is left alone, so `--force` never adds a second line (Q10). When it writes the line, init prints on stderr: `drifter: wrote "/models/ ana@x.com" to .github/CODEOWNERS; GitHub accepts an email there only if it belongs to a GitHub account, and not for managed users`, with the runner's email and the file written (Q11).

Tests that run `drifter init` set `user.email` in the test repository's own config, so they do not depend on the machine's global config.

New tests in `tests/drifter/test_cli.py`, written first:

- `test_init_writes_the_admin_rule_first_for_its_runner`: the first rule of the written `ownership.json` is the admin rule owned by the runner's email, lowercased. Red today.
- `test_init_writes_the_models_line_in_a_new_github_codeowners_and_says_what_github_accepts`: `.github/CODEOWNERS` is `/models/ ana@x.com\n`, and stderr carries the notice. Red today.
- `test_init_appends_to_an_existing_codeowners_keeping_every_line`: a root `CODEOWNERS` with two lines keeps them and gains the line at its end; `.github/CODEOWNERS` is not created. Red today.
- `test_init_force_adds_no_second_models_line`: init, then `init --force`: the file holds one `/models/` line. Red today.
- `test_init_leaves_a_codeowners_with_a_models_line_alone`: a `.github/CODEOWNERS` that already names `/models/` keeps its bytes. A guard: green today and after.
- `test_init_without_a_git_email_refuses_with_exit_1_and_writes_nothing`: with no global, system or local `user.email` (`GIT_CONFIG_GLOBAL` pointed at an empty file, `GIT_CONFIG_NOSYSTEM=1`): exit 1, no `/models`, no CODEOWNERS. Red today.

Changed test in `tests/connector/test_generate.py`: `test_the_four_texts_equal_drifter_init_byte_for_byte` becomes `test_the_four_texts_equal_drifter_init_but_for_the_admin_rule`: the three other files are byte-identical, `ownership.json` is init's without its first rule, and the route writes no CODEOWNERS into the clone. Red today. `test_init_writes_four_canonical_files` gains the admin rule in its expected `ownership.json`.

- Files: `Source/drifter/check.py`, `Source/drifter/cli.py`, `tests/drifter/test_cli.py`, `tests/connector/test_generate.py`, `tests/connector/test_analyze_drift.py`, `tests/connector/test_javascript_analysis.py`
- Check: `python -m pytest tests/drifter tests/connector/test_generate.py tests/connector/test_model_golden.py tests/connector/test_analyze_drift.py tests/connector/test_javascript_analysis.py -q -rs` → all pass, 0 skipped
- Trailer: `Step: 2/3`

### Step 3/3: Bring the spec, the models, the glossary and the queue in line (R2, R6)

- `docs/base/specifications.md` §5.1: two Team 15 deviations, as CON-1 rules: `POST /system/generate` returns each file as `drifter init` writes it except the admin rule in `ownership.json` (T-33 compares only the other three files), and a violation on `models/ownership.json` can name a merge commit and has as `owners` the people allowed the change, the rules admins, the changed rule's owners or nobody (the schema is unchanged).
- `docs/base/specifications.md`: REQ-02 (:160), which says the check judges every non-merge commit, adds the merge commits the rules judge may judge; :523, which says `/generate` returns the files as `drifter init` would write them, adds "except the admin rule". §3.2: the init paragraph (:241-250) says init writes the admin rule first for its runner and the `/models/` CODEOWNERS line, and that `POST /system/generate` writes neither. "Comparison" (:251-266) says `models/ownership.json` is judged by the rules judge, not as an ordinary path, with the three kinds of change, the rules admins, the merge case and the stated limits below.
- `docs/diagrams/model-seam.md`: the ownership half of "One check" and its accDescr gain the rules judge, comparing the rules at the base and the head.
- `docs/diagrams/data-flow.md`: the ownership check's row (:95) and arrow, the `drifter init` row of "Who writes /models" (:76), which now also writes a CODEOWNERS line, and the premise at :132.
- `docs/diagrams/behavior.md`: the Drift row (:79) names a change to the rules by someone who may not make it; "Proposed to Baselined" (:110) no longer says `/models` is the only write into the repository; "Drifted and back" (:111) and the init premise (:145).
- `docs/diagrams/dependency.md`: the accDescr (:10) and the label (:40) no longer call committing /models the only write into the repository: the developer also commits the CODEOWNERS line init writes.
- `docs/diagrams/models-folder.md`: the `drifter init` row of "Who writes /models" (:96).
- `GLOSSARY.md`: the one new term, **Rules admin**, readable on its own (grilling Q14). No other term.
- `docs/invariants/INVARIANTS.md`: INV-2 cites OWN-4, OWN-5, OWN-6 and OWN-7, names this step's tests, the evil-merge limit and S4 (OWN-7, D7.4), and does not claim the full promise from the check alone (OWN-7). Its wording and grade are shown to the human and committed only with their approval.
- `docs/state/WORK-ITEMS.md`: the new row W0-8 names this Epic; the W0-7 row's difficulty cell no longer reads "Unknown (deciding)"; W4-1's Depends on names W0-8, as the build order's 4.3 lists 3.3 in its "after".

The stated limits, each written in spec §3.2 and listed as an item for step 4.4's adopter docs:

1. A base older than the target branch's tip can show another team's accepted rule change as new; judged per range, each author touching `ownership.json` must be allowed every change in the range, so two leads who each change their own rule in one range are both flagged.
2. A change hidden in a merge commit passes when it shares a range with a change by an author allowed to make it (OWN-7). The limit is as wide as the rights of the allowed author in the range, so beside a rules admin's commit any hidden change passes; adopters should keep the admin rule short and rely on S4 (required review of `/models/`) for review.
3. On a base with no admin rule anyone may add the first one (OWN-5, OWN-6).
4. What adopters will notice: a broader rule such as `models/**` no longer protects `ownership.json` as an ordinary path, anyone may append a rule after all the others, and only the first rule whose pattern is exactly `models/ownership.json` names the rules admins.

- Files: `docs/base/specifications.md`, `docs/diagrams/model-seam.md`, `docs/diagrams/data-flow.md`, `docs/diagrams/behavior.md`, `docs/diagrams/dependency.md`, `docs/diagrams/models-folder.md`, `GLOSSARY.md`, `docs/invariants/INVARIANTS.md`, `docs/state/WORK-ITEMS.md`
- Check: `git grep -ci "rules admin" -- docs/base/specifications.md docs/diagrams/model-seam.md docs/diagrams/data-flow.md docs/diagrams/behavior.md docs/diagrams/models-folder.md GLOSSARY.md docs/invariants/INVARIANTS.md` → seven lines, one per file
- Trailer: `Step: 3/3`

## Done criteria

Each line is a command and the output that means done. The auditor re-runs every line at HEAD.

Baseline, the same for every Epic:

1. CI green: `gh run list --commit $(git rev-parse HEAD) --limit 1 --json conclusion --jq ".[0].conclusion"` → `success`
2. Spec lines updated: `git diff 2bc0693...HEAD -- docs/base/specifications.md` (2bc0693 is this Epic's base) → REQ-02, the init paragraph and "Comparison" of §3.2, the `/generate` line and the two §5.1 deviations (CON-1) are in the diff
3. No open row for this Epic: `git grep -n "E12" -- docs/decisions/OPEN-DECISIONS.md` → prints nothing
4. The human accepts. The one line that is the human's word and not a command: it comes after lines 1 to 3 and the Epic's own lines pass.

This Epic's own:

5. The card's tests pass: `python -m pytest -q tests/drifter/test_cli.py tests/connector/test_analyze_drift.py tests/connector/test_generate.py -k "adds_themselves_to_a_rule or adding_themselves_to_a_rule or add_a_teammate or non_rules_admin_who_inserts or rules_admin_may_insert or add_a_rule_after_all or no_admin_rule_anyone_may or no_admin_rule_is_a_violation or only_in_a_merge_commit or evil_merge_beside or older_than_the_target_tip or admin_rule_first or new_github_codeowners or existing_codeowners or no_second_models_line or codeowners_with_a_models_line or without_a_git_email or but_for_the_admin_rule"` → 22 passed (14 in Step 1's `test_cli.py`, counting each parametrized case, 1 through the route, 7 in Step 2)
6. The hole's pin is gone: `git grep -n "edits_only_ownership_json_where_no_rule_owns_it_passes" -- tests` → prints nothing
7. No combined-diff log: `git grep -n "^LOG_ARGS = " -- Source/drifter/check.py` → one line, holding none of `"-c"`, `"--cc"` and `"-m"`
8. pytest is green: `python -m pytest -q` → 0 failed (`tests/connector/test_golden.py` may skip only when the fixture repository cannot be reached)
9. The goldens are byte-identical, and their test runs: `python -m pytest tests/connector/test_model_golden.py -q -rs` → all passed, 0 skipped; and `git diff --stat 2bc0693 HEAD -- docs/contract` → prints nothing
10. Lint and imports: `ruff check` → `All checks passed!`; `PYTHONPATH=Source lint-imports` → 5 kept, 0 broken
11. The docs name the rules admin: `git grep -ci "rules admin" -- docs/base/specifications.md docs/diagrams/model-seam.md docs/diagrams/data-flow.md docs/diagrams/behavior.md docs/diagrams/models-folder.md GLOSSARY.md docs/invariants/INVARIANTS.md` → seven lines, one per file
12. The W-rows: `git grep -n "E12-delegated-rule-ownership/EPIC.md" -- docs/state/WORK-ITEMS.md` → the W0-8 row; `git grep -n "Unknown (deciding)" -- docs/state/WORK-ITEMS.md` → prints nothing; `git grep -n "^| W4-1 .*W0-8" -- docs/state/WORK-ITEMS.md` → the W4-1 row
13. INV-2 cites OWN-4 and names the tests: `git grep -n "^| INV-2 .*OWN-4.*adds_themselves_to_a_rule_in_a_push_of_its_own" -- docs/invariants/INVARIANTS.md` → the INV-2 row; the human approved its wording and grade

## Open questions

The human answered these in the grilling of 2026-12-06; each is now a fact of this Epic, and none needs a row:

- A rules change that arrives only through a merge commit: the merge's author is judged when no non-merge commit in the range touches `ownership.json` (Q1 (b)). `git log -c` was tried instead and dropped: it flags whoever merges two parallel rule changes (Q15).
- A base older than the target branch's tip: a known false alert, the cost of judging per range; pinned by a test and documented in step 4.4 (Q2).
- A change hidden in a merge beside an allowed author's change to the same rule passes: a stated limit, covered by S4, an item for step 4.4 (the human, after Q15).  Ruled: OWN-7.
- A structural change on a base with no admin rule is a violation with `owners: []` (Q3).
- Anyone may add a rule after all the others (the card and the grilling): OWN-4 as filed said a new rule needs an admin; ruled: OWN-6.
- The card's "the edit they then push is a violation too" means the edit checked from the original base, as a pull request's check sees it (Q4).
- `owners` in a rules violation is the people allowed every change (Q5); the rules admins are the owners, at the base, of the first rule whose pattern is exactly `models/ownership.json` (Q6); rules are matched by position over the base's patterns, owners as lowercase sets (Q7).
- `check_ownership` always skips `models/ownership.json` (Q8); the change adopters will notice is a stated limit and an item for step 4.4.
- `drifter init` with no git `user.email` refuses with exit 1, the code of its other refusal; init's refusal codes are CLI-1's and step 7.8's to change (Q9, Q13).
- Which CODEOWNERS file, and an existing `/models/` line (Q10); init's notice on stderr (Q11).
- The glossary term is "Rules admin", and the rule is the "admin rule" (Q14).

Rows from the design review of 99273f7, each now ruled by the human (2026-12-06) and removed from `OPEN-DECISIONS.md`: E12-a (`/generate` and the contract) and E12-b (`OwnershipViolation` and the contract), CON-1; E12-c (appending a rule), OWN-6; E12-d (the evil-merge limit and INV-2), OWN-7.

Left to the human during the build, not an open row: INV-2's wording and grade (Step 3).

## Review

RATIFY · design-reviewer at 54e2fbf · 2026-12-06

What holds: the filled-copy check prints nothing for `EPIC.md` and `DESIGN.md`. `git diff --stat 2bc0693 HEAD -- Source tests` prints nothing, so the earlier run's code checks (every `DESIGN.md` premise, each "Red today" and both guards, the 14-case prototype, the 563 baseline) still cover this draft; Done line 5 still selects nothing today (133 deselected). No open row remains: `git grep -n "E12" -- docs/decisions/OPEN-DECISIONS.md` prints nothing. Each earlier finding is answered on disk:

- Done line 7 now reads `LOG_ARGS` alone and passes at HEAD: one line, holding none of `"-c"`, `"--cc"`, `"-m"`. (`Source/drifter/check.py:41`)
- `/generate` versus init's bytes (E12-a) and `OwnershipViolation`'s description (E12-b): ruled as Team 15 deviations in spec §5.1 with no contract file change; Step 3 adds both deviations, Done line 2 looks for them, and Done line 9 keeps `docs/contract` unchanged, as CON-1 forecloses editing it. (RULED/CON-1; `docs/base/specifications.md:445-475`)
- Appending a rule (E12-c): OWN-6 allows anyone to add a rule after all the others and keeps insert, remove, move and pattern rewrite with the rules admins, and only the first `models/ownership.json` rule names them, as the Goal, `DESIGN.md:16-17` and Step 1's tests say. (RULED/OWN-6)
- The evil-merge limit (E12-d): OWN-7 gives it to S4; Step 3 has INV-2 name the limit and S4 and not claim the full promise from the check alone, and `DESIGN.md:50` says the same. (RULED/OWN-7, RULED/D7.4)
- R2 and R6: Step 3 now covers REQ-02 (`docs/base/specifications.md:160`), the `/generate` line (`:523`) and `dependency.md:10` and `:40`, and `DESIGN.md:25` no longer says `dependency.md` does not change. A search of `docs/base` and `docs/diagrams` for "only write", "as drifter init", "init would" and "non-merge" found no other line at levels 5 to 6 that this Epic makes untrue; the "non-merge" labels at `data-flow.md:37` and `model-seam.md:69` fall under Step 3's "ownership check's row and arrow" and "ownership half of One check".

Not blocking, for the build or the human:

- Done line 13 checks that INV-2 cites OWN-4 and names a test, but not OWN-7's demand that it name the evil-merge limit and S4; a regex such as `"^| INV-2 .*OWN-7.*S4"` would make that a command too. Today it rests on Step 3's text and the human's approval. (RULED/OWN-7, Forecloses line 3)
- Step 3's two new §5.1 deviations should sit where they keep "Two deviations from v1.1" and "Everything else in the contract this system follows as written" true, as the volatility exception does in its own paragraph. (`docs/base/specifications.md:458`, `:469-472`)
- Spec §7.1 says the GitHub integration gives "each non-merge commit's author email and changed paths"; the reader is unchanged, but the rules judge now uses merge commits' authors, so the line could say so. (`docs/base/specifications.md:598`)
- Carried from the earlier run: OWN-3 still forecloses "drifter init writing the rule that owns the two rule files", and OWN-5 supersedes only W0-7's line. The admin rule owns `models/ownership.json` alone, so it is not that rule. (RULED/OWN-3, RULED/OWN-5)

Questions that need a row in `docs/decisions/OPEN-DECISIONS.md`: none.

### Earlier run

REVISE · design-reviewer at 99273f7 · 2026-12-06

What holds, so the next draft need not re-verify it: the filled-copy check prints nothing for both files; every `file:line` premise in `DESIGN.md` holds (`check.py:41`, `:98-113`, `:256-279`, `:288-296`, `:305-334`, `:375-395`; `cli.py:72-80`; `analysis.py:156`; `ownership_model.py:29`, `:109`; `pod-contract.openapi.yml:354-364`; a scratch evil merge lists no path under `LOG_ARGS`); the baseline is 563 passed; the cited diagram and spec lines say what Step 3 says they say. Step 1's ten scenarios, written as scratch tests through `main()` against the code at 2bc0693: 12 failed and 2 passed, the two being the guards (no-admin-first-rule, evil merge), so every "Red today" and both guards hold. A prototype `check_rules` built as `DESIGN.md` describes passes all 14 cases, and the full suite under it fails exactly the four tests Step 1 names as changing or removed, nothing else. Done line 5 collects nothing today (133 deselected), and its 18 keywords match exactly the 22 named tests. `ruff check`, `lint-imports` (5 kept) and `test_model_golden.py` (32 passed, 0 skipped) are green at HEAD.

- Done line 7 can never pass: `git grep -n "\"-c\"" -- Source/drifter/check.py Source/GitHub_Connector/fetch.py` prints `fetch.py:104` and `fetch.py:172` today, both `git -c` calls that set a config value, and out of scope. Replace it with a check on `LOG_ARGS` alone, for example `git grep -n "^LOG_ARGS = " -- Source/drifter/check.py` → one line holding none of `"-c"`, `"--cc"`, `"-m"`. (`Source/GitHub_Connector/fetch.py:104`, `:172`)
- Step 2 contradicts the pod contract (level 2): `/generate` "Returns the exact text of each /models file as drifter init would write it" and `GenerateResult.files` is "byte for byte as drifter init writes it"; after Step 2 init's `ownership.json` has the admin rule and the route's does not. A contract change needs both teams (`pod-contract.md` §10), and Done line 9 forbids one. Needs the human's call in a row, OPEN-DECISIONS E12-a below, before RATIFY. (`docs/contract/pod-contract.openapi.yml:70-71`, `:391`)
- Step 1 contradicts the pod contract's `OwnershipViolation`: "A non-merge commit changed a path whose owners do not include its git author", `owners` "The matching rule's owners". Q1 (b) puts a violation on a merge commit, and Q5 gives `owners` as the allowed set: `["ana@x.com"]` where the matching rule (`models/**`) is cal's, `[]` where no rule is. The schema passes; the described meaning does not. Needs a row, E12-b, or a violation shape the description already covers. (`docs/contract/pod-contract.openapi.yml:356`, `:363`; grilling Q1 (b), Q5)
- "Anyone may add a rule after all the others" (Goal, Step 1's `test_anyone_may_add_a_rule_after_all_the_others` and `..._no_admin_rule_anyone_may_add_the_first_one...`, stated limit 3) contradicts OWN-4 as filed: "anything else (a new rule, a removed rule, a changed order) needs someone on the admin list". The grilling is not a ruling on file. Needs a row, E12-c, or the human's superseding ruling. (RULED/OWN-4)
- The evil-merge stated limit (Step 1's `test_an_evil_merge_beside_...`, stated limit 2) lets a non-owner grant themselves a rule through a merge beside an allowed author's change, so INV-2's second half does not fully hold; OWN-4 keeps OWN-3's "INV-2 keeps its full promise", and unlike the forged email (D7.4) no ruling hands this case to S4. INV-2's approval in Step 3 is not a ruling. Needs a row, E12-d. (RULED/OWN-3, RULED/OWN-4, RULED/D7.4)
- R2 and R6: Step 3 misses lines this Epic makes untrue. Spec :523 "POST /system/generate ... returns the exact text of the four /models files, as drifter init would write them" (Step 2); spec :160, REQ-02, "check every non-merge commit ... against the ownership rules" (Q1 (b) judges a merge's author); `dependency.md:10` and `:40`, "the only write into the repository is the developer committing /models", the same claim Step 3 fixes at `behavior.md:110`, now that the developer also commits CODEOWNERS. Add them to Step 3 and drop "dependency.md does not change" from Relies on and `DESIGN.md`, or say why each stays true. (`docs/base/specifications.md:160`, `:523`; `docs/diagrams/dependency.md:10`, `:40`)
- Not blocking, for the human: OWN-3 forecloses "drifter init writing the rule that owns the two rule files", and OWN-5 supersedes only W0-7's line of the same text. The admin rule owns `ownership.json` alone, so it is not that rule, but OWN-5's Supersedes line could name OWN-3's line too. (RULED/OWN-3, RULED/OWN-5)

Questions that need a row in `docs/decisions/OPEN-DECISIONS.md` (the human's call, R1): E12-a, `/generate` versus init's bytes in the contract; E12-b, `OwnershipViolation`'s description for a rules violation; E12-c, whether OWN-4 lets anyone append a rule; E12-d, whether the evil-merge limit narrows INV-2's full promise.
