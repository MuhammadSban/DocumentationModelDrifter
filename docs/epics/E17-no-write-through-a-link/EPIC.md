# E17: The CLI never writes through a link

Status: draft · Owner: Kaan Kanadasi, with Claude (Opus 5.5)

W-row: W7-5 in `docs/state/WORK-ITEMS.md` · Branch: `E17-no-write-through-a-link`

## Goal

When this Epic closes, `drifter init` and `drifter update` refuse to write when a path they are about to write is a symbolic link or a Windows junction: they print that path to stderr, write nothing at all and exit 1. This closes threat T20 (`docs/diagrams/threat-model.md`), Phase 6 build order step 7.5, a release gate: today `_write` and `_own_models` (`Source/drifter/cli.py:113-142`) write with `write_bytes` without looking at what sits at the path, so a repository that commits `models`, one of its four files, a CODEOWNERS file, `.github` or `docs` as a link makes the developer's own `init` or `update` write wherever the link points, outside the checkout. One function holds the check; init calls it once, first, with `models`, its four files, `.github`, `docs` and the three CODEOWNERS paths, and update calls it once, first, with `models` and its four files. Adopters and every developer who runs the CLI on a repository they did not write need it.

Out of scope, by the human's decisions of 2026-12-07: `drifter check`, which reads regular files only (`Source/drifter/check.py:43`); a stricter design that resolves each path and requires it inside the checkout; the append in `Source/drifter/report.py:63`, whose path comes from the runner's `GITHUB_STEP_SUMMARY` variable, not from the repository; the exit codes of crashes, step 7.8; the pod contract.

## Relies on

Everything this Epic reads or changes, found by looking before the steps are written.

- Models: `docs/diagrams/behavior.md` (changes: the CLI paragraph `:106` becomes a table of how init and update end, with the new ending; the lifecycle bullets "No models to Proposed" `:124` and "Drifted and back" `:126`; the premises `:160-161`); `docs/diagrams/data-flow.md` (changes: the line under the diagram, `:68`; the writer rows `drifter init` `:76` and `drifter update` `:77`; the premises `:132-133`; the diagram itself is unchanged, since a refused run writes nothing); `docs/diagrams/models-folder.md` (changes: the same two writer rows, `:96-97`, which repeat data-flow's); `docs/diagrams/dependency.md` (reads: no import changes, `drifter.cli` imports nothing new); `docs/diagrams/model-seam.md` (reads: untouched). At level 8: `docs/diagrams/threat-model.md` (changes: T20's rows `:250`, `:286`, `:335` and the counts `:365-367`) and `docs/diagrams/threat-model-cli.md` (changes: the node "drifter init, drifter update", its `accDescr` and its row under "Checked against the models").
- Rulings: OWN-5 (reads: init names its runner in CODEOWNERS; the CODEOWNERS paths and their order are unchanged); CLI-1 (reads: an open row on the exit code of a git failure, not this Epic's; the refusal's exit 1 is the human's decision of 2026-12-07, below). The human's decisions of 2026-12-07 for this step, given in the session's brief and not filed under `RULED/`: refuse on `is_symlink()` or `is_junction()`; print the path, write nothing, exit 1; one function, called once at the start of each command; test the dangling link; symlink tests skipped on Windows and proven in CI; one junction test, Windows only, proven locally; Epic work.
- Invariants: INV-1 (reads: without a link, init and update write the same bytes as before); INV-2 (reads: untouched); INV-3 (reads: `drifter.cli` imports nothing new). None is about where the CLI writes, and this Epic adds none: `grep -n -i "init\|update\|link" docs/invariants/INVARIANTS.md` matches only INV-2's row.

## Steps

One commit per step, made after the step's check passes. `P` stands for `python -m pytest -q -p no:cacheprovider`, run in the environment of `CLAUDE.md`'s Commands. Every new test is written first and seen red. The six symlink tests are skipped on Windows; the red-then-green loop for them runs under WSL Ubuntu (`wsl -d Ubuntu`), which is the loop, not the proof: the proof is CI on Linux (Done 8) and one CI run on macOS from a scratch branch (Step 4, Done 17).

### Step 1/4: Refuse a link before init or update writes

`Source/drifter/cli.py`: one new function, `_refuse_links(top, names) -> bool`, returns true, after printing `drifter: NAME is a link; init and update write nothing through a link` to stderr for the first of `names` under `top` that `is_symlink()` or `is_junction()`; false otherwise. `_init` calls it first, right after `_models_folder`, with `models`, `models/` joined with each of `MODEL_FILES`, `.github`, `.github/CODEOWNERS`, `CODEOWNERS`, `docs` and `docs/CODEOWNERS`, and returns 1 when it is true. `main`'s `update` branch calls `_models_folder` first, then `_refuse_links` with `models` and its four files, and returns 1 when it is true, before `regenerate_models` reads anything. The header comment (`:1-13`) gains one sentence. `pyproject.toml`: `[tool.pytest.ini_options]` with `addopts = "-rs"`, so every run, CI's included, lists each skipped test and its reason.

Tests, appended to `tests/drifter/test_cli.py` under a new section; existing tests are not edited. A helper snapshots everything under `tmp_path` (the checkout and the outside folder) without following links: each file's bytes, each link's target, each folder. Each refusal test asserts exit 1, the stderr line, and the snapshot unchanged, which covers "the outside target is unchanged byte for byte" and "the checkout's own files are as they were".

- `test_update_refuses_a_model_file_linked_outside_the_checkout`: committed `/models`, then `models/structural.json` a link to an outside file.
- `test_init_force_refuses_a_model_file_linked_outside_the_checkout`: the same link, `init --force`.
- `test_init_refuses_models_linked_to_an_empty_outside_folder`: `models` a link to an empty outside folder, plain `init`.
- `test_init_refuses_a_dangling_link_and_creates_nothing`: `models/structural.json` a link to an outside path that does not exist, plain `init`.
- `test_init_refuses_a_codeowners_linked_outside_the_checkout`: `.github/CODEOWNERS` a link to an outside file; no `/models` is written.
- `test_init_refuses_a_github_folder_linked_outside_the_checkout`: `.github` a link to an outside folder; no `/models` is written.
- `test_init_refuses_models_as_a_junction_to_an_empty_outside_folder`: Windows only, made with `mklink /J`.

The first six are marked `skipif(sys.platform == "win32", reason="a symlink test: not on Windows, proven in CI")`, the last `skipif(sys.platform != "win32", reason="a junction test: Windows only")`. pytest's `-rs` lines carry the reason and the file and line, not the test's name (`SKIPPED [1] tests/drifter/test_cli.py:LINE: REASON`), so the checks below match on the reason, and Done 9's `--collect-only` names the tests. They never count all `SKIPPED` lines or expect a fixed skip total: `tests/common/test_seam.py:72` and `tests/connector/test_golden.py:27` may skip too.

- Files: `Source/drifter/cli.py`, `tests/drifter/test_cli.py`, `pyproject.toml`
- Check: `P tests/drifter/test_cli.py` on Windows → a last line with `passed` and no `failed`, and `P tests/drifter/test_cli.py | grep -c "a symlink test: not on Windows"` → `6`
- Trailer: `Step: 1/4`

### Step 2/4: Say it in the spec and the models

Spec (R2): one sentence after OWN-5's paragraph in `docs/base/specifications.md` (`:250-259`): "drifter init and drifter update write nothing through a link: when models, one of its four files or, for init, .github, docs or one of the three CODEOWNERS paths is a symbolic link or a Windows junction, they print that path to stderr, write nothing and exit 1." Models (R6): every line of `behavior.md`, `data-flow.md` and `models-folder.md` listed under Relies on; each says "a symbolic link or a Windows junction" in those words. Step 1's new lines in `cli.py` move every later line, so every `cli.py:` line citation in these two models is re-pointed to the line that now holds the code it names: `behavior.md:106`, `:159`, `:160`, `:161` (`:106` and `:159` are already out of date at the base); `data-flow.md:116`, `:117`, `:132`, `:133`.

- Files: `docs/base/specifications.md`, `docs/diagrams/behavior.md`, `docs/diagrams/data-flow.md`, `docs/diagrams/models-folder.md`
- Check: `git grep -l "symbolic link or a Windows junction" -- docs/base/specifications.md docs/diagrams/behavior.md docs/diagrams/data-flow.md docs/diagrams/models-folder.md` → those four paths
- Trailer: `Step: 2/4`

### Step 3/4: Record T20 as mitigated, and the W-row as built

`docs/diagrams/threat-model.md`: T20's STRIDE row (`:250`) says the write outside the checkout is refused since 7.5; its threat row (`:286`) cites the new lines of `_write`, `_own_models` and `_refuse_links`; its countermeasure row (`:335`) gives the status this Epic's open question 1 settles and the seven tests as proof; the threat profile (`:365-367`) moves T20 out of "Not mitigated" (23 to 22) into the row that status names. `docs/diagrams/threat-model-cli.md`: the node "drifter init, drifter update" gains "refuse a link: exit 1, nothing written", in its label, its `accDescr` and its row under "Checked against the models". `docs/state/WORK-ITEMS.md`: the W7-5 row says built on the branch, with the local test counts, awaiting CI. Every other `cli.py:` line citation in `threat-model.md` is re-pointed to the line that now holds the code it names: `:157`, `:158`, `:159`, `:160` (EP3.1 to EP3.4), `:180`, `:181`, `:271`, `:298`, `:299`.

- Files: `docs/diagrams/threat-model.md`, `docs/diagrams/threat-model-cli.md`, `docs/state/WORK-ITEMS.md`
- Check: `P tests/test_threat_model.py tests/docs` → a last line `N passed`, with no `failed`
- Trailer: `Step: 3/4`

### Step 4/4: Prove the symlink tests on macOS, and record the three proofs

Only after the Linux CI run on the Epic branch is green. A scratch branch, `E17-macos-proof`, is made from the Epic branch's head, with one commit that changes only `runs-on: ubuntu-latest` to `runs-on: macos-latest` in `.github/workflows/ci.yml` (`:17`). The human is asked before it is pushed. Its CI run is read: the run id, the macOS image version from the "Set up job" lines of the log, the `-rs` lines for `tests/drifter/test_cli.py`, and the last pytest line with its pass count. A test outside `tests/drifter/test_cli.py` that fails on macOS, or an install step that fails there, is named in the report and the work stops; it is not E17's to fix. Then the scratch branch is deleted, local and remote, and never merged; the Epic branch never carries the `macos-latest` line (Done 13 checks `ci.yml` is untouched). The W7-5 row records the three proofs side by side: the Linux CI run on the Epic branch (the symlink tests), the macOS run (the symlink tests, with the image version), and the local Windows run (the junction test).

- Files: `docs/state/WORK-ITEMS.md` (on the Epic branch); `.github/workflows/ci.yml` only on the scratch branch, which is deleted
- Check: `git grep -n "W7-5" -- docs/state/WORK-ITEMS.md` → the row names the macOS run id and image version, the Linux run id and the Windows junction run; and `git branch -a --list "*E17-macos-proof*"` → prints nothing
- Trailer: `Step: 4/4`

## Done criteria

Each line is a command and the output that means done. The auditor re-runs every line at HEAD. `6d7e7d9` is this Epic's base. `P` is as under Steps. The auditor runs on Windows: there the six symlink tests are skipped, and their proof is the Linux CI run of line 8 and the macOS run of line 17.

Baseline, the same for every Epic:

1. CI green: `gh run list --commit $(git rev-parse HEAD) --limit 1 --json conclusion --jq ".[0].conclusion"` → `success`
2. Spec lines updated: `git diff --stat 6d7e7d9...HEAD -- docs/base/specifications.md` → one line naming the file, and a summary line
3. No open row for this Epic: `git grep -n "E17" -- docs/decisions/OPEN-DECISIONS.md` → prints nothing
4. The human accepts. The one line that is the human's word and not a command: it comes after lines 1 to 3 and the Epic's own lines pass.

This Epic's own:

5. The whole suite passes, on Windows: `P` → a last line with `passed` and no `failed` or `error`; and `P | grep -c "a symlink test: not on Windows"` → `6` (other tests may skip too: see Step 1)
6. Lint: `ruff check` → `All checks passed!`
7. Imports: `PYTHONPATH=Source lint-imports` → a line `Contracts: 5 kept, 0 broken.`
8. CI ran the symlink tests and skipped only the junction test of the seven: with `L` standing for `gh run view $(gh run list --commit $(git rev-parse HEAD) --limit 1 --json databaseId --jq ".[0].databaseId") --log`, `L | grep -c "symlink test"` → `0`, and `L | grep -c "junction test"` → `1`; line 1 shows the run green, so the six symlink tests passed
9. The seven refusal tests exist, one per case: `P --collect-only tests/drifter/test_cli.py -k "refuses and (link or junction)"` → seven ids: `test_update_refuses_a_model_file_linked_outside_the_checkout` (update, a model file linked to an outside file), `test_init_force_refuses_a_model_file_linked_outside_the_checkout` (`init --force`, the same), `test_init_refuses_models_linked_to_an_empty_outside_folder` (`models` linked to an empty outside folder), `test_init_refuses_a_dangling_link_and_creates_nothing` (a dangling link), `test_init_refuses_a_codeowners_linked_outside_the_checkout` (`.github/CODEOWNERS` linked to an outside file), `test_init_refuses_a_github_folder_linked_outside_the_checkout` (`.github` linked to an outside folder), `test_init_refuses_models_as_a_junction_to_an_empty_outside_folder` (a junction); each asserts exit 1 and that nothing under the checkout or the outside folder changed
10. The junction test passes on Windows: `P tests/drifter/test_cli.py -k junction` → a last line `1 passed`, with no `failed`
11. Without a link, init and update behave as before, and their tests are unchanged: `git diff 6d7e7d9...HEAD -- tests/drifter/test_cli.py | grep -c "^-[^-]"` → `0`, and line 5 passes
12. One check, in one function, called once by each command: `git grep -n "_refuse_links(" -- Source` → three lines in `Source/drifter/cli.py`: the `def`, the call in `_init` and the call in `main`'s `update` branch
13. `drifter check`, the pod contract and CI's workflow are untouched: `git diff --stat 6d7e7d9...HEAD -- Source/drifter/check.py docs/contract .github/workflows/ci.yml` → prints nothing
14. CI lists its skips: `git grep -n "addopts = \"-rs\"" -- pyproject.toml` → one line
15. T20 is no longer "not mitigated": `git grep -n "^| T20 | Medium | mitigate" -- docs/diagrams/threat-model.md` → one line whose status is not `not mitigated`, and `git grep -n "^| Not mitigated | 22 |" -- docs/diagrams/threat-model.md` → one line without `T20`
16. Every `cli.py:` line citation in the models was re-pointed: `git grep -n "cli\.py:[0-9]" -- docs/diagrams | wc -l` → N (18 at the base, more if a step adds one), and `git diff -U0 6d7e7d9...HEAD -- docs/diagrams | grep -c "^+.*cli\.py:[0-9]"` → the same N, so every line that cites `cli.py` by number was written or rewritten by this Epic; the auditor opens each cited line and confirms it holds the code the row names
17. The symlink tests ran on macOS: with `M` standing for `gh run view RUN --log`, RUN being the macOS run id the W7-5 row records, `M | grep "tests/drifter/test_cli.py" | grep -c "a symlink test: not on Windows"` → `0`, and `M | grep "tests/drifter/test_cli.py" | grep -c "a junction test: Windows only"` → `1`. Only the `test_cli.py` lines decide this line: a failure elsewhere in that run is reported, and does not. `git branch -a --list "*E17-macos-proof*"` → prints nothing

## Open questions

1. T20's status once this lands: "fully mitigated" or "partly mitigated"? Recommendation: "fully mitigated, for a link the repository commits", the form T02's row uses (`docs/diagrams/threat-model.md:317`). What stays open is the instant between the check and the write, which only a process already running on the developer's machine can use, with the developer's own rights (TL7); a committed repository cannot. Answer (design reviewer): "fully mitigated, for a link the repository commits". T20 is recorded as the committed-link threat ("a repository commits `models`, one of its files or a CODEOWNERS path as a link", `docs/diagrams/threat-model.md:286`); the race needs a local process with TL7's rights (`threat-model.md:129`), which is not T20; the status column is the status on `main`, while rank and strategy are the human's (`threat-model.md:312`); and T02's row gives the form (`threat-model.md:317`).
2. The human's decision 3 lists the four files of `MODEL_FILES` for update too, so update refuses when `ownership.json` is a link although it never writes that file. Recommendation: keep it, as decided; it costs one path and keeps one list for both commands. Answer (design reviewer): keep it; the human already decided it, as the W7-5 row records ("`models`, its four files and, for init, ...", `docs/state/WORK-ITEMS.md:263`), and the four files are `MODEL_FILES` (`Source/drifter/check.py:30`). Not a new call.

## Review

REVISE · design-reviewer at 57c7c0d · 2026-12-07

- Step 1's check, Done 5 and Done 8 expect the `-rs` lines to name tests, but pytest's `-rs` summary prints `SKIPPED [1] FILE:LINE: REASON`, with no test name. A scratch run under pytest 9.2.0 printed `SKIPPED [1] test_x.py:2: symlinks need Linux`. As written, Done 8's "exactly one `SKIPPED` line, naming `test_init_refuses_models_as_a_junction_to_an_empty_outside_folder`" can never hold. To ratify, give the skips reasons that tell the two kinds apart, for example `reason="a symlink test: Linux only, proven in CI"` and `reason="a junction test: Windows only"`. Then state the expected lines as `SKIPPED [1] tests/drifter/test_cli.py:LINE: REASON`: six symlink-reason lines in Step 1 and Done 5, and in Done 8 one line carrying the junction reason. Alternatively, have Done 9's `--collect-only` ids carry the naming, and make the `-rs` lines count reasons only.
- The header-comment sentence (`Source/drifter/cli.py:1-13`) and the longer `update` branch (`:71-74`) shift every later line of `cli.py`. Several citations that hold today would then be false, and no step updates them: `docs/diagrams/threat-model.md:157-160` (EP3.1 to EP3.4, `cli.py:41`, `:45`, `:54`, `:62`), `:180-181` (`:145-148`, `:83`, `:142`, `:124`), `:271` and `:298` (`:68-79`) and `:299` (`:43`); `docs/diagrams/data-flow.md:116-117` (`cli.py:73`, `:21-32`); `docs/diagrams/behavior.md:106` and `:159` (`:66-76`, already stale). To ratify, add these lines to Step 2 (`behavior.md`, `data-flow.md`) and Step 3 (`threat-model.md`). Also give Done a check that the `cli.py` line citations in `docs/diagrams/` were updated, or state that the citations outside T20's rows are re-pointed in Step 3.
- Holding, checked on disk: `cli.py:113-124`, `:132-135`, `:138-142`, `:94-97`, `:87`, `:116`, `:71-74`; `check.py:30` (`MODEL_FILES`), `:43` (`REGULAR`), `:458-477` (`regenerate_models`); `report.py:60-64`; `pyproject.toml:10` (`>=3.12`) and no `[tool.pytest` section; `ci.yml:55` (plain `pytest`, ubuntu, Python 3.12.16); `behavior.md:106`, `:124`, `:126`, `:160-161`; `data-flow.md:68`, `:76-77`, `:132-133`; `models-folder.md:96-97`; `threat-model.md:250`, `:286`, `:317`, `:335`, `:365-367`; `threat-model-cli.md:18`, `:53`; `specifications.md:250-259`; the INVARIANTS grep matches only INV-2; the pod-contract grep lines; no `test_cli.py` test name contains "link" or "junction"; the only skips are `test_seam.py:72` and `test_golden.py:27`; Done 3 prints nothing today; CLI-1 is open at `OPEN-DECISIONS.md:27`. The filled-copy check prints nothing for both files.
- Both open questions are answered above from the repository, and neither needs a row in `OPEN-DECISIONS.md`. The human's decisions of 2026-12-07 are not filed under `RULED/`. The Epic cites them as given and the W7-5 row restates them (`WORK-ITEMS.md:263`). Filing them is the human's choice; this review does not require it.

RATIFY · design-reviewer at fa44ad0 · 2026-12-07

- The first finding at 57c7c0d is resolved. The skips now carry two reasons, and every check matches on the reason, never on a count of all `SKIPPED` lines (Step 1, Done 5, Done 8), and Done 9's `--collect-only` names the tests. A scratch run under `-rs -q` on Windows printed one `SKIPPED [1] test_x.py:LINE: a symlink test: Linux only, proven in CI` line per skipped test, each at its own line, not folded into one. `--collect-only -k "refuses and (link or junction)"` listed exactly the matching ids. CI has one job with one `pytest` step (`.github/workflows/ci.yml:16`, `:55`), so Done 8's counts of 0 and 1 are not multiplied, and neither existing skip reason (`tests/common/test_seam.py:72`, `tests/connector/test_golden.py:27`) contains "symlink test" or "junction test".
- The second finding is resolved. `git grep -n "cli\.py:[0-9]" -- docs/diagrams` prints 18 lines at HEAD: `behavior.md:106`, `:159-161`, `data-flow.md:116-117`, `:132-133` and `threat-model.md:157-160`, `:180-181`, `:271`, `:286`, `:298-299`. Step 2, Step 3 and T20's row in Step 3 list exactly these 18, and Done 16 checks that each was rewritten. Not blocking: Step 2's note that only `behavior.md:106` and `:159` are out of date at the base undercounts. `behavior.md:160-161` and `data-flow.md:116-117`, `:132-133` are out of date too (`_init` is `cli.py:90-104`, update `:71-74`, `local_sources` `:75`, the imports `:22-34`), but Step 2 re-points them all anyway.
- Holding, checked on disk at fa44ad0: `cli.py:66-83`, `:87`, `:90-104`, `:113-124`, `:132-135`, `:138-142`; `check.py:30`, `:43`, `:458`; `report.py:60-64`; `threat-model.md:129`, `:250`, `:286`, `:312`, `:317`, `:335`, `:365-367`; `threat-model-cli.md:18`, `:53`; `specifications.md:250-259`; `WORK-ITEMS.md:263`; the INVARIANTS grep matches only INV-2 (`INVARIANTS.md:17`); `pyproject.toml` has no `[tool.pytest` section and no `pytest.ini`, `setup.cfg` or `tox.ini` exists; `.importlinter` has 5 contracts (Done 7); no existing `test_cli.py` test name has "link" or "junction" in it (Done 9); Done 3 prints nothing; Done 15's first grep matches only `:335`. The filled-copy check prints nothing for EPIC.md or DESIGN.md. DESIGN.md exists, as it must, because the Epic changes models in `docs/diagrams/`. Nothing contradicts OWN-5, CLI-1, the pod contract or the invariants.
- Not blocking: Done 10's expected "a last line `1 passed`" will read `1 passed, N deselected in Xs` because `-k` deselects the other tests, as the scratch run showed. The auditor should read it as "starting `1 passed`", the form DESIGN.md's checks use.
- Not blocking, for a later Epic: INIT-1 (`RULED/INIT-1-init-writes-the-workflow.md`) has init write the caller workflow once step 4.5 lands. That path is not in `_refuse_links`' list, and adding it belongs to step 4.5, which is out of this Epic's scope.
- Both open questions keep their sourced answers above. None needs a row in `OPEN-DECISIONS.md`.
