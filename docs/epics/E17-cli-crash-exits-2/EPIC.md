# E17: A crash in the CLI exits 2, never 1

Status: draft · Owner: Enrique Serrano Cuadrado, with Claude (Opus 5.5)

W-row: W7-8 in `docs/state/WORK-ITEMS.md` · Branch: `E17-cli-crash-exits-2`

## Goal

When this Epic closes, `drifter check`, `drifter init` and `drifter update` never end in a Python traceback and exit 1. Every error that is not a `drift_error` (a git call that fails, such as an unknown commit or a folder that is no checkout; a `RecursionError`; any other exception) prints one line to stderr that names what failed, prints nothing to stdout and exits 2, the no-verdict code, as ruling CLI-1 says. Today `Source/drifter/cli.py:68-79` catches only `DriftError`, so such a crash exits 1, the code for drift, and CI, which reads `drifter check`'s exit code, takes a broken setup for drift; spec §5.2 already gives 2 to "a request that fails" (`docs/base/specifications.md:568`). This carries out Phase 6 build order step 7.8 for the CLI: threat T32 and the CLI's part of T05 (`docs/diagrams/threat-model.md:298`, `:271`, `:320`, `:347`). The developers who run the CLI and the adopters whose CI reads its exit code need it.

Out of scope, each another item's or ruled out by CLI-1: `drifter report`, which already gives no verdict to a missing or empty answer file (`docs/diagrams/behavior.md:118`); the hosted service's 500 on a crash, T05's hosted part, which is step 7.10; `drifter init`'s two refusals, which keep exit 1 (`Source/drifter/cli.py:95-101`); a new `drift_error` code or any JSON for these errors (the contract's four codes, `docs/contract/pod-contract.openapi.yml:373`). The threat model's status rows for T05 and T32 are not edited here: `docs/diagrams/threat-model.md` records the status "on `main` at the modeled commit" (`:361`), `44a6e43` (`:17`), and is Kaan Kanadasi's (`:18`); the W7-8 row records the change for its next update.

## Relies on

Everything this Epic reads or changes, found by looking before the steps are written.

- Models: `docs/diagrams/behavior.md` (changes: the CLI endings table's git row `:104`, the paragraph `:106`, the premise `:159`, the report ending `:118`, and the `cli.py` line citations of `:106`, `:160` and `:161`, which are already stale at the base (`:160` cites `cli.py:85-99` for `:90-101`, `:161` cites `:69-72` for `:71-74`) and which step 1 shifts again); `docs/diagrams/data-flow.md` (changes: only the `cli.py` line citations of the premises `:116` and `:132`, already stale at the base (`:116` cites `cli.py:73` for `:75`; `:132` cites `:85-99` and `:102-124` for `:90-101` and `:113-129`) and shifted by step 1; reads: "CLI: the answer as JSON, exit 0, 1 or 2" `:51` and the premise `:127` stay true); `docs/diagrams/threat-model.md` (reads only: T05 `:271`, T32 `:298`, their status rows `:320` and `:347`, the header `:17-18` and the profile `:361`; unchanged).
- Rulings: CLI-1 (reads: the ruling this Epic carries out); VOL-1 (reads: exit 0 and 1 still come from `within_tolerance`; unchanged); OWN-5 (reads: `init` without a git `user.email` refuses with exit 1; unchanged).
- Invariants: INV-1 (reads: the bytes `drifter check` prints for a verdict do not change); INV-2 and INV-3 (read: untouched; the change adds no import, `subprocess` is already imported at `Source/drifter/cli.py:18`).

## Steps

One commit per step, made after the step's check passes. `P` stands for `python -m pytest -q -p no:cacheprovider`, run in the environment of `CLAUDE.md`'s Commands (the service's install, `requirements-dev.txt` and `pip install -e .`). "Passes" means a last line that starts `N passed` (N at least 1) with no `failed` and no `error` in it. `G` stands for `git grep -n -E "a Python traceback, no JSON|catches only a drift error|failed git call is uncaught|ended in a traceback" -- docs/base docs/diagrams/behavior.md docs/diagrams/data-flow.md Source`; at `1834b6c` it prints `docs/diagrams/behavior.md:104`, `docs/diagrams/behavior.md:118` and `docs/diagrams/behavior.md:159`.

### Step 1/2: Turn every non-drift error in check, init and update into one line and exit 2

`Source/drifter/cli.py`, `main` (`:68-83`): the body that runs `init`, `update` and `check` moves, unchanged, into a new private function `_command(args)`, its `except DriftError` and its final `_print` included; `main` calls it inside a `try` whose `except Exception` prints `drifter: ` and one line from a new helper `_failure(exc)` to stderr and returns 2. So every step of the three commands, the printing of the answer included, is covered. `_print` builds and encodes the whole answer before it writes a byte (`:147`), so a failure there, such as a path that is not UTF-8 reaching the answer as a lone surrogate (`Source/drifter/check.py:636`, `surrogateescape`; `Source/models/common.py:58`, `ensure_ascii=False`), leaves stdout empty. `_failure` returns, for a `subprocess.CalledProcessError`, `git failed: ` and the last non-empty line of the call's stderr, decoded with `errors="replace"` so that the handler itself cannot raise (or `exit status N` when it is empty), and for any other exception its type name, `: ` and its text; whitespace runs, newlines included, collapse to one space, so the message is one line. The line goes to `sys.stderr`, whose error handler is `backslashreplace`, so a surrogate in an exception's text cannot make the print itself fail. `KeyboardInterrupt` and `SystemExit` are not `Exception` and keep their behavior: argparse's usage error still exits 2 by itself. The header comment (`:11-12`) names the new ending.

Tests, written first, in `tests/drifter/test_cli.py`, each failing at `1834b6c`:

- `test_an_unknown_commit_exits_2_with_one_line_and_no_traceback`: a repository from `_repo` and `drifter check nosuchcommit` exit 2, stdout is empty, and stderr is one line that starts `drifter: git failed: ` and holds no `Traceback`.
- `test_a_folder_that_is_no_checkout_exits_2_with_one_line`, for `check`, `init` and `update` with `--repo` set to a plain folder: exit 2, stdout empty, stderr one line starting `drifter: git failed: `, and no `models` folder written.
- `test_a_path_that_is_not_utf8_exits_2_with_one_line`: after `drifter init`, a commit adds a blob at the path `src/bad\377.py` through git's index (`git update-index --add --cacheinfo`), so no file system has to hold the name; `drifter check` exits 2, stdout is empty and stderr is one line starting `drifter: UnicodeEncodeError: `. At `1834b6c` it ends in a traceback from `cli.py:147` and exit 1.
- `test_any_other_error_exits_2_with_one_line_naming_its_type`: with `drifter.cli.answer` patched to raise `RecursionError("maximum recursion depth exceeded")`, the error of T05, `drifter check` exits 2, stdout is empty and stderr is exactly `drifter: RecursionError: maximum recursion depth exceeded` and a newline.

`init`'s refusals are already pinned at exit 1 by `test_init_refuses_existing_models_unless_forced` (`tests/drifter/test_cli.py:876-887`) and `test_init_without_a_git_email_refuses_with_exit_1_and_writes_nothing` (`:987`), which stay unchanged. The comment of `TRACEBACK` in `tests/drifter/test_report.py:161` ("what a check that crashed leaves in the file") becomes untrue and is reworded to a file that is not an answer; the fixture and its test are unchanged.

- Files: `Source/drifter/cli.py`, `tests/drifter/test_cli.py`, `tests/drifter/test_report.py`
- Check: `P tests/drifter/test_cli.py` → passes
- Trailer: `Step: 1/2`

### Step 2/2: Bring the spec, behavior.md and the queue in line

Spec (R2): §5.2's exit-code row for 2 (`docs/base/specifications.md:568`) adds that in `drifter check`, `init` and `update` any other error, a failed git call included, prints one line on stderr and nothing on stdout (CLI-1). `docs/diagrams/behavior.md` (R6): the CLI endings row `:104` becomes "An unexpected error: git fails (an unknown commit, a folder that is no checkout), deep nesting (`RecursionError`, T05) or any other exception | 2 | one line on stderr naming what failed, nothing on stdout (CLI-1)"; the paragraph `:106` adds one sentence, "Any other error in `check`, `init` or `update`, a failed git call included, prints one line on stderr and exits 2 (CLI-1)", with no claim that nothing is written, since `init` writes the models before it reads CODEOWNERS (`cli.py:102`, `:118`) and `update` can fail partway through `_write` (`:140-142`); its citation `cli.py:66-76` points at the new lines; the premise `:159` becomes "The CLI turns every error other than a drift error into one line on stderr and exit 2, a failed git call included; nothing goes to stdout (CLI-1)", citing `drifter/cli.py:main`, `_command`, `_failure` and the four tests of step 1; the report ending `:118` says "as after a check that crashed, which prints no answer (CLI-1)" instead of "as after a check that ended in a traceback"; the citations of `:160` and `:161` point at the right lines. `docs/diagrams/data-flow.md`: the `cli.py` citations of `:116` and `:132` point at the right lines; nothing else in it changes. `docs/state/WORK-ITEMS.md`: the W7-8 row, added with this draft, and its line under Next action say that the two steps are built and that T32 and the CLI's part of T05 are mitigated, for the threat model's next update.

- Files: `docs/base/specifications.md`, `docs/diagrams/behavior.md`, `docs/diagrams/data-flow.md`, `docs/state/WORK-ITEMS.md`
- Check: `G` → prints nothing
- Trailer: `Step: 2/2`

## Done criteria

Each line is a command and the output that means done. The auditor re-runs every line at HEAD. `1834b6c` is this Epic's base.

Baseline, the same for every Epic:

1. CI green: `gh run list --commit $(git rev-parse HEAD) --limit 1 --json conclusion --jq ".[0].conclusion"` → `success`
2. Spec lines updated: `git diff --stat 1834b6c...HEAD -- docs/base/specifications.md` → one line naming the file, and a summary line
3. No open row for this Epic: `git grep -n "E17" -- docs/decisions/OPEN-DECISIONS.md` → prints nothing
4. The human accepts. The one line that is the human's word and not a command: it comes after lines 1 to 3 and the Epic's own lines pass.

This Epic's own:

5. The whole suite passes: `P` → passes
6. Lint: `ruff check` → `All checks passed!`
7. Imports: `PYTHONPATH=Source lint-imports` → a line `Contracts: 5 kept, 0 broken.`
8. The pod contract and its golden files are untouched: `git diff --stat 1834b6c...HEAD -- docs/contract` → prints nothing
9. A crash exits 2 with one line, for git failures, a path that is not UTF-8 and any other error: `P tests/drifter/test_cli.py -k exits_2_with_one_line` → a last line starting `6 passed`, with no `failed`
10. `init`'s refusals keep exit 1: `P tests/drifter/test_cli.py -k "test_init_refuses_existing_models_unless_forced or test_init_without_a_git_email_refuses_with_exit_1_and_writes_nothing"` → a last line starting `2 passed`, with no `failed`
11. CLI-1 is ruled and no row is open: `ls docs/decisions/RULED/ | grep -c "^CLI-1-"` → `1`, and `git grep -n "CLI-1" -- docs/decisions/OPEN-DECISIONS.md` → prints nothing
12. No line of the spec, `behavior.md`, `data-flow.md` or `Source/` still describes a crash's traceback ending (the threat model keeps its modeled commit's wording): `G` → prints nothing
13. The spec and behavior.md name the new ending: `git grep -l "one line on stderr" -- docs/base/specifications.md docs/diagrams/behavior.md` → those two paths, one per line
14. The threat model is left to its owner: `git diff --stat 1834b6c...HEAD -- docs/diagrams/threat-model.md docs/diagrams/threat-model-cli.md docs/diagrams/threat-model-hosted.md` → prints nothing

## Open questions

- Does the catch cover `drifter report`? No: CLI-1 names check, init and update, and its Forecloses rules out changing `drifter report`; `report` already gives no verdict to a missing or empty answer file (`docs/diagrams/behavior.md:118`).
- Should the line keep the traceback for debugging? No: CLI-1 says one line that names what failed; the type name and git's own message are that line.
- Should this Epic update the threat model's status for T05 and T32? No: the file records the status at its modeled commit `44a6e43` (`docs/diagrams/threat-model.md:17`, `:361`) and belongs to Kaan Kanadasi (`:18`); the W7-8 row carries the change for its next update.

## Review

REVISE · design-reviewer at a8debc5 · 2026-12-07

- `check` can still crash with a traceback and exit 1 after Step 1 as written, so the Epic misses its Goal and CLI-1's "any other exception". Step 1 leaves `_print` outside the `try`, and `_print` encodes the answer (`Source/drifter/cli.py:147`, `write_model(body).encode("utf-8")`). A committed path that is not UTF-8 reaches the answer as a lone surrogate (`Source/drifter/check.py:636`, `surrogateescape`; `Source/models/common.py:58`, `ensure_ascii=False`). Reproduced at a8debc5: a repository with a blob committed at `src/bad\377.py` after `drifter init`, then `drifter check`, ended in `UnicodeEncodeError: ... surrogates not allowed` raised from `cli.py:147`, exit 1, with stdout empty. To change: build the answer's bytes inside the `try` and leave only the byte write outside it. Correct DESIGN.md's "only the final `_print` is outside it" to match, and add a step-1 test, named so `-k exits_2_with_one_line` selects it, that a failure while encoding the answer exits 2 with stdout empty. Done 9 then expects `6 passed`. Also state that `_failure` decodes git's stderr bytes with `errors="replace"`, so the handler cannot raise in its turn: an exception raised inside `except Exception` would itself escape with a traceback and exit 1. (CLI-1, Ruling; `Source/drifter/cli.py:80-83`, `:145-148`)
- The Goal's claim that `drifter report` takes a broken setup for drift fails. On a crash `check` prints nothing, so the saved answer is empty, and `report` gives no verdict and exits 2. The Epic's own Out of scope says so. To change: say that CI reading `drifter check`'s exit code takes a crash for drift, and drop `drifter report` from that sentence. (EPIC.md:9; `docs/diagrams/behavior.md:118`; `tests/drifter/test_report.py:196`; spec `docs/base/specifications.md:559-561`)
- `behavior.md:118` becomes untrue after Step 1, and `G` does not catch it: "as after a check that ended in a traceback" names an ending that will no longer happen. To change: Step 2 rewords `:118`, for example to "as after a check that crashed", and `G` adds the phrase `ended in a traceback`. Done 12's label, "No doc or comment still says a crash exits 1", claims more than `G` checks, since `threat-model.md:271` and `:298` still say it by design. Narrow the label to the spec, `behavior.md`, `data-flow.md` and `Source`. Optional: the comment at `tests/drifter/test_report.py:161`, "what a check that crashed leaves in the file: a traceback", goes stale too. (`docs/diagrams/behavior.md:118`; EPIC.md:23, :70; R6)
- Step 2's new `:106` text, "`init` and `update` end the same way on such an error", reads as "write nothing", since `:106` says that for a no-verdict code. That is untrue for a crash after files are written: `_init` writes the models (`cli.py:102`) and only then reads CODEOWNERS as UTF-8 (`cli.py:118`), and `update` can fail partway through `_write` (`cli.py:140-142`). To change: give `:106` the exact words, one line on stderr and exit 2, with no claim that nothing is written. (`docs/diagrams/behavior.md:106`; `Source/drifter/cli.py:98-104`, `:138-142`)
- Minor: Relies on says the code change shifts the citations at `behavior.md:160` and `:161`, but they are already stale at the base. `cli.py:85-99` should be `:90-101`, and `:69-72` should be `:71-74`. `data-flow.md:132` is stale the same way (`cli.py:85-99`, `:102-124`; actual `:90-101`, `:113-129`), yet Relies on marks data-flow.md "unchanged". To change: either fix `data-flow.md:132` in Step 2 and mark data-flow.md "changes", or say both are already stale at the base. (`docs/diagrams/behavior.md:160-161`; `docs/diagrams/data-flow.md:132`)
- Claims that hold: every other `file:line` in EPIC.md and DESIGN.md says what is claimed. The repro premise holds: `check nosuchcommit` printed 24 stderr lines ending `CalledProcessError`, exit 1, and `check`, `init` and `update` with `--repo` on a plain folder all exited 1 with a traceback. `G` at a8debc5 prints exactly `behavior.md:104` and `:159`. No existing test name contains `exits_2_with_one_line` (131 deselected), so the planned 1 + 3 + 1 tests give 5. Done 10 gives `2 passed` and the INV-1 check `1 passed`. `ruff check` prints `All checks passed!`. `lint-imports` prints `Contracts: 5 kept, 0 broken.`. The whole suite gives `644 passed, 1 warning`. Done 3, 8, 11 and 14 already hold. Neither file contains "one line on stderr" today, and Step 2's wording puts it in both, so Done 13 will print the two paths. No test anywhere wraps `cli.main` in `pytest.raises`. The filled-copy check prints nothing for both files.
- Scope against CLI-1 holds apart from the first finding: the commands, the one line on stderr, nothing on stdout, exit 2, `init`'s refusals at exit 1, `report` and the hosted service left alone, and no contract change all match the ruling. Leaving `docs/diagrams/threat-model.md` untouched is consistent with the authority order and R6. The page ranks at level 8 (CLAUDE.md:14; `threat-model.md:5`). It records status "on `main` at the modeled commit" `44a6e43` (`:17`, `:312`, `:361`), and its own update rule covers only new entry points and moved trust boundaries (`:9`). R6's model for this flow is `behavior.md`, which Step 2 updates. The W7-8 row carries the handoff to the owner.
