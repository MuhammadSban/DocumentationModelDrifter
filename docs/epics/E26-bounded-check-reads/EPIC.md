# E26: Bounded reads: sizes before contents

Status: draft · Owner: Kaan

W-row: W7-11 in `docs/state/WORK-ITEMS.md` · Branch: `E26-bounded-check-reads`

**Decided by the human, 2026-12-09:** Phase 6 build order step 7.11 is Epic work, not a small change: it adds a method to the `Reader` interface that both readers serve, and it changes `docs/diagrams/data-flow.md` (:35, :124) and `threat-model.md` (T04). **Ruling D7.3, given by the human in the session on 2026-12-09, option a:** "A check bounds what it reads into memory with the existing per-file cap (MAX_FILE_BYTES, 1 MiB), judged from git's sizes before any content is read. An in-scope file over it gives FILE_TOO_LARGE, as today. No cap on total bytes or file count, so no wording change in contract/pod-contract.md §9. Many files just under the cap stay possible; that is accepted for now." The human has said they will not file it under `RULED/`, so this Epic quotes it here, and the row D7.3 in `docs/decisions/OPEN-DECISIONS.md:17` stays as it is. **Also decided by the human, 2026-12-09:** the `/models` files the check reads stay uncapped (no size check is added for them: today they have none, and a large repository's `structural.json` may lawfully pass 1 MiB); and `LocalReader` may gain a `sizes()` that asks git, with no change to what the CLI answers. Commits stay local until the human says to push.

## Goal

Close path 1 of threat T04 (High): a check reads every in-scope blob into memory before it judges any file's size (`Source/drifter/check.py:480-494`, `_read_files`, which calls `reader.read(paths)` first; on the hosted way `Comparison.read` and `_blobs`, `Source/GitHub_Connector/fetch.py:128-174`, hold every blob in one `bytes` and then copy each out). A 50 MB file of zeros costs little to push and a few of them can get the container killed. When this Epic closes, `_read_files` asks the reader for git's sizes first, finds the first path in sorted order over `MAX_FILE_BYTES`, reads and judges only the paths before it, and raises `FILE_TOO_LARGE` for that path if none of them fails. The reported error is exactly today's: the first bad file in sorted path order, judged by size, then encoding, then syntax, with today's message. No file over the cap is ever given to `git cat-file --batch`. The hosted reader already has `Comparison.sizes` (`fetch.py:89-126`, E25), which this Epic uses unchanged; `drifter.check` reaches it only through the `Reader` Protocol, so it imports nothing from `GitHub_Connector` (R5). Every caller of `_read_files` gets the bound: a check on both ways in (`read_sources`, :425, :428), `init`, `update` and `/system/generate` (`generate_models`, :524; `regenerate_models`, :550). No route, status code, JSON or contract text changes.

## Relies on

Everything this Epic reads or changes, found by looking before the steps are written. Line numbers are at `6f75b51`.

- Models: `docs/diagrams/data-flow.md` changes (:35, the node "Read and parse every in-scope file at most 1 MB" gains "sized by git before it is read"; :122, the premise row "then reads the in-scope files that `scope.json` picks: two reads" becomes two reads with the sizes of the second asked first, re-cited to `read_sources` and `_read_files`; :123, "On the hosted way each read is one batched download", cited to `fetch.py:87-109`, which is now `sizes`, becomes: each read is one batched download, and asking the sizes first runs that download, so the read after it brings nothing again, cited to `fetch.py:89-126` and `:128-150`; :124, the premise row "An in-scope file is judged by size (1 MB), then UTF-8, then syntax" gains "the size from git before the bytes are read" and its citations); `docs/diagrams/behavior.md` reads (:80, the no-verdict row, and :158, where `FILE_TOO_LARGE` is raised, stay true; :85 and :159, a failed batched download is 500, cover `sizes`' own fetch, which fails the same way); `docs/diagrams/dependency.md` reads (:95 lists no `Reader` and no method, and no import is added); `docs/diagrams/model-seam.md` and `models-folder.md` read (untouched); `docs/diagrams/threat-model.md` changes (level 8: T04 at :275, both paths mitigated, and its stale path-1 citation `drifter/check.py:480-494`; T04's response at :324; the threat profile counts at :369-371; the note for 7.11 at :401, which keeps the human's text and gains one sentence; :387, "Open at the tag, at rank High: T04, T07 and T10", drops T04; :434, the row "D7.3, for T04 | the measurement of step 7.11", says D7.3 is decided, option a, by the human on 2026-12-09, quoted in E26). T04's new text says the oversized blob is still fetched into the clone on disk, only not read into memory.
- Rulings: D7.3 option a, quoted above (not filed under `RULED/`, by the human's choice). Read for the error order: phase4.md Q2 (the first bad file is reported), as `_read_files`' comment cites it.
- Invariants: INV-1 reads (determinism: same input, same bytes; the goldens must stay byte-identical); INV-3 reads (imports follow the module map; `lint-imports` stays 5 kept, 0 broken, `.importlinter` unchanged).

## Steps

One commit per step, made after the step's check passes.

### Step 1/3: Judge sizes before reading, tests first

- Files: `tests/drift/test_drift.py` (three new tests, written first; the first and third seen failing against `origin/main`), `tests/connector/test_fetch.py` (one test's count), `Source/drifter/check.py` (`Reader`, `_read_files`, `LocalReader`).
  - `Reader` Protocol gains `sizes(self, paths, commit=None) -> dict[str, int]`: each path's size in bytes at the commit, the head by default, from git, without reading the bytes. `Comparison.sizes` already matches it; `fetch.py` is not edited.
  - `LocalReader.sizes`: lists the tree as `read` does and runs one `git cat-file --batch-check` on the blobs; returns `{path: size}`. Same answers from the CLI; it only stops reading an oversized file into memory.
  - `_read_files(reader, paths)`: `sizes = reader.sizes(paths)`; walk `sorted(paths)`; `over` is the first path with `sizes[path] > MAX_FILE_BYTES` (same edge as today: exactly 1 MiB passes); `reader.read` gets only the paths before `over` (all of them if there is none); each read file is judged as today (deadline, `_decode`, `parse_files`) in sorted order; then, if `over` is set, `stop_at_deadline()` and `DriftError("FILE_TOO_LARGE", f"{over} is {sizes[over]} bytes, over 1 MB")`, today's message. Its comment is fixed: the size is no longer "judged on what arrived".
  - Tests, on the hosted way through `analysis.analyze` against a local bare repository (`_analyze`):
    1. `test_no_blob_over_the_limit_reaches_cat_file_batch`: an in-scope file 1 byte over 1 MiB after a valid one; a spy on `fetch._Git.run` records the input of every `cat-file --batch` call; the oversized blob's SHA (`git hash-object`) is in none of them, and the answer is `FILE_TOO_LARGE` naming it. Red on `origin/main`.
    2. `test_an_earlier_bad_encoding_is_reported_before_a_later_oversized_file`: `src/a.py` not UTF-8, `src/b.py` over the limit → `PARSE_FAILED` naming `src/a.py`, as today. Green on `origin/main` and after (it guards the order).
    3. `test_three_50_mb_files_stay_bounded_in_memory`: three in-scope files of 50 MB each, zeros after a distinct first byte so git stores three blobs, not one; the answer is `FILE_TOO_LARGE` naming the first; `tracemalloc`'s peak during `analyze` is under the peak for the smallest fixture (`CODE` plus its models) plus `2 * MAX_FILE_BYTES`. Both peaks are printed and recorded in W7-11. Red on `origin/main`.
  - The existing edge tests stay green unchanged: `tests/drifter/test_cli.py::test_one_byte_over_1_mb_is_file_too_large`, `::test_exactly_1_mb_passes` (the local reader) and `tests/drift/test_drift.py::test_each_no_verdict_code[FILE_TOO_LARGE]` (the hosted reader). `tests/connector/test_javascript_analysis.py`'s fake `Reader` already has `sizes`.
  - `tests/connector/test_fetch.py::test_an_unchanged_ownership_json_is_not_downloaded_again` counts batch fetches and asserts 2 (`:112`): `/models`, then the in-scope files. With `sizes` the in-scope files take two (`sizes`, then `read` of objects already present), so it asserts 3, and its comment says so. It still proves `ownership.json` is not read again at the base: a base read would be a fourth batch.
- Check: `python -m pytest -q tests/drift/test_drift.py tests/drifter/test_cli.py tests/connector/test_javascript_analysis.py tests/connector/test_fetch.py` → all passed (the CLI-1 Windows test excused as in Done 8)
- Trailer: `Step: 1/3`

### Step 2/3: Make the docs say the size comes first

- Files: `docs/diagrams/data-flow.md` (:35, :122, :123 and :124, as Relies on gives them, re-cited to `_read_files` and `Comparison.sizes`, `LocalReader.sizes`; protected, so through the permission prompt, R4), `docs/diagrams/threat-model.md` (T04 at :275: both paths mitigated, path 1's evidence the step 1 tests and its citation re-cited from `:480-494` to `_read_files`' new lines; :324: mitigated; the profile at :369-371 moves T04 from partly mitigated to mitigated, with both counts; :401 gains one sentence: done by E26 under D7.3 option a, a per-file cap only; :387 drops T04 from the threats open at the tag; :434 says D7.3 is decided, option a, quoted in E26; T04's text says the oversized blob still reaches the clone on disk, only not memory), `docs/state/WORK-ITEMS.md` (the W7-11 row, added by the draft: the tracemalloc numbers from step 1; and the Next action line). `docs/base/specifications.md`: no line becomes untrue (:143 and :569 say a file over 1 MB fails, which still holds); if one is found, it is fixed here (R2).
- Check: `python -m pytest -q tests/test_threat_model.py` → all passed; and `git grep -n "check.py:480-494" -- docs/diagrams/` → prints nothing
- Trailer: `Step: 2/3`

### Step 3/3: Measure the image under a memory limit, before and after

- Files: `docs/state/WORK-ITEMS.md` (the W7-11 row records both runs).
  - In Git Bash, from the worktree. `$S` is a scratch folder outside the repository.
    ```
    S=$(mktemp -d); git worktree add "$S/before" origin/main
    docker build -t drifter:before "$S/before"; docker build -t drifter:after .
    git init -q -b main "$S/work"; cd "$S/work"
    mkdir src; printf 'def charge(amount):\n    return amount\n' > src/app.py
    git add -A; git -c user.email=ana@x.com -c user.name=ana commit -qm code
    drifter init; git add -A; git -c user.email=ana@x.com -c user.name=ana commit -qm models
    for i in 1 2 3; do python -c "import sys; sys.stdout.buffer.write(bytes([$i]) + bytes(50*1024*1024))" > src/big$i.py; done
    git add -A; git -c user.email=ana@x.com -c user.name=ana commit -qm big; HEAD=$(git rev-parse HEAD); cd -
    git clone -q --bare "$S/work" "$S/repos/owner/repo.git"
    git -C "$S/repos/owner/repo.git" config uploadpack.allowFilter true
    git -C "$S/repos/owner/repo.git" config uploadpack.allowAnySHA1InWant true
    for tag in before after; do
      MSYS_NO_PATHCONV=1 docker run -d --name e26-$tag --memory 512m -p 8000:8000 \
        -v "$(cygpath -w "$S/repos"):/repos:ro" -e DRIFTER_REMOTE_BASE_URL=file:///repos/ \
        -e GIT_CONFIG_COUNT=1 -e GIT_CONFIG_KEY_0=safe.directory -e GIT_CONFIG_VALUE_0='*' drifter:$tag
      until curl -sf localhost:8000/system/health >/dev/null; do sleep 1; done
      curl -s -w ' %{http_code}\n' -X POST localhost:8000/system/analyze -H 'Content-Type: application/json' \
        -d "{\"repository\":\"owner/repo\",\"commit_id\":\"$HEAD\"}"
      docker inspect e26-$tag --format '{{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}'
      docker rm -f e26-$tag
    done
    ```
    `safe.directory` is set because the service runs git as the `drifter` user (`Dockerfile:34`) on a mounted folder it does not own, and it passes its environment to git (`fetch.py:199-205`). Expected: before, the request gets no answer and the container is `exited exit=137 oom=true`; after, 200 with `drift_error.code` `FILE_TOO_LARGE` naming `src/big1.py`, the container still running. If before survives at 512m, that is recorded as measured and the run is repeated at `--memory 256m`. A first answer of `ANALYSIS_FAILED` means the fixture is wrong, not the memory, and is fixed before anything is recorded.
- Check: `git grep -n "W7-11" -- docs/state/WORK-ITEMS.md` → the row names both runs' results
- Trailer: `Step: 3/3`

## Done criteria

Each line is a command and the output that means done. Every line runs in Git Bash, from the worktree. The auditor re-runs every line at HEAD, after `git fetch origin`. The lines compare with `origin/main`.

Baseline, the same for every Epic:

1. CI green: `gh run list --commit $(git rev-parse HEAD) --limit 1 --json conclusion --jq ".[0].conclusion"` → `success`
2. Spec lines updated: `git diff --stat origin/main...HEAD -- docs/base/specifications.md` → every spec line this Epic made wrong is in the diff; empty when the Epic changes no behavior
3. No open row for this Epic: `git grep -n "E26" -- docs/decisions/OPEN-DECISIONS.md` → prints nothing
4. The human accepts. The one line that is the human's word and not a command: it comes after lines 1 to 3 and the Epic's own lines pass.

This Epic's own:

5. The new tests pass: `python -m pytest -q tests/drift/test_drift.py -k "cat_file_batch or bad_encoding or 50_mb"` → 3 passed
6. The edges hold: `python -m pytest -q "tests/drifter/test_cli.py::test_one_byte_over_1_mb_is_file_too_large" "tests/drifter/test_cli.py::test_exactly_1_mb_passes" "tests/drift/test_drift.py::test_each_no_verdict_code"` → all passed
7. The hosted reader is untouched: `git diff --stat origin/main...HEAD -- Source/GitHub_Connector/ Source/Frontend/ Source/Tester/` → prints nothing
8. The whole suite: `python -m pytest -q` → 0 failed, except `test_a_closed_stdout_exits_2_with_one_line` (fails on `origin/main` on Windows, CLI-1's known gap); a timing test of `tests/connector/test_deadline.py` or `tests/drifter/test_glob_cost.py` is excused only if it also fails at `origin/main` on the same machine
9. The goldens are byte-identical: `python -m pytest -q -rs tests/connector/test_golden.py tests/connector/test_model_golden.py tests/connector/test_contract_errors.py` → all passed, no `SKIPPED` line; and `git diff --stat origin/main...HEAD -- tests/ | grep -i golden` → prints nothing
10. Lint: `ruff check` → `All checks passed!`
11. Imports: `PYTHONPATH=Source lint-imports` → `Contracts: 5 kept, 0 broken.`; and `git diff --stat origin/main...HEAD -- .importlinter` → prints nothing
12. No contract change: `git diff --stat origin/main...HEAD -- docs/contract/` → prints nothing
13. T04 is mitigated on both paths: `git grep -n "^| T04" -- docs/diagrams/threat-model.md` → the threat row names the step 1 tests as path 1's evidence; the response row says mitigated
14. The data-flow model says when size is judged: `git grep -n "before the bytes are read" -- docs/diagrams/data-flow.md` → the :124 premise row (and :105, already there); `git grep -n "sized by git before it is read" -- docs/diagrams/data-flow.md` → the :35 node; and `git grep -n -e "two reads\." -e "fetch.py:87-109" -- docs/diagrams/data-flow.md` → prints nothing
15. T04 is no longer open at the tag and D7.3 is not pending: `git grep -n -e "Open at the tag, at rank High: T04" -e "the measurement of step 7.11" -- docs/diagrams/threat-model.md` → prints nothing
16. The measurements are recorded: `git grep -n "^| W7-11" -- docs/state/WORK-ITEMS.md` → the row gives both tracemalloc peaks and both Docker runs

## Open questions

- Does `sizes` cost a second network round trip on the hosted way? `Comparison.sizes` runs the batch fetch and `read` then runs another fetch for objects already present. E25's probe (git 2.50, 2026-12-09) found the second fetch sends 0 `want` lines (`docs/closed/E25-models-view-cap/EPIC.md`, step 1), so no blob is downloaded twice; the draft accepts the extra git call. The deadline is checked at each git call as today. **Answer: yes, one more `fetch --stdin` git call per in-scope read, with no blob downloaded twice.** `Comparison.read` always runs its batch fetch when given paths (`Source/GitHub_Connector/fetch.py:137-148`), after `sizes` has run the same fetch (`:103-109`); each call checks the deadline (`fetch.py:213-216`). Measured at 1f512a8 with the proposed `_read_files` patched in: `tests/connector/test_fetch.py::test_an_unchanged_ownership_json_is_not_downloaded_again` counts 3 batch fetches where it asserts 2 (`tests/connector/test_fetch.py:112`), so that test must change (see Review).
- Should the 3 × 50 MB test run in CI on every push? It writes about 150 MB of blobs (zeros compress, so the repository is small) and takes a few seconds; the draft keeps it in the suite with no marker, since the repository has no slow-test marker today (`pyproject.toml:30-31`). **Answer: yes, unmarked.** The suite has no marker mechanism (`pyproject.toml:30-31`, `addopts` only), so there is nothing to opt it out with. Measured at 1f512a8 with the proposed `_read_files` patched in: the small fixture and the 3 × 50 MB fixture together ran in 7.9 s on Windows.

## Review

REVISE · design-reviewer at 1f512a8 · 2026-12-09

Verified and holding: every cited `file:line` in the Goal, Relies on and DESIGN.md premises (`check.py:83-99`, `:425`, `:428`, `:480-494`, `:524`, `:550`; `fetch.py:89-126`, `:128-174`, `:137-138`; `settings.py:24-27`; `test_drift.py:77-86`; `test_javascript_analysis.py:36-37`; `test_fetch.py:115`; `pyproject.toml:30-31`; `data-flow.md:35`, `:124`; `behavior.md:80`, `:85`, `:158`, `:159`; `dependency.md:95`; `threat-model.md:275`, `:324`, `:369-371`, `:401`; `specifications.md:143`, `:569`); the filled-copy check prints nothing for both files. The proposed `_read_files` reports the same error as today in every order case: an earlier encoding or syntax failure before the oversized path, the oversized path first, no oversized path, and empty `paths` (`Comparison.sizes` and `read` both return `{}` without a git call, `fetch.py:99-100`, `:137-138`). The deadline is checked before each judged file and once before `FILE_TOO_LARGE`, as today's loop does. A failed download raises the same message, because `sizes` fetches the same SHAs that today's `read` fetches. Checked by patching the algorithm and a `LocalReader.sizes` into a scratch pytest plugin: the whole suite passes except the test in finding 1 and the excused CLI-1 test. The tracemalloc bound can be met: the small fixture peaked at 211 KB and the 3 × 50 MB one at 84 KB, against a bound of 2.3 MB. On `origin/main` the same fixture peaked at 315 MB, so test 3 is red there as claimed. ruling D7.3 option a, the uncapped `/models` and `LocalReader.sizes` are the human's decisions of 2026-12-09, quoted in the header, and nothing contradicts them.

- Step 1 breaks a test it does not list. With the proposed algorithm, `tests/connector/test_fetch.py::test_an_unchanged_ownership_json_is_not_downloaded_again` fails `assert 3 == 2` (`tests/connector/test_fetch.py:112`): `sizes` and `read` each run one `fetch --stdin`. Done 8 would then fail. For RATIFY: add `tests/connector/test_fetch.py` to step 1's files, say how that guard changes (for example, count 3 fetches, or count only fetches that bring objects) while it still proves `ownership.json` is not read again, and add the file to step 1's check command. (`tests/connector/test_fetch.py:93-112`; `fetch.py:103-109`, `:142-148`)
- Model lines that become untrue are not listed. `docs/diagrams/data-flow.md:122` says `read_sources` makes "two reads" and `:123` says "On the hosted way each read is one batched download", citing `fetch.py:87-109`, which now points at `tree_at`/`sizes`. After this Epic the in-scope read is a `sizes` fetch and then a `read` fetch. In `threat-model.md`, `:434` ("D7.3, for T04 | the measurement of step 7.11") becomes untrue once D7.3 is decided, and `:387` lists T04 as open at the tag. For RATIFY: list `data-flow.md:122-123` and `threat-model.md:387`, `:434` under Relies on and in step 2, with what each becomes. T04's new text at `:275` should also say that on the hosted way the oversized blob is still fetched into the clone on disk, just not read into memory (as path 2's text already says). (`data-flow.md:122-123`; `threat-model.md:275`, `:387`, `:434`)
- Step 3's Docker run is not reproducible as written. The bare repository needs `uploadpack.allowFilter` and `uploadpack.allowAnySHA1InWant` set, as every hosted-way test sets them (`tests/drift/test_drift.py:55-59`), and the path `owner/repo.git` under the base URL (`Source/GitHub_Connector/settings.py:26`). Without them both images fail with `ANALYSIS_FAILED`, which says nothing about memory. In Git Bash, `-v "$SCRATCH:/repos"` also needs `MSYS_NO_PATHCONV=1`, or MSYS may rewrite the paths. For RATIFY: give the setup commands and the exact `curl` call for `POST /system/analyze`, and name the shell.
- Several Done lines are bash-only (Done 9's `| grep -i golden`, Done 11's `PYTHONPATH=Source lint-imports`). For RATIFY: state at the head of Done that the lines run in Git Bash. Done 14 checks `:124` but nothing checks the `:35` node change that step 2 promises: add a `git grep` for `:35`'s new text, or fold it into Done 14.
- Open questions: both are answered above from the code and a measured run; none needs a row in `docs/decisions/OPEN-DECISIONS.md`.
