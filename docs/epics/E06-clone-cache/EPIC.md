# E06: The clone cache

Status: draft · Owner: Muhammad

W-row: W3-9 in `docs/state/WORK-ITEMS.md` · Branch: `E06-clone-cache`

## Goal

The hosted service stops re-cloning a repository it has already cloned. When this Epic closes, `GitHub_Connector.fetch` keeps one blobless clone per repository on the container's own disk and reuses it: a request that names a full 40-character SHA the clone already holds reaches the remote not at all, and any other request updates the references with one fetch and then resolves exactly as it does today. Two checks of one repository take that repository's lock in turn, and a wait for it counts against the same 80 s deadline the slot wait already counts against; two checks of different repositories still run at once. The cache keeps at most a fixed number of repositories, least recently used first out, and git's own garbage collection is turned off inside it so nothing prunes objects a request is reading. The answer does not change: no schema, no error code, no contract file, and not one line of the core, the generators or the CLI. The team needs it because every hosted check today pays for a whole clone that the request then deletes, which is where the measured 38 to 41 s of a Django-sized check goes (`docs/base/phase4.md:132`), and a tester run asks about the same fixture repository ten times in a row.

## Relies on

Everything this Epic reads or changes, found by looking before the steps are written.

- Models: `docs/diagrams/data-flow.md` changes: its hosted box says the clone is "deleted after the request" (line 16) and its premise says it is deleted whatever the ending (line 112); its hosted-reader row (line 87) names what sees a change to the reader. `docs/diagrams/behavior.md` changes: the `Cloning` state (line 28) and its `accDescr` (line 12) describe a clone that always happens, the 404 row (line 83) says a clone that exits non-zero is 404 whatever the cause, its premise says the same (line 127), and another says the run file is written "after the clone is gone" (line 138); the wait for the repository's lock is a second way into `E500`. `docs/diagrams/dependency.md` reads: no package, layer or allowed call is added, and `GitHub_Connector` already owns `fetch`. `docs/diagrams/model-seam.md` and `docs/diagrams/models-folder.md` read: no generator, model format or ownership rule is touched. Two models change, so `DESIGN.md` sits beside this file.
- Rulings: none in `docs/decisions/RULED/`, which holds only its README. The five calls this Epic rests on were made by the human on 2026-12-11 and are recorded in the W3-9 row: the lock is in-process, so the design assumes one uvicorn worker and no replicas; the cache lives on the container's disk, not the Railway volume; a branch or tag is always refreshed, with no TTL, because a verdict that depends on when it was asked is not deterministic (REQ-07); a full SHA already cached is answered without touching the remote, even for a repository that has since gone private or been deleted; and the work is one Epic in Wave 3 with a new W-row.
- Invariants: INV-1 (determinism) reads and is argued in `DESIGN.md`: the cache is keyed by content, a full SHA is immutable, and every other reference is refreshed before it resolves, so a hit cannot answer differently from a miss. INV-3 (module boundaries) reads: no new import crosses a contract of `.importlinter`. INV-2 (ownership) is not touched: the ownership check reads the same commits from the same reader.
- Other sources: `Source/GitHub_Connector/fetch.py` (`fetch`, `_clone`, `_resolve`, `_present`, `_rmtree`, `_Git`, `Comparison.read`); `Source/GitHub_Connector/settings.py:26-33`, `:38-43`; `Source/GitHub_Connector/analysis.py:66-82`, `:95`, `:153` (the slot wait this follows, and the two callers); `Source/GitHub_Connector/api.py:33-40`, `:191` (the 500 table, and the third caller); `tests/connector/test_fetch.py` (the local bare-repo fixture every new test reuses, and the three assertions that change); `docs/base/phase4.md:132` (the only measured per-check timings), `:101-106` ("Left out, flagged", which lists "A clone cache per repository"); `docs/state/tracker-gaps.md:16` (row 3, two blob downloads per check, which this Epic does not close).

### Facts this Epic rests on, checked at `0ff024b`

- `fetch()` makes a fresh `tempfile.mkdtemp` per request and deletes it in a `finally`, whatever the ending (`Source/GitHub_Connector/fetch.py:261-277`). Nothing is kept between requests: there is no cache of any kind, and `git grep -n "clone_dir\|CLONE_DIR" -- Source tests` prints only `settings.py:33`, `fetch.py:261` and `tests/connector/test_fetch.py:61`.
- Three routes clone through `fetch`: `analyze` (`analysis.py:95`), `generate` (`analysis.py:153`) and `/models/view` (`api.py:191`). All three already hold one of the 2 slots under a deadline taken at arrival (`analysis.py:66-82`), so the lock this Epic adds is the second place a request can wait, not the first.
- `Comparison.read` fetches blobs into the clone's object store while the context is open (`fetch.py:101-105`), so a kept clone is written to after `fetch()` has yielded. That is why the lock is held for the whole context and not only around the clone.
- `_present` tests for an object with `GIT_NO_LAZY_FETCH` set, so it answers from the local object store without reaching the network (`fetch.py:313-319`). It is what makes a cached full SHA free to recognise.
- Three tests assert today that the clone folder is empty once the request has ended (`tests/connector/test_fetch.py:107`, `:135`, `:149`), and the third says so in its name, `test_a_read_past_the_deadline_fails_and_the_clone_is_deleted` (`:138`). One test globs the pack files as `*/clone/.git/objects/pack/*.promisor` (`:103`), so the `clone/` level of the path must stay.
- The only measured per-check timings in the repository are `docs/base/phase4.md:132`: "fixture 1 to 3 s, pytest 9 to 13 s, Django 38 to 41 s per check", on a home connection with git 2.50. Timings on Railway are unmeasured and item #22 is "not started" (`docs/base/phase4.md:89-90`). This Epic measures locally, against a public GitHub repository, and does not deploy.
- The spec makes no claim about the clone's lifetime: `grep -n -i "deleted\|temporary\|temp folder" docs/base/specifications.md` prints nothing, and `grep -n "REPOSITORY_NOT_FOUND" docs/base/specifications.md` prints only line 485, a list of codes. The claims that change are in `docs/diagrams/`, level 6.
- Baseline on `E06-clone-cache` at `0ff024b`: `python -m pytest --collect-only -q` → `444 tests collected`; `ruff check` → `All checks passed!`; `PYTHONPATH=Source lint-imports` → `Contracts: 5 kept, 0 broken.`; `python -m pytest -q` → `444 passed, 1 warning in 249.79s (0:04:09)`.
- No existing test name matches this Epic's `-k` pattern: `python -m pytest tests --collect-only -q -k "test_a_second_check_ or test_the_cache_ or test_a_cached_ or test_two_checks_of_one_repo_ or test_checks_of_different_repos_ or test_a_commit_pushed_after_ or test_a_repo_that_disappeared_ or test_a_failed_clone_ or test_a_cache_directory_"` → `no tests collected (444 deselected) in 53.52s`. So every count below can only come from the new tests.

## Steps

One commit per step, made after the step's check passes. 11 new tests in all, every one of them in `tests/connector/test_cache.py` and every one offline: each serves its repositories as local bare repositories, the way `tests/connector/test_fetch.py:39-64` already does, so no step's check needs the network.

**Written first** means the test fails at the step's parent commit; **guard** means it passes once written and is there to stop a later step breaking it. A written-first test must fail at the parent, not hang: where the new code would wait for a lock, the test passes a deadline that has already gone by, so the wait ends at once.

Only the timing of steps 1 and 5 uses the network, and neither is a Done line: they are evidence recorded in this file, as E05 recorded its live checks.

### Step 1/6: a timing harness, and the before numbers

- Files: `scripts/time_check.py` (new), `docs/epics/E06-clone-cache/EPIC.md`
- What: a script that times whole checks, so the Epic has a before number and an after number taken the same way. It takes a repository, a commit and a count, runs that many checks through `GitHub_Connector.analysis.analyze` against a temporary runs folder, and prints the wall-clock seconds of each. It writes nothing but run files, needs no Railway, and is committed so the measurement can be repeated. The numbers it prints for a public GitHub repository, before any cache exists, are recorded in the Evidence section of this file.
- Check: `python scripts/time_check.py --repo kaan-kanadasi/doc-tracker-model-fixtures --commit HEAD --runs 3` → three lines, each naming its run number and its seconds, and the Evidence section of this file holds them
- Trailer: `Step: 1/6`

### Step 2/6: one kept clone per repository, under one lock

- Files: `Source/GitHub_Connector/fetch.py`, `Source/GitHub_Connector/settings.py` (its `clone_dir` comment only), `tests/connector/test_cache.py` (new), `tests/connector/test_fetch.py` (three assertions and one test name)
- What: `fetch()` resolves the repository to one directory under the cache root, named by the SHA-256 of the URL `_remote_url` builds, with the clone kept at `clone/` inside it; it holds that repository's `threading.Lock` for the whole context, acquiring it with the remaining deadline and raising the `ANALYSIS_FAILED` that `_deadline_passed()` words when the wait reaches it; it clones only when `clone/.git` is absent, sets `gc.auto 0` and `maintenance.auto false` on a clone it has just made, and no longer deletes anything in its `finally`. The cache root is `clone_dir` when set and a fixed folder in the system temp directory otherwise, so `settings.py`'s comment on that field changes with it. The three assertions in `test_fetch.py` that the folder is empty afterwards become assertions that the clone is still there, and `test_a_read_past_the_deadline_fails_and_the_clone_is_deleted` is renamed `test_a_read_past_the_deadline_fails`; no test is added or removed there. New tests:
  - `test_a_second_check_of_the_same_repo_runs_no_clone`: written first. Two `fetch()` contexts in turn on one repository, with `_Git.run` wrapped to record its arguments; the first records a `clone`, the second records none. At the parent both clone.
  - `test_the_cache_keeps_the_clone_after_the_request`: written first. After one context ends, the cache root holds exactly one directory and it holds `clone/.git`. At the parent the root is empty.
  - `test_a_cached_check_answers_what_a_fresh_one_answers`: guard. `read_sources` on the first context and on the second give equal sources, and both give what `LocalReader` gives for the same commit, as `test_fetch.py:67-76` compares them.
  - `test_two_checks_of_one_repo_do_not_share_the_clone_at_once`: written first. One context is held open while a second `fetch()` on the same repository is called with a deadline already in the past; it raises `AnalysisError(ANALYSIS_FAILED)`. At the parent the second call clones its own folder and succeeds, so the test fails without waiting.
  - `test_checks_of_different_repos_are_not_blocked_by_each_other`: guard. With one repository's context held open, a `fetch()` of a second repository, with a deadline already in the past, still succeeds, because it waits for no lock that is held.
- Check: `python -m pytest tests/connector/test_cache.py tests/connector/test_fetch.py -q` → the summary line starts with `11 passed` and has no `failed` (5 new, 6 kept)
- Trailer: `Step: 2/6`

### Step 3/6: freshness, by the kind of reference

- Files: `Source/GitHub_Connector/fetch.py`, `tests/connector/test_cache.py`
- What: before resolving, `fetch()` decides whether it needs the remote. When every reference the request names is 40 characters long and `_present` finds it in the object store, it refreshes nothing. Otherwise it runs one `git fetch --quiet --filter=blob:none --prune --tags origin`, then fast-forwards the one local branch the clone made from its remote-tracking counterpart, so that a bare branch name resolves to what the remote has now and not to what it had at clone time; a refresh that exits non-zero raises `REPOSITORY_NOT_FOUND`, as a failed clone does. `_resolve` itself is not changed. New tests:
  - `test_a_cached_full_sha_reaches_no_remote`: written first. The repository is cached by a first context; in a second context on the same full SHA, the recorded `_Git.run` arguments hold no `clone` and no `fetch` other than the blob batches a `read()` makes. At the parent the second context clones.
  - `test_a_commit_pushed_after_the_clone_is_found`: guard. The repository is cached, a new commit is pushed to the bare repository, and a context naming the branch resolves to the new head.
  - `test_a_repo_that_disappeared_still_answers_from_the_cache`: written first. The repository is cached by a first context on a full SHA; the bare repository is then deleted; a second context on the same full SHA still yields a comparison whose head is that SHA. At the parent the clone fails and it raises `REPOSITORY_NOT_FOUND`.
- Check: `python -m pytest tests/connector/test_cache.py -q` → the summary line starts with `8 passed` and has no `failed`
- Trailer: `Step: 3/6`

### Step 4/6: a bounded cache that heals itself

- Files: `Source/GitHub_Connector/fetch.py`, `tests/connector/test_cache.py`
- What: a module constant caps the number of cached repositories, so a test can lower it. Before cloning a repository that is not yet cached, `fetch()` deletes the least recently used directories by modification time until there is room, skipping any whose lock it cannot take without waiting, so a directory another request is reading is never removed; the directory it holds the lock for is skipped the same way, so a request cannot evict itself. A cache directory is stamped as used when its context opens. A clone that fails leaves no cache directory behind, and a directory that holds no `clone/.git` is deleted and cloned again. New tests:
  - `test_the_cache_keeps_at_most_the_configured_repos`: written first. With the cap lowered to 1, checks of two repositories in turn leave one directory, the second repository's. At the parent the constant does not exist.
  - `test_a_failed_clone_leaves_no_cache_directory`: guard. A `fetch()` of a repository the remote does not serve raises `REPOSITORY_NOT_FOUND` and the cache root is empty, so the next attempt clones afresh.
  - `test_a_cache_directory_without_a_clone_is_remade`: written first. With the cache directory present but its `clone/` removed, a context clones again and succeeds. At the parent there is no cache directory to find.
- Check: `python -m pytest tests/connector/test_cache.py -q` → the summary line starts with `11 passed` and has no `failed`
- Trailer: `Step: 4/6`

### Step 5/6: the after numbers

- Files: `docs/epics/E06-clone-cache/EPIC.md`
- What: `scripts/time_check.py` is run again, unchanged, with the same repository, commit and count as step 1, and its numbers are recorded in the Evidence section beside the before numbers. The second and third runs are the ones that show the cache; the first still clones. No code changes in this step.
- Check: `python scripts/time_check.py --repo kaan-kanadasi/doc-tracker-model-fixtures --commit HEAD --runs 3` → three lines, and the Evidence section holds them beside the before numbers
- Trailer: `Step: 5/6`

### Step 6/6: the models, the queue and the docs map

- Files: `docs/diagrams/data-flow.md`, `docs/diagrams/behavior.md`, `docs/state/WORK-ITEMS.md`, `docs/base/specifications.md` if a line there goes stale, `docs/README.md` if a line there goes stale
- What:
  - `data-flow.md`: the hosted box (line 16) says one kept clone per repository, reused and not deleted; the premise at line 112 says what is kept and when the remote is reached at all; the hosted-reader row (line 87) keeps naming the three routes that clone through `fetch`.
  - `behavior.md`: the `Cloning` state (line 28) and the `accDescr` (line 12) say a check clones only when the repository is not already cached and that it waits for the repository's lock within the same deadline; a transition from the waiting state to `E500` covers the lock wait; the 404 row (line 83) and its premise (line 127) say a full SHA already cached is answered without reaching the remote, so a repository that has since gone private or been deleted is not a 404; the premise at line 138 no longer says the run file is written after the clone is gone.
  - `WORK-ITEMS.md`: the W3-9 row, added in the drafting commit with the five calls the human made on 2026-12-11 and the work left after the merge, is marked built and waiting for the audit, and the Next action names E06; `docs/base/phase4.md`'s "Left out, flagged" line for a clone cache is no longer true, so that line is corrected and the row says so.
  - Every `file:line` that steps 2 to 4 moved is re-cited in the files above.
  The checker reads the changed paragraphs of both models, not the grep alone.
- Check: `grep -Pzo -e 'deleted\s+after\s+the\s+request|clone\s+is\s+deleted\s+when\s+the\s+request\s+ends|after\s+the\s+clone\s+is\s+gone' docs/diagrams/data-flow.md docs/diagrams/behavior.md; python -m pytest tests/docs -q` → the grep prints nothing, then the summary line has no `failed`. The grep reads each file as one record (`-z`) and `\s+` matches a line break, so a phrase split across two lines is still found. Run on the files as they are today it prints all three old phrases.
- Trailer: `Step: 6/6`

## Done criteria

Each line is a command and the output that means done. The auditor re-runs every line at HEAD.

Baseline, the same for every Epic:

1. CI green: `gh run list --commit $(git rev-parse HEAD) --limit 1 --json conclusion --jq ".[0].conclusion"` → `success`. CI runs on the pushed HEAD of `E06-clone-cache`. The branch is pushed once, after step 6, on the human's word; the pull request comes later.
2. Spec lines updated: `git diff --stat main...HEAD -- docs/base/specifications.md` → every spec line this Epic made wrong is in the diff; empty when the Epic changes no behavior the spec states. The spec makes no claim about the clone's lifetime, so this is expected to be empty.
3. No open row for this Epic: `git grep -n "E06" -- docs/decisions/OPEN-DECISIONS.md` → prints nothing
4. The human accepts. The one line that is the human's word and not a command: it comes after lines 1 to 3 and the Epic's own lines pass.

This Epic's own:

5. The whole suite passes: `python -m pytest -q` → the summary line starts with `455 passed` (444 at `0ff024b`, plus 11) and has no `failed`. It clones fixture repositories from GitHub.
6. The new tests pass: `python -m pytest tests/connector/test_cache.py -q` → the summary line starts with `11 passed` and has no `failed`
7. The reader's own tests still pass, with the clone now kept: `python -m pytest tests/connector/test_fetch.py -q` → the summary line starts with `6 passed` and has no `failed`
8. Lint: `ruff check` → `All checks passed!`
9. Imports still follow the map: `PYTHONPATH=Source lint-imports` → `Contracts: 5 kept, 0 broken.`
10. A second check of one repository runs no clone: `python -m pytest tests/connector/test_cache.py -q -k "test_a_second_check_of_the_same_repo_runs_no_clone or test_a_cached_full_sha_reaches_no_remote"` → the summary line starts with `2 passed` and has no `failed`
11. The answer and the core are untouched: `git diff --exit-code main...HEAD -- Source/drifter Source/models Source/GitHub_Connector/schemas.py docs/contract` → prints nothing
12. The old claims are gone from the two models: `grep -Pzo -e 'deleted\s+after\s+the\s+request|clone\s+is\s+deleted\s+when\s+the\s+request\s+ends|after\s+the\s+clone\s+is\s+gone' docs/diagrams/data-flow.md docs/diagrams/behavior.md` → prints nothing

The Railway timing is not a Done line, because it needs the deploy. It is work after the merge, listed in the W3-9 row: one full check of a Django-sized repository on Railway, cold and then warm, which is also the open half of `docs/base/phase4.md` item #22.

## Evidence

The timings of steps 1 and 5, taken the same way on the same machine. Filled in as those steps run.

| When | Repository | Commit | Run 1 | Run 2 | Run 3 |
|---|---|---|---|---|---|
| Before, step 1 | not yet run | not yet run | not yet run | not yet run | not yet run |
| After, step 5 | not yet run | not yet run | not yet run | not yet run | not yet run |

## Out of scope

Each is a conscious choice, not an oversight.

- **More than one process.** The lock is an in-process `threading.Lock`, so the design holds only while the service runs one uvicorn worker with no replicas, which is what `docs/proposals/docker/docker.md:82` says it deliberately does. A second worker or a second copy would need a file lock instead. The human made this call on 2026-12-11; the W3-9 row records it, and Phase 6's "Several backend copies" row is where it comes back.
- **A finer lock.** Two checks of the same repository serialise for the whole check, not only for the writes, because `read()` writes to the object store while the context is open. Two checks of different repositories are unaffected.
- **The second blob download.** A check still reads `/models` and the in-scope files in two batches (`docs/state/tracker-gaps.md:16`, row 3). The cache makes both cheaper on a hit; it does not merge them.
- **The triple parse.** `ast.parse` still runs three times per in-scope file per check. That is W5-2 and this Epic does not touch the generators.
- **A deadline over the compare phase.** The deadline is still checked only when a git call starts (`docs/diagrams/behavior.md:90`), so the regenerate-and-compare work after the last git call is still uncut. On a cache hit that phase is a larger share of the check than it was, which makes the gap more visible, not worse. It needs its own row.
- **The Railway volume.** The cache is not persisted across deploys, so the first check after every deploy clones. Putting it on the volume would mean sharing space with run files that nothing prunes.
- **A default branch renamed upstream.** The refresh fast-forwards the local branch the clone made from its remote-tracking counterpart; if that branch is renamed upstream, the stale local name survives until the cache directory is evicted. A request naming a full SHA, which is what the contract's testers send, is unaffected.
- **Pinning the dependencies.** `requirements.txt` pins no version, so `tool_version` does not capture what is installed. That weakens INV-1 generally, before and after this Epic, and it is not this Epic's to fix.

## Open questions

Each question the draft could not answer, one per line.

- Does the cap of 10 cached repositories want to be a setting rather than a module constant? The constant is enough for a test to lower it, and no caller needs to change it at runtime, so the draft keeps it a constant.
- Should `/models/view`, which is heavier than a check and clones the same way, keep sharing the repository lock with real checks? The draft says yes, because it reads the same clone and a second writer in one directory is the thing the lock exists to prevent.

## Review

Not yet reviewed. The design reviewer writes RATIFY or REVISE here, as a fresh subagent that did not draft this Epic.
