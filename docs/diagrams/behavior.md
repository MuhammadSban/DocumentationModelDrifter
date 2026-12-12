# Behavior: a repository under the tool, and one analyze run

Question: what can happen to a request, and what does the user see?

Two levels in one diagram. The outer states are the lifecycle of a repository: the tool proposes the models once, a person reviews and commits them as the baseline, and every push is then checked against them. The inner states are one check as the hosted service runs it, one `POST /system/analyze` request, in the order the code reaches them.

A run has three kinds of ending. With a **verdict** the answer is 200 and says aligned or drift. With **no verdict** the answer is still 200, with `drift` null and a `drift_error` that says why; it is never read as aligned. With an **HTTP error** the answer is 400, 404 or 500 and carries only a code and a message. Every 200 is saved as a run file and can be read again; an HTTP error saves nothing. Only drift needs a person. The spec (§3.2) calls the last two kinds together "Failed".

```mermaid
stateDiagram-v2
    accTitle: Lifecycle of a repository, and the states of one analyze run
    accDescr: A repository starts with no models. drifter init proposes them, a person reviews and commits them as the baseline, and each push starts a check. One check, as POST /system/analyze runs it, validates the request, waits for one of two slots and then for the repository's lock, refreshes its kept clone or clones it when the cache has none, resolves the commits, detects the changed files, checks drift and saves the result. The 80 s deadline starts when the request arrives, so the wait for a slot counts against it. Validation can end in 400. The wait for a slot ends in 500 if the deadline passes first. Cloning and resolving can end in 404. Any step after the slot can end in 500, and so can saving. A saved result is answered with 200 and is aligned, drifted or without a verdict. An aligned check, a check with no verdict and an HTTP error all leave the baseline as it was. A drifted check waits for a person, who pushes a code fix or accepts the drift with drifter update.

    state "No models" as NoModels
    state "Aligned, 200, saved" as Aligned
    state "Drifted, 200, saved" as Drifted
    state "No verdict, 200, saved" as NoVerdict
    state "HTTP error, nothing saved" as HttpError

    [*] --> NoModels
    NoModels --> Proposed: drifter init writes the 4 files
    Proposed --> Baselined: a person reviews, corrects, commits /models
    Baselined --> Run: push, POST /system/analyze

    state "One POST /system/analyze run" as Run {
        state "Validating the request" as Validating
        state "Waiting for a slot, 2 at once, within the deadline" as Waiting
        state "Waiting for the repository's lock, one run per repository, within the deadline" as Locking
        state "Refreshing the kept clone, or cloning when there is none" as Cloning
        state "Resolving head and base" as Resolving
        state "Detecting changes" as Detecting
        state "Checking drift" as Drift
        state "Saving the run file" as Saving
        state "200, the saved bytes" as Ok
        state "400 INVALID_REQUEST" as E400
        state "404 REPOSITORY_NOT_FOUND or COMMIT_NOT_FOUND" as E404
        state "500 ANALYSIS_FAILED or STORAGE_FAILED" as E500

        [*] --> Validating
        Validating --> E400: malformed body, repository or SHA
        Validating --> Waiting: well formed
        Waiting --> Locking: a slot is free, and the run keeps it
        Locking --> Cloning: the lock is free
        Cloning --> E404: the clone fails
        Cloning --> Resolving
        Resolving --> E404: a commit is unknown or ambiguous
        Resolving --> Detecting
        Detecting --> Drift: over 2000 changed files sets status ERROR, the run goes on
        Drift --> Saving: an answer, or a drift_error
        Saving --> Ok
        Saving --> E500: the deadline has passed, or the file cannot be written
        Waiting --> E500: the deadline passes before a slot is free
        Locking --> E500: the deadline passes before the lock is free
        Cloning --> E500: deadline or git failure
        Resolving --> E500: deadline or git failure
        Detecting --> E500: deadline or git failure
        Drift --> E500: deadline (at a git call, a file parsed or a generator call), git failure, failed download or a missing schema
        Ok --> [*]
        E400 --> [*]
        E404 --> [*]
        E500 --> [*]
    }

    Run --> Aligned: drift.aligned is true
    Run --> Drifted: drift.aligned is false
    Run --> NoVerdict: drift is null, drift_error says why
    Run --> HttpError: 400, 404 or 500

    Aligned --> Baselined: nothing to do
    NoVerdict --> Baselined: baseline kept, fix /models or the file named
    HttpError --> Baselined: baseline kept, fix the request or retry
    Drifted --> Run: a person pushes a code fix, or accepts the drift with drifter update and pushes /models
```

## Every ending

What one `POST /system/analyze` can answer. "Saved" means a run file exists and `GET /system/analysis/{analysis_id}` serves the same bytes again.

| Ending | HTTP | What tells it apart | When | Saved |
|---|---|---|---|---|
| Aligned | 200 | `drift.aligned` is `true`; `drift_error` is null; the three lists are empty, at every volatility level (VOL-1) | the regenerated models match the committed ones and no commit breaks an ownership rule | yes |
| Drift | 200 | `drift.aligned` is `false`; `structural`, `behavioral` and `ownership` list each difference | a model differs from the code in any element, whatever `scope.json`'s volatility (it decides only the CLI's `within_tolerance`), or a commit breaks an ownership rule, or someone who may not make it changes the rules in `ownership.json` (not an owner of the changed rule, nor a rules admin) | yes |
| No verdict | 200 | `drift` is null; `drift_error.code` is `MODELS_NOT_FOUND`, `INVALID_MODELS`, `FILE_TOO_LARGE` or `PARSE_FAILED`, with a message that names the file | a file in `/models` is missing or invalid, a pattern in scope.json or ownership.json over 4096 characters included; the ownership.json or scope.json at the base is invalid, or the structural.json at the base when the push lowers the level, and the message also names the base commit (OWN-1, E21-b), so the push that repairs it ends here once; a file the push newly excludes is still in scope at the base, so it must parse too; an in-scope file is over 1 MB, not UTF-8 or does not parse | yes |
| Over the change limit | 200 | `status` is `ERROR`; `error.code` is `CHANGE_LIMIT_EXCEEDED`; `changes`, `skipped` and `unmapped` are empty | more than 2000 files changed between base and head. It is not a fourth verdict: `drift` or `drift_error` is filled as in one of the three rows above | yes |
| Bad request | 400 | `code` is `INVALID_REQUEST` | the body is not a JSON object, a field is missing or has the wrong type, the repository is not two names joined by a slash, or a SHA is not 7 to 40 hex digits | no |
| Not found | 404 | `code` is `REPOSITORY_NOT_FOUND` | the clone or the refresh exits with an error, whatever the cause: no such repository, a repository that is not public, or a network failure. A cached repository never clones, so for it this 404 comes from the refresh. The message always says the repository was not found or is not public. A clone or a refresh cut off by a time limit is a 500 instead | no |
| Not found | 404 | `code` is `COMMIT_NOT_FOUND` | the head or the base is not a commit of the repository, or a short SHA is ambiguous or on no branch or tag | no |
| Failed | 500 | `code` is `ANALYSIS_FAILED` | the 80 s deadline passes while the run waits for a slot or for the repository's lock; a git call starts after the deadline or is cut off by it; the deadline has passed before a file is parsed, before a generator is called or just before the run is saved; one git call takes over 60 s; a batched download does not bring every file; a model schema is missing from the installed package; any other unexpected failure | no |
| Failed | 500 | `code` is `STORAGE_FAILED` | the run file cannot be written | no |

In every 200, `status` is `SUCCESS` unless the change limit is exceeded, and `issues` is `[]`. An HTTP error's body is only `code` and `message`.

Four limits shape a run. At most 2 runs are past the slot at once; a third waits for one, but only within its own deadline. Only one run at a time holds a given repository's kept clone, because a run writes blobs into it while it reads; a second run of the same repository waits for that lock within the same deadline, and a wait that reaches it ends in 500 `ANALYSIS_FAILED` as the slot wait does. The 80 s deadline starts when the request arrives, so the wait for a slot counts against it, and a wait that reaches it ends in 500 `ANALYSIS_FAILED`. After the wait the deadline is checked each time git is called, before each in-scope file is parsed, before each generator call and, in `/system/analyze`, once more just before the run is saved, so a run past its deadline answers 500 `ANALYSIS_FAILED`, saves nothing and frees its slot, and never saves a late 200. One parse or one generator call that has started is not cut off: Python cannot stop a running thread, so a run can overrun its deadline by that one call, plus work between the last check and the end, such as comparing the models and judging ownership; in `/system/analyze` the check before the save turns that overrun into a 500. The page that `/models/view` renders is drawn after it gives up its slot. The CLI has no deadline, so none of these checks stops it. One in-scope file may be at most 1 MB. `/system/generate` and the console's `/models/view` wait for the same 2 slots under the same deadline, and `GET /system/health` runs apart from them, so it answers while runs wait.

Reading a run again: `GET /system/analysis/{analysis_id}` answers 200 with the saved bytes, or 404 `ANALYSIS_NOT_FOUND` for an id that is unknown or malformed.

## The same check from the CLI

`drifter check` runs the same check on a local checkout (`data-flow.md`). It prints JSON and saves nothing.

| Ending | Exit code | Printed |
|---|---|---|
| Aligned | 0 | the four fields and `within_tolerance`, both `aligned` and `within_tolerance` `true` |
| Within tolerance | 0 | the four fields and `within_tolerance`: `aligned` `false`, `within_tolerance` `true`; no model carries more differences than `scope.json`'s volatility tolerates, and no violation |
| Drift | 1 | the four fields and `within_tolerance`, both `false` |
| No verdict | 2 | `drift` null and the `drift_error` |
| An unexpected error: git fails (an unknown commit, a folder that is no checkout), deep nesting (`RecursionError`, T05) or any other exception | 2 | one line on stderr naming what failed, nothing on stdout (CLI-1) |

The CLI has no slot, no deadline, no change limit and no HTTP errors. `drifter init` and `drifter update` end in one of these ways (`Source/drifter/cli.py:73-81`, `:84-104`, `:125-141`); `drifter check` ends the same way on an error other than a drift error (CLI-1):

| Ending of `drifter init` or `drifter update` | Exit code | Written |
|---|---|---|
| Written | 0 | init: the four files and the `/models/` CODEOWNERS line; update: structural and behavioral, and `scope.json` with `--verbosity` |
| Refused: a path it would write is a symbolic link or a Windows junction, dangling or not: `models`, one of its four files or, for init, `.github`, `docs` or a CODEOWNERS path (T20). Checked first, also with `--force` | 1 | nothing; the path on stderr |
| Refused by init: a model file exists and `--force` is absent, or no git `user.email` is set | 1 | nothing |
| No verdict | 2 | nothing; the `drift_error` printed |
| Any other error, a failed git call included | 2 | nothing; one line on stderr naming it, nothing on stdout (CLI-1) |

`drifter report ANSWER` reads a file holding the JSON that `drifter check` printed and runs no check of its own. It writes GitHub annotations to stdout, as workflow commands at file level, and a job summary: appended to the file `GITHUB_STEP_SUMMARY` names, or printed to stdout after the annotations where that variable is unset. Its exit code is the answer's own. Red or green comes from `within_tolerance`, never from empty lists, and an answer whose `aligned` does not equal "nothing listed", or that is within tolerance beside a violation, is no verdict. Every string from the answer is escaped, for workflow commands and for the summary's markdown, and the output is capped: 10 annotations per level (9 and a line that counts the rest), 200 rows per table, 512 KiB for the summary.

| Ending of `drifter report` | Exit code | Annotations | Summary heading |
|---|---|---|---|
| Aligned, nothing listed | 0 | none | ✅ Aligned |
| Within tolerance: `aligned` false, `within_tolerance` true, differences listed | 0 | one `::notice` with no file, giving their count | ✅ Within tolerance |
| Drift, no violation | 1 | each difference at `::error` | ❌ Drift |
| Drift, a violation listed | 1 | each violation at `::error`; each difference at `::warning`, "may be within scope.json's volatility": the violation makes the answer's one `within_tolerance` value false, so the reporter cannot tell whether the differences alone are tolerated | ❌ Drift |
| Drift, with `--advisory` | 0 | as the two rows above, with `::warning` in place of `::error` | ⚠️ Drift (advisory: not blocking) |
| No verdict: the file holds `drift` null and a `drift_error` | 2, also with `--advisory` | one `::error` with the code and the message | ⛔ No verdict |
| No verdict: the file is missing, empty or not an answer, as after a check that crashed, which prints no answer (CLI-1) | 2, also with `--advisory` | one `::error` | ⛔ No verdict |

A violation's annotation sits on its path, an ADDED or MODIFIED difference's on its file; a REMOVED difference has no file, since the answer cannot say the file still exists. The summary opens with the heading and a count line built before anything is cut, lists up to three tables (ownership violations, structural differences, behavioral differences) and ends with the drifter version. The exact strings are in `docs/closed/E13-reporter/DESIGN.md`, section 3.

In the GitHub Action, `.github/workflows/drifter.yml`, `drifter report`'s exit code is the job's result: 0 is green, anything else red. The workflow's `advisory` input, true by default (ACT-3), passes `--advisory`, so drift is a warning on a green job, while no verdict stays red either way. The base step, `python -m drifter.action`, picks the base and the head; when there is none (a base GitHub cannot serve, a deleted branch, an unknown event or a lone `ref` or `base` input) it writes an empty answer file, so the report gives no verdict (ACT-2). Whatever `drifter check` exits, the report reads what it wrote. Every ending once drifter is installed keeps the answer file as an artifact, the report's red included; an install failure, a checkout failure or the timeout keeps none, and the job is red.

## The lifecycle's own transitions

- **No models to Proposed.** `drifter init` writes the four files, with the admin rule first in `ownership.json` naming its runner the first rules admin, and the `/models/` line in CODEOWNERS. If one of them exists, or no git `user.email` is set, it writes nothing and exits 1, unless `--force` (which does not lift the email refusal). Before either, a path it would write that is a symbolic link or a Windows junction makes it write nothing and exit 1, also with `--force` (T20).
- **Proposed to Baselined.** A person reviews the draft, corrects `ownership.json`, and commits `/models` with the CODEOWNERS line init wrote. These are the only writes into the repository, and a person makes them.
- **Drifted and back.** A person either fixes the code, or accepts the drift: `drifter update` rewrites `structural.json` and `behavioral.json`, and the person commits them; if `models` or one of its four files is a symbolic link or a Windows junction, it writes nothing and exits 1 (T20). An ownership violation is not accepted with `update`: the commit stays in base..head until the base moves past it. Nor is it cleared by editing `ownership.json` in the same push: each commit is judged against the ownership.json at the base, before the push, so a new rule takes effect from the next push. A change to the rules themselves is judged by the rules judge: a person who may not make it (not an owner of the changed rule at the base, nor a rules admin) is a violation in that push.

## Premises, verified

Every state, status code and limit above, checked against the code on 2026-11-21 at `21e7921`, and re-cited on 2026-11-22 after E05 moved the slot and the deadline. Re-cited again on 2026-11-22 at `0829935`, after PR #54 to #64 moved `api.py`, `check.py` and `cli.py`; rows that cite only other files are as E05 left them, since those files have not changed. The `cli.py` line numbers were re-cited on 2026-12-06, after Epic E13 added the `report` subcommand, and on 2026-12-07, after Epic E18 added the link check and Epic E17 (CLI-1) moved update into `_command`. The `analysis.py` line numbers were re-cited on 2026-12-08, after Epic E23 put the deadline in `slot_until` and before the save. Paths are under `Source/`.

| Premise | Source | Holds? |
|---|---|---|
| Every error code has one HTTP status: 400 for `INVALID_REQUEST`, 404 for the three not-found codes, 500 for `ANALYSIS_FAILED` and `STORAGE_FAILED`. | `GitHub_Connector/api.py:33-40`, `:71-74` | yes |
| A body FastAPI rejects is answered 400 `INVALID_REQUEST`, never 422. | `GitHub_Connector/api.py:85-103` | yes |
| The repository and each SHA are checked by pattern before any git call: 7 to 40 hex digits for a SHA. | `GitHub_Connector/analysis.py:34-48`, `:96` | yes |
| At most 2 runs hold a slot; the others wait for one only until their own deadline, and a wait that reaches it is 500 `ANALYSIS_FAILED`. `/system/generate` and `/models/view` wait for the same slots the same way. | `GitHub_Connector/analysis.py:51-62`, `:70-90`, `:97`, `:162`; `GitHub_Connector/api.py:192`; `GitHub_Connector/settings.py:43` | yes |
| The deadline is 80 s and runs from arrival, the moment the route's function starts, so the wait for a slot counts against it. | `GitHub_Connector/analysis.py:65-67`, `:95`, `:160`; `GitHub_Connector/settings.py:40` | yes |
| `GET /system/health` runs on the event loop, not in the thread pool where waiting checks sit, so it answers while they wait. | `GitHub_Connector/api.py:145-155` | yes |
| The deadline is checked when a git call starts and caps that call; one git call is capped at 60 s. Both end in 500 `ANALYSIS_FAILED`. | `GitHub_Connector/fetch.py:171-182`, `:196-201`; `GitHub_Connector/settings.py:39` | yes |
| Besides the wait for a slot and each git call, the deadline is checked, while a run holds its slot, before each in-scope file is parsed, before each generator call and, in `/system/analyze`, just before the save; a passed deadline is 500 `ANALYSIS_FAILED` with nothing saved. The CLI sets no deadline, so these checks do nothing there. One parse or generator call that has started runs to its end (Epic E23, a stated limit). | `GitHub_Connector/analysis.py:74`, `:80-89`, `:149`; `drifter/check.py:63-80`, `:228`, `:487`; `tests/connector/test_deadline.py` | yes |
| A clone **or a refresh** that exits non-zero is 404 `REPOSITORY_NOT_FOUND`, whatever made it fail; the code does not tell a missing repository from a network failure. A cached repository never clones, so the refresh is what keeps this 404 for it. A clone or a refresh that runs out of time is a 500. | `GitHub_Connector/fetch.py:464-475`, `:399-410`, `:258-262` | yes |
| A head or base that does not resolve to a commit is 404 `COMMIT_NOT_FOUND`, and so is a reference shorter than 40 characters that resolves in the kept clone but that no refreshed reference contains, which a clone made now would not hold either. | `GitHub_Connector/fetch.py:446-451`, `:478-502`, `:426-435` | yes |
| Changes are detected after the commits resolve, before the drift check. | `GitHub_Connector/fetch.py:270-275`; `GitHub_Connector/analysis.py:104-114` | yes |
| Over 2000 changed files sets `status` `ERROR` and `CHANGE_LIMIT_EXCEEDED` and empties the three lists; the result is still built and saved, with the drift answer made before the limit is judged. | `GitHub_Connector/analysis.py:114`, `:123-129`, `:131-151`; `docs/contract/mapping-v1.1.yaml:78` | yes |
| `status` is `ERROR` only for the change limit. | `GitHub_Connector/schemas.py:31-34`; `GitHub_Connector/analysis.py:123-127` | yes |
| A drift error is caught and becomes `drift` null with `drift_error`; it leaves `status` alone. | `GitHub_Connector/analysis.py:173-180` | yes |
| The four no-verdict codes and where each is raised: `MODELS_NOT_FOUND`; `INVALID_MODELS`; `FILE_TOO_LARGE`; `PARSE_FAILED`. | `drifter/check.py:read_sources`, `regenerate_models`; `_model`, `_schema_rule`, `_element_rule`, `_scope_rule`, and for the ownership.json and scope.json at the base, and the structural.json at the base for a level drop, `_base_model`; `_read_files`; `_decode`, `_read_files`, `model_differences` and `models/common.py:parse_files` | yes |
| A failed or incomplete download inside the drift check is an `AnalysisError`, which the drift check does not catch: 500, not no verdict. | `GitHub_Connector/fetch.py:93-95`, `:106-107`, `:125-129`; `GitHub_Connector/analysis.py:168` | yes |
| Any other failure, a git call that exits non-zero included, is 500 `ANALYSIS_FAILED`. | `GitHub_Connector/fetch.py:183-184`; `GitHub_Connector/api.py:77-82` | yes |
| `aligned` is true only when all three lists are empty, at every volatility level (VOL-1). `within_tolerance` is true when no model carries more differences than `scope.json`'s volatility tolerates and the ownership list is empty; only the CLI prints it. | `drifter/check.py:answer`, `within_tolerance`; `drifter/cli.py:main` | yes |
| `issues` is always `[]`. | `GitHub_Connector/analysis.py:140` | yes |
| The run file is written once, while the clone stays in the cache; a failed write is 500 `STORAGE_FAILED` and leaves no file. | `GitHub_Connector/analysis.py:150-153`; `GitHub_Connector/runs.py:32-44` | yes |
| Every HTTP error is raised before the save, or by it, so none leaves a run file. | `GitHub_Connector/analysis.py:96`, `:97`, `:103`, `:114`, `:149`, `:151` | yes |
| The 200 body is the saved bytes, and GET serves the file unchanged. | `GitHub_Connector/api.py:106-109`, `:118-126`; `GitHub_Connector/runs.py:17-24` | yes |
| GET answers 404 `ANALYSIS_NOT_FOUND` for an unknown or malformed id. | `GitHub_Connector/api.py:121-125`; `GitHub_Connector/runs.py:14`, `:47-52` | yes |
| An HTTP error's body is `code` and `message`. | `GitHub_Connector/schemas.py:125-128`, `:157-168` | yes |
| The CLI exits 0 within tolerance (aligned included), 1 on drift and 2 with no verdict. | `drifter/cli.py:main` | yes |
| The CLI turns every error other than a drift error into one line on stderr and exit 2, a failed git call included; nothing goes to stdout (CLI-1). | `drifter/cli.py:main`, `_command`, `_failure`; `tests/drifter/test_cli.py`: `test_an_unknown_commit_exits_2_with_one_line_and_no_traceback`, `test_a_folder_that_is_no_checkout_exits_2_with_one_line`, `test_a_path_that_is_not_utf8_exits_2_with_one_line`, `test_a_closed_stdout_exits_2_with_one_line`, `test_a_git_failure_names_git_s_error_line_not_its_hint`, `test_any_other_error_exits_2_with_one_line_naming_its_type` | yes |
| `drifter init` refuses with exit 1, writing nothing, when a path it would write is a symbolic link or a Windows junction; then when a file exists and `--force` is absent, or when no git `user.email` is set. | `drifter/cli.py:125-141`, `:175-182` | yes |
| `drifter update` refuses with exit 1, writing nothing, when `models` or one of its four files is a symbolic link or a Windows junction; otherwise it rewrites structural and behavioral, and writes `scope.json` too only when `--verbosity` gives a new level. | `drifter/cli.py:89-95`; `drifter/check.py:458-477` | yes |
| An ownership violation is judged per commit in base..head, against the ownership.json at the base, so neither regenerating `/models` nor editing `ownership.json` in the same push clears it. | `drifter/check.py:check_ownership`, `answer`, `_base_models`; `GitHub_Connector/fetch.py:Comparison.log` | yes |
| `drifter report` takes its exit code from `within_tolerance`: 0, or on drift 1 and 0 with `--advisory`; no verdict, and a file that is missing, empty or not an answer, exit 2 in both modes (checked on 2026-12-06, Epics E13 and E16). | `drifter/report.py:report`, `_read`, `_is_verdict`, `_no_verdict`, `_verdict`; `tests/drifter/test_report.py`: `test_advisory_exits_0_on_drift_and_2_on_no_verdict`, `test_a_missing_empty_or_broken_answer_file_is_no_verdict` | yes |
| Its annotations: one notice for tolerated differences, differences beside a violation at `::warning`, at most 10 per level; its summary goes to the file `GITHUB_STEP_SUMMARY` names or to stdout, at most 200 rows per table and 512 KiB (checked on 2026-12-06, Epic E13). | `drifter/report.py:_verdict`, `_capped`, `_table`, `ANNOTATIONS`, `ROWS`, `SUMMARY_BYTES`; `tests/drifter/test_report.py`: `test_three_tolerated_differences_give_one_notice_without_a_file_and_exit_0`, `test_differences_beside_a_violation_are_warnings_that_may_be_within_volatility`, `test_over_the_cap_a_level_shows_nine_findings_and_an_and_n_more_line`, `test_one_over_long_row_leaves_the_summary_under_the_byte_cap` | yes |
