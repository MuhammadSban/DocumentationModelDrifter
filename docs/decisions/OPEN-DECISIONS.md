# Open decisions

**Awaiting the human, do not guess these.** Each row is a call only the human can make. An agent that meets one stops and cites the row; it does not pick an option.

An index only: the detail stays in the file each row names. Paths are relative to `docs/`.

- **Row format:** ID · Question · Options + recommendation · Epic · Blocks · Since.
- **Adding a row.** The design reviewer settles what it can first; only what is left gets a row.
- **Ruling on a row.** The human moves it to `decisions/RULED/`. Agents never write there. After that, agents cite the ruling.

## The threat model

Found while committing the threat model (build order step 7.1). Detail: `diagrams/threat-model.md`, row T04 and its note under "Notes for the fixing steps".

| ID | Question | Options + recommendation | Epic | Blocks | Since |
|---|---|---|---|---|---|
| D7.3 | Which limits bound what a check reads into memory (T04), and which code does a refusal for the total carry? | a: a per-file cap only. b: also a cap on total in-scope bytes, reported as `FILE_TOO_LARGE` with a new message; this needs a wording note in `contract/pod-contract.md` §9, because `contract/pod-contract.openapi.yml` describes the code as "an in-scope file is over 1 MB". c, a new no-verdict code, is out: the human ruled it out on 2026-12-06. The human decides between a and b when step 7.11 is planned, after its measurement. | none yet | build order step 7.11 | 2026-12-06 |

## The reusable workflow

Found by the design review of Epic E24 (build order step 4.2) at `ed67aad`. Detail: `epics/E24-reusable-workflow/EPIC.md`, Review.

| ID | Question | Options + recommendation | Epic | Blocks | Since |
|---|---|---|---|---|---|
| E24-a | When `drifter.yml` cannot get a base (ACT-2: the `before` commit cannot be fetched, or the push deleted the branch), no check runs and there is no answer. What does the run's artifact hold? The contract's four `drift_error` codes do not fit (`Source/drifter/report.py:33`), `COMMIT_NOT_FOUND` is the hosted 404 code, and CLI-1 forbids a new code. | a: an empty answer file, the same ending as a crash of `drifter check` (CLI-1, `diagrams/behavior.md:126`): the report gives no verdict, exit 2, and an empty artifact is kept; the reason is in the log and the job summary. b: no artifact in this ending; this narrows AC-06 ("each Action run also uploads its answer", `base/specifications.md:426`) for it. c: a file in a new shape holding the reason, which no reader knows. Recommended: a. The human answered a on 2026-12-09; it waits to be filed under `RULED/`. | E24 | E24 steps 1 and 3 | 2026-12-09 |
| E24-b | What base does `drifter.yml` use for a push that creates the default branch itself, as a new repository's first push, where `before` is all zeros and there is no split point? ACT-2 rules only a branch that split from the default branch; OWN-2 says a root commit is judged with its own `ownership.json` and forecloses no verdict for it. Found by the review of `d68c719`. | a: base = head: no commit's ownership is judged on that push, the models are still compared. b: if the head is a root commit, no `--base`, so the CLI judges it with its own `ownership.json` (OWN-2); otherwise the base is the head's root commit, so every pushed commit but the root is judged. c: no verdict, red. Recommended: b. The human answered b on 2026-12-09; it waits to be filed under `RULED/`. | E24 | E24 step 1 | 2026-12-09 |

## The glob's cost against E19-d

Found by Cross-OS run 48415975605 (macOS, 2026-12-09): `tests/drifter/test_glob_cost.py::test_an_ordinary_check_answers_in_under_a_second` took 1.10 s. Detail: `closed/E19-linear-time-glob/DESIGN.md:59` and `decisions/RULED/E19-d-ordinary-check-under-1s.md`.

| ID | Question | Options + recommendation | Epic | Blocks | Since |
|---|---|---|---|---|---|
| E19-d-note | The 0.19 s that E19's design and ruling E19-d's context give for E19-d's inputs was measured on the E19 prototype. The shipped `Glob.match` took 0.6 to 0.8 s locally (also at E19's merge, `9817386`). In 10 runs per runner, CPU seconds, before (throwaway runs 48418713768 and 48418714114) and after `67f15a9`, which builds masks only for the pattern's own characters (throwaway runs 48429291355 and 48429291558): Linux 0.78 to 0.80, then 0.26 to 0.27; Windows 0.44 to 0.50, then 0.31 to 0.34; macOS 0.91 to 1.27, 6 of 10 over the 1 s bound, then 0.32 to 0.47. **Stated limit:** the E19-d test guards against large slowdowns only. A return to the old matcher, a slowdown of about two times, is not caught on Linux (0.53 to 0.56 s) or Windows (0.66 to 0.69 s), and on macOS only in 4 of 10 runs (0.78 to 1.12 s); a missing literal fast path is caught on all three (killed at the 5 s limit in 10 of 10 runs each). Should the note in `RULED/E19-d` and `DESIGN.md:59` say so? | Leave both as they are and keep this row as the record (recommended, since only the human edits `RULED/`); or the human adds a line to the ruling's Context. The 1 s bound is not in question. | none yet | nothing yet | 2026-12-09 |

## The tester at its run limit

Found while fixing the Windows flake of `tests/tester/test_pod_tests.py::test_run_limit_ends_the_test_in_progress_and_skips_the_rest`, 2026-12-09. Detail: `contract/pod-contract.md` §6, "Run limit"; `Source/Tester/pod_tests.py` (`RUN_LIMIT`, `Run.send`, `_code_coverage`) and `Source/Tester/api.py` (`POST /test/run`).

| ID | Question | Options + recommendation | Epic | Blocks | Since |
|---|---|---|---|---|---|
| T6-1 | The tester deviates from contract §6 at its run limit in three ways: it stops at 600 s, not at 570 s; it sends no `GET /test/report` after the limit (none within `LIMIT_ALLOWANCE`, 50 ms, of it), so code coverage reads "unavailable" and the system's session is freed only by its 720 s release; and `POST /test/run` answers 200 with the report, not 500 `{"message": "tester run limit reached", "source": "tester"}`. Which way is it closed? | A: keep the code and record the deviation here (today's state). B: `_code_coverage` reads `GET /test/report` even after the limit, with a short timeout of its own, so coverage is always a number and the session is freed; the run-limit tests then expect the code measure, not `None`. C: implement §6 in full: abort at 570 s, read the report, answer 500 with the stored results, an Epic. Recommended: A for now, then B or C as its own change; the contract is not edited. **Answered by the human 2026-12-10: C, as a small change, not an Epic.** Built on branch `tester-run-limit-570`: `RUN_LIMIT` is 570 s, `Run.read_report` reads `GET /test/report` with its own 15 s timeout also after the limit, and `POST /test/run` answers 500 with the contract's body while the report stays readable. Held by `tests/tester/test_pod_tests.py::test_a_run_the_limit_ended_still_reads_the_systems_report_once` and `tests/tester/test_api.py::test_a_run_the_limit_ended_answers_500_and_keeps_its_report`. The row stays until the human files the ruling under `RULED/`. | none (small change) | nothing | 2026-12-09 |

## Not yet in a wave

Detail for each: `state/WORK-ITEMS.md`, "Not yet discussed".

| ID | Question | Options + recommendation | Epic | Blocks | Since |
|---|---|---|---|---|---|
| N1 | Do we run the Risk 1 (noise) and Risk 2 (behavioral coverage) experiments, and when? | Run them and report counts, method and limits, or leave the spec's benefits as goals. No recommendation yet. | none yet | N2, the wording in W0-5 | 2026-11-05 |
| N2 | What happens to the behavioral model, which finds 0 states on this repository and so always passes? | Keep the miner; drop it; or turn it into an authored state model checked against mined transitions or test traces. No recommendation until N1 reports. Ruling O4 (2026-12-06) rules out dropping it: Barshan fixes it for Python and JavaScript; how is still open. | none yet | nothing yet | 2026-11-05 |
| N3 | Which grain does the structural model have? | Module, class or function level; drop `params` and `decorators`; leave out private symbols; finer grain as an opt-in in `scope.json`. No recommendation until the W1-6 tally has data. | none yet | N4 | 2026-11-05 |
| N4 | Do ids stay stable when a file moves? | Keep path-based ids (a move shows as REMOVED plus ADDED), or design move-stable ids. Waits for N3. | none yet | nothing yet | 2026-11-05 |
| N5 | Do we record the generator version beside `schema_version`? | Yes or no. No recommendation yet. | none yet | nothing yet | 2026-11-05 |
| N6 | Do we measure the factory (cost and latency of accepted changes, reverts, post-deploy failures)? | Yes or no, and who keeps the numbers. No recommendation yet. | none yet | nothing yet | 2026-11-05 |

## Open contradictions

Detail for each: `decisions/contract-contradictions.md`, by ticket number.

| ID | Question | Options + recommendation | Epic | Blocks | Since |
|---|---|---|---|---|---|
| Ticket 3 | Does Team 16's tester accept the extra keys `drift` and `drift_error`? | Ask Team 16 which schema their tester validates against; if v1.1, they switch to ours. | none yet | nothing yet | 2026-10-31 |
| Ticket 4 | Will Team 16 fix their OpenAPI wording for `unmapped`? | Ask Team 16 to match their SPEC §6.1. | none yet | nothing yet | 2026-10-31 |
| Ticket 5 | Our `issues` is always `[]`, so our answers differ from Team 16's goldens. Is that acceptable to a grader? | 1: implement the v1.1 prose detector. 2: keep deviation 1 and add the grader line to contract §8. Recommended: 2 (W0-3, skipped for now). | none yet | W0-3 | 2026-10-31 |
| Ticket 11 | Should a test send `c5-docs-only`? | Ask Team 16 whether their tester sends it; if yes, add T-34. | none yet | nothing yet | 2026-10-31 |
