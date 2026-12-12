# Open decisions

**Awaiting the human, do not guess these.** Each row is a call only the human can make. An agent that meets one stops and cites the row; it does not pick an option.

An index only: the detail stays in the file each row names. Paths are relative to `docs/`.

- **Row format:** ID · Question · Options + recommendation · Epic · Blocks · Since.
- **Adding a row.** The design reviewer settles what it can first; only what is left gets a row.
- **Ruling on a row.** The human moves it to `decisions/RULED/`. Agents never write there. After that, agents cite the ruling.

## The glob's cost against E19-d

Found by Cross-OS run 48415975605 (macOS, 2026-12-09): `tests/drifter/test_glob_cost.py::test_an_ordinary_check_answers_in_under_a_second` took 1.10 s. Detail: `closed/E19-linear-time-glob/DESIGN.md:59` and `decisions/RULED/E19-d-ordinary-check-under-1s.md`.

| ID | Question | Options + recommendation | Epic | Blocks | Since |
|---|---|---|---|---|---|
| E19-d-note | The 0.19 s that E19's design and ruling E19-d's context give for E19-d's inputs was measured on the E19 prototype. The shipped `Glob.match` took 0.6 to 0.8 s locally (also at E19's merge, `9817386`). In 10 runs per runner, CPU seconds, before (throwaway runs 48418713768 and 48418714114) and after `67f15a9`, which builds masks only for the pattern's own characters (throwaway runs 48429291355 and 48429291558): Linux 0.78 to 0.80, then 0.26 to 0.27; Windows 0.44 to 0.50, then 0.31 to 0.34; macOS 0.91 to 1.27, 6 of 10 over the 1 s bound, then 0.32 to 0.47. **Stated limit:** the E19-d test guards against large slowdowns only. A return to the old matcher, a slowdown of about two times, is not caught on Linux (0.53 to 0.56 s) or Windows (0.66 to 0.69 s), and on macOS only in 4 of 10 runs (0.78 to 1.12 s); a missing literal fast path is caught on all three (killed at the 5 s limit in 10 of 10 runs each). Should the note in `RULED/E19-d` and `DESIGN.md:59` say so? | Leave both as they are and keep this row as the record (recommended, since only the human edits `RULED/`); or the human adds a line to the ruling's Context. The 1 s bound is not in question. | none yet | nothing yet | 2026-12-09 |

## Not yet in a wave

Detail for each: `state/WORK-ITEMS.md`, "Not yet discussed".

| ID | Question | Options + recommendation | Epic | Blocks | Since |
|---|---|---|---|---|---|
| N1 | Do we run the Risk 1 (noise) and Risk 2 (behavioral coverage) experiments, and when? | Run them and report counts, method and limits, or leave the spec's benefits as goals. No recommendation yet. | none yet | N2, the wording in W0-5 | 2026-11-05 |
| N2 | Should Drifter keep generating the behavioral model or check authored states and transitions? | Keep the miner, or check an authored model against mined transitions or test traces. O4 keeps the shared behavioral model and assigns the Python and JavaScript work to Barshan. The zero-state observation predates E32. The E33 source scan found 5 states and 3 transitions across 33 in-scope files under `Source/`. N1's broader experiment is still open. See [language rollout evidence](../reports/phase6/evidence/language-rollout-follow-up.md#behavioral-coverage-on-our-own-code). | none yet | nothing yet | 2026-11-05 |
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
