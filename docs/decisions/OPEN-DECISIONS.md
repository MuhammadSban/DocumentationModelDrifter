# Open decisions

**Awaiting the human, do not guess these.** Each row is a call only the human can make. An agent that meets one stops and cites the row; it does not pick an option.

An index only: the detail stays in the file each row names. Paths are relative to `docs/`.

- **Row format:** ID · Question · Options + recommendation · Epic · Blocks · Since.
- **Adding a row.** The design reviewer settles what it can first; only what is left gets a row.
- **Ruling on a row.** The human moves it to `decisions/RULED/`. Agents never write there. After that, agents cite the ruling.

## Model generation parameters, and verbosity (N7)

Detail for all three: `closed/E02-model-parameters/EPIC.md`, "Open questions", and its `DESIGN.md`.

| ID | Question | Options + recommendation | Epic | Blocks | Since |
|---|---|---|---|---|---|
| E02-a | Is N7 approved, and where does it sit in the queue? It is a direction change: `STRATEGY.md` reserves direction to the team, the Next action is build order step 0.6b, and no build-order step covers this work. | Approve it with a wave and a build-order step; approve it as off-path work beside the release; or decline it and keep the draft as a record.  No recommendation: this is direction. **The human approved it on 2026-11-22, "go ahead and build now": the row stays until the human moves it to `RULED/`, which only they write.** | `closed/E02-model-parameters/EPIC.md` | every step of E02 | 2026-11-22 |
| E02-b | May E02 land before N3, the structural grain, is ruled? The ladder is N3's "finer grain opt-in through `scope.json`" option, built with full detail as the default so that no committed model moves and no `schema_version` is bumped. | Rule N3 first and build E02 from the ruling; or let E02 land as the opt-in and leave N3's question of the default grain open. Recommended: the second, because the default does not change and so nothing N3 decides is foreclosed. **The human approved the recommendation on 2026-11-22.** | `closed/E02-model-parameters/EPIC.md` | E02 steps 2, 3 and 7 | 2026-11-22 |
| E02-c | Must the W0-7 ruling cover `verbosity` before E02 lands? A repository that lowers its level stops seeing drift in everything the level drops, and an author can lower it in the same push as the change it hides. That is gap G4 of W0-7 in a new place, not a new kind of hole. | Close W0-7 first; or land E02 with the hole named in INV-2 and DEFERRED, and have the W0-7 ruling cover `scope.json` and `verbosity` together. Recommended: the second, since W0-7 already owes `scope.json` the same fix. **The human approved the recommendation on 2026-11-22.** | `closed/E02-model-parameters/EPIC.md` | E02 step 7, Done line 11 | 2026-11-22 |

## The threat model

Found while committing the threat model (build order step 7.1). Detail: `diagrams/threat-model.md`, row T04 and its note under "Notes for the fixing steps".

| ID | Question | Options + recommendation | Epic | Blocks | Since |
|---|---|---|---|---|---|
| D7.3 | Which limits bound what a check reads into memory (T04), and which code does a refusal for the total carry? | a: a per-file cap only. b: also a cap on total in-scope bytes, reported as `FILE_TOO_LARGE` with a new message; this needs a wording note in `contract/pod-contract.md` §9, because `contract/pod-contract.openapi.yml` describes the code as "an in-scope file is over 1 MB". c, a new no-verdict code, is out: the human ruled it out on 2026-12-06. The human decides between a and b when step 7.11 is planned, after its measurement. | none yet | build order step 7.11 | 2026-12-06 |

## A linear-time glob matcher (build order step 7.9)

Detail: `epics/E19-linear-time-glob/EPIC.md`, "Open questions", and its `DESIGN.md`.

| ID | Question | Options + recommendation | Epic | Blocks | Since |
|---|---|---|---|---|---|
| E19-a | Does `invariants/INVARIANTS.md` gain the row INV-4, "Outside input never reaches a backtracking regex: every pattern and path a repository supplies is matched by `models.common.glob` without a regex, and every use of `re` under `Source/` is on the reviewed list in `tests/test_regex_list.py`", checked by `tests/drifter/test_glob_cost.py` and `tests/test_regex_list.py`? | **Answered by the human, 2026-12-08: a.** INV-4 is added at DEFERRED, in E19's Step 5. Recommended: a, add the row as worded at DEFERRED, and promote it to ENFORCED-PROVEN once a scratch-branch CI run, pushed on the human's word, shows each test red on a planted violation (group 7's rule for a new CI check). b: add it at ENFORCED-PROVEN only after that CI proof, within this Epic. c: add no row; the two tests stand alone. The wording covers `re` only: `fnmatch`, `pathlib`'s globbing and jsonschema's `pattern` keyword also use regexes, but `Source/` passes them no outside input today (`GitHub_Connector/course.py:134` is `rglob("*.py")`; no schema uses `pattern`). | `epics/E19-linear-time-glob/EPIC.md` | E19's close, through its Done 3: answered, awaits the human filing it under `RULED/` | 2026-12-08 |
| E19-b | The 256-character limit can refuse a file the tool wrote: `propose_ownership` writes `literal(path)` as a pattern (`Source/models/ownership_model.py:115`), so a path whose escaped form is over 256 characters gives an `ownership.json` that `drifter init` writes and the next check refuses as `INVALID_MODELS`. What limit, and what does `propose_ownership` do? | **Answered by the human, 2026-12-08: a, the limit is 4096,** on one condition: the timing test also runs worst cases at the limit, 4096-character patterns with wildcards against 4096-character paths, in its child process, each under 1 s of CPU. A per-cell loop missed it (up to 1224 ms on a prototype), so the human chose the bit-row matcher (2.2 to 3.8 ms), written into E19's `DESIGN.md` as its one design. Recommended: a, raise the limit to 4096, Linux's longest path: the limit is a second guard only, the attack pattern is far shorter than either number, and a real path then fits (only a path dense with `*`, `?` or `\` could still exceed it once escaped). b: keep 256 and have `propose_ownership` leave such a path out, which leaves it open to anyone. c: keep 256 and accept the edge case. | `epics/E19-linear-time-glob/EPIC.md` | E19's close, through its Done 3: answered, awaits the human filing it under `RULED/` | 2026-12-08 |
| E19-c | T31's threat row in `diagrams/threat-model.md` quotes the exact attack pattern and file-name length. Does it keep them, or point to the timing test, so the inputs live in `tests/drifter/test_glob_cost.py` only? | **Answered by the human, 2026-12-08: a.** Recommended: a, E19's Step 5 replaces them with a pointer to `tests/drifter/test_glob_cost.py` and keeps the measured times. b: leave the row as it is. | `epics/E19-linear-time-glob/EPIC.md` | E19's close, through its Done 3: answered, awaits the human filing it under `RULED/` | 2026-12-08 |
| E19-d | What bound shows that an ordinary check is "not noticeably slower" (step 7.9's card)? | **Answered by the human, 2026-12-08: a, with fixed inputs:** the larger scope `default_scope()` returns, with JavaScript (`Source/drifter/check.py:255-261`), plus 200 `literal()` rules against 5,000 generated paths, depths 1 to 8, names up to 40 characters, under 1 s of CPU in the child. To meet it the human approved the literal fast path: a pattern with no wildcard matches by string equality (0.19 s on a prototype, against 18.6 s without). Recommended: a, the default scope's patterns against a few thousand realistic paths answer in under 1 s of CPU time in the child process, an absolute bound that cannot flake on a fast or slow runner the way a ratio can. b: a ratio against the oracle copy of the old regex, for example at most 50 times slower. c: no speed check. | `epics/E19-linear-time-glob/EPIC.md` | E19's close, through its Done 3: answered, awaits the human filing it under `RULED/` | 2026-12-08 |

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
