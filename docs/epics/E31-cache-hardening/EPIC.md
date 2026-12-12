# E31: Bound the clone cache, and keep exhaustion out of the 404

Status: draft · Owner: Muhammad — built 2026-12-12 and not yet reviewed; it changes two models, so it needs a design review before it is built on further

W-row: W3-9 in `docs/state/WORK-ITEMS.md`, the follow-up half · Branch: `E31-cache-hardening`

## Goal

E30 made the hosted service keep one clone per repository. Four things it left undone make that unsafe to run, and this Epic closes them. When it closes: the whole cache stays under a byte budget, evicting least recently used first and dropping an over-budget repository's own clone so the next check clones it clean; a check refuses to clone below a free-disk floor, and a clone or refresh that runs out of space answers 500 instead of the 404 that would report a healthy public repository as missing; each check writes one line saying whether the cache was hit and how large it is; and a second process that holds a repository's clone is refused loudly rather than writing git into the same folder. The team needs it because E30 removed the clone's deletion, which threat T06 counted as part of its resource-exhaustion mitigation, and nothing replaced it.

## Relies on

- Models: `docs/diagrams/threat-model-hosted.md` changes: its `accDescr`, its `fetch.py` box and its conformance row all described a temporary clone deleted after the request, which E30 made untrue and left behind. `docs/diagrams/threat-model.md` changes: threat T06's mitigation cited the clone's deletion. `docs/diagrams/data-flow.md` and `docs/diagrams/behavior.md` read: E30 brought both in line and this Epic adds no step, ending or limit they describe. Two models change, so a design review is owed.
- Invariants: INV-1 (determinism) reads, and holds: nothing here reads a model, a commit or an answer differently. A pruned cache is a cache miss, and a miss and a hit resolve the same commit, which is E30's argument. INV-3 (module boundaries) reads: no new import crosses a contract of `.importlinter`.
- Other sources: `Source/GitHub_Connector/fetch.py` (the cache, its locks and `_clone`); `docs/epics/E30-clone-cache/EPIC.md`, whose Out of scope named the growth this closes; `docs/contract/spec-v1.1.md:63` and `:64`, the 404s that must stay 404s; `Dockerfile`'s `CMD`, which passes no `--workers`, and `CLAUDE.md`'s Commands, which together are why one process may assume the cache is its own.

## Steps

Built as one commit, after its checks passed. 6 new tests, all in `tests/connector/test_cache.py`, all offline.

### Step 1/1: bound the cache, guard the disk, log the hit, refuse a second process

- Files: `Source/GitHub_Connector/fetch.py`, `tests/connector/test_cache.py`, `docs/diagrams/threat-model.md`, `docs/diagrams/threat-model-hosted.md`, `docs/epics/E30-clone-cache/EPIC.md`
- What: `MAX_CACHE_BYTES` bounds the whole cache and `_prune_to_budget` runs on every check, not only a miss, because a hit leaves another promisor pack and auto-gc is off inside a kept clone. It evicts least recently used first, skipping any folder whose lock is held; the caller's own folder cannot be evicted, so when that is the one over budget its clone is dropped and `_ensure_clone` clones it again. `MIN_FREE_BYTES` refuses a clone when the disk is nearly full, and `_out_of_space` reads a clone's or refresh's stderr, so both answer `ANALYSIS_FAILED` rather than `REPOSITORY_NOT_FOUND`. `_log_cache` writes one `clone-cache hit|miss repo=… bytes=…` line per check to stderr, beside `api.py`'s own check line, so a deploy can be asked whether the cache works. `_one_process_only` takes an `flock` on a lock file beside the folder and refuses with `ANALYSIS_FAILED` when another process holds it; Windows has no `flock` and never hosts the service, so there the in-process lock stands alone.
- Check: `python -m pytest tests/connector/test_cache.py -q` → the summary line starts with `19 passed` and has no `failed`
- Trailer: `Step: 1/1`

## Done criteria

1. CI green on the pushed HEAD, and the pull request merges it; branch protection allows no other route.
2. Spec lines updated: `git diff --stat main...HEAD -- docs/base/specifications.md` → empty. The spec's state sentence already names the clone cache, from E30, and no limit here is one it states.
3. No open row for this Epic: `git grep -n "E31" -- docs/decisions/OPEN-DECISIONS.md` → prints nothing
4. The human accepts.
5. The whole suite passes: `python -m pytest -q` → the summary line starts with `1032 passed` (1026 after E30, plus 6) and has no `failed`
6. The cache's own tests pass: `python -m pytest tests/connector/test_cache.py -q` → the summary line starts with `19 passed` and has no `failed`
7. Exhaustion is never a 404: `python -m pytest tests/connector/test_cache.py -q -k "test_a_disk_too_full_to_clone_is_a_500_not_a_404 or test_a_clone_that_runs_out_of_space_is_a_500_not_a_404"` → the summary line starts with `2 passed` and has no `failed`
8. The budget holds, both ways: `python -m pytest tests/connector/test_cache.py -q -k "test_the_budget_evicts_another_repo_before_it_clones or test_an_over_budget_repo_drops_its_own_clone_and_clones_again"` → the summary line starts with `2 passed` and has no `failed`
9. Lint: `ruff check` → `All checks passed!`
10. Imports still follow the map: `PYTHONPATH=Source lint-imports` → `Contracts: 5 kept, 0 broken.`
11. No threat model still describes a deleted clone: `grep -nE "temporary clone|deleted after the request" docs/diagrams/threat-model.md docs/diagrams/threat-model-hosted.md` → prints only T06's sentence saying the clone is no longer deleted
12. The answer and the core are untouched: `git diff --exit-code main...HEAD -- Source/drifter Source/models Source/GitHub_Connector/schemas.py docs/contract` → prints nothing

## Out of scope

- **A number for the container's disk.** `MAX_CACHE_BYTES` is 2 GiB and `MIN_FREE_BYTES` 256 MiB, both chosen rather than measured: no document in this repository states how much disk a Railway container has. The Railway measurement that W3-9 still owes should settle them.
- **Cache figures in `/system/health`.** The body is the pod contract's, and whether Team 16's tester accepts extra keys is still open (ticket 3), so the cache reports on stderr instead.
- **A cross-process lock on Windows.** `flock` is POSIX. The service runs on Linux; the CLI never uses this code.
- **The lock files themselves.** One small file per repository ever cached accumulates in the cache root. They are bytes, not packs, and a deploy clears them.
- **Observability beyond the log line.** No metric, no alert, no retention of the figures.

## Open questions

- Should `MAX_CACHE_BYTES` and `MIN_FREE_BYTES` be `DRIFTER_*` settings rather than module constants, so a deploy with a smaller disk can lower them without a release? The draft keeps them constants, as E30 kept its cap, and names the Railway measurement as what would settle it.

## Review

Not yet reviewed. A design reviewer that did not draft this writes RATIFY or REVISE here.
