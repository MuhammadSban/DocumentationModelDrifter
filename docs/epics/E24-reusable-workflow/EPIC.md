# E24: A reusable workflow that runs the check in an adopter's CI

Status: draft · Owner: Kaan

W-row: W4-2, W7-6 and W7-7 in `docs/state/WORK-ITEMS.md` · Branch: `E24-reusable-workflow`

## Goal

Give an adopting repository one `uses:` line that checks every push and pull request on its own runner. Today no workflow runs `drifter check` (`.github/workflows/` holds only `ci.yml` and `loadtest.yml`), so there is nothing to call, and the release (W4-1, step 4.3) cannot tag a workflow that does not exist. When this Epic closes, `.github/workflows/drifter.yml` (`on: workflow_call`) exists. It checks out the caller's repository with full history and its own repository at `job.workflow_sha`. It installs drifter from that second checkout: the dependencies hash-locked from `requirements-cli.txt` (step 7.7), the tool with `--no-deps`. It picks the base and head with a new module, `python -m drifter.action`, by rulings ACT-1 and ACT-2. It runs `drifter check --base`, then `drifter report`, whose exit code decides the job; the `advisory` input is on by default (ACT-3), and no verdict is never green. It uploads the answer file as an artifact with `if: always()`. It holds the seven hardening rules of step 7.6: `permissions: contents: read`, `persist-credentials: false`, event values only through `env:`, actions pinned by SHA, a timeout of 10 minutes, an artifact path naming one file, and `--base` always passed; it takes no secrets. A self-test in `ci.yml` calls it on the public fixture repository at L0 and L2 and checks each answer artifact against the golden answer and for tokens. A new public test repository, `kaan-kanadasi/drifter-action-test`, calls it by commit SHA, as adopters will. This is Phase 6 build order step 4.2 with steps 7.6 and 7.7 in the same pull request (the human, 2026-12-09); it changes no route, no answer and no contract.

## Relies on

Everything this Epic reads or changes, found by looking before the steps are written.

- Models: `docs/diagrams/dependency.md` changes (the Action is drawn dashed and "Phase 5, not built yet" at :5, :10, :17, :42; :70 says it "adds no Python package", untrue once `drifter.action` exists; :94 gains `action`'s public names; :105 gains `drifter.action` on line 1 of `layers`); `docs/diagrams/data-flow.md` changes (:5 and :12 name two ways in; the Action becomes the CLI way in on a runner's checkout, with a base step before it); `docs/diagrams/behavior.md` changes (the report's endings at :116-126 gain how `drifter.yml` turns them into a job result, and that a missing base ends as no verdict); `docs/diagrams/models-folder.md` reads (unchanged: the workflow writes nothing to `/models`); `docs/diagrams/model-seam.md` reads (unchanged: no generator changes); `docs/diagrams/threat-model.md` changes (level 8: EP6 at :171 becomes real rows; :66, :130, :159, :162, :255 say "not built yet"; T22, T23 and T37 at :291, :292, :306 and their status rows at :340, :341, :355; T33 at :351 and T40 at :358 re-read); `docs/diagrams/threat-model-cli.md` changes (:5, :23, :55, the dashed Action).
- Rulings: ACT-1 (the head on a pull request is its last commit), ACT-2 (the split point for a new branch, no verdict for an unfetchable base, never the first parent), ACT-3 (advisory by default; no verdict is never green), CLI-1 (a crash prints nothing on stdout and exits 2), TM-3 (`ci.yml` stays on `pull_request` with a read-only token and no secret), D9.4 (CI clones the fixture live and fails when it cannot), REL-1 and REL-2 (read: the tag that follows this Epic), INIT-1 (read: `drifter init` writes the caller workflow after the tag, not here), W0-7 (S1: the base picks the `ownership.json` that judges, so the base must be the right one).
- Invariants: INV-1 reads (no golden moves; the self-test compares against them); INV-2 reads (the workflow never falls back to the first parent, so a two-commit push cannot grant and then use); INV-3 reads (`.importlinter` gains `drifter.action` on line 1; the five contracts stay kept); INV-4 reads (`drifter.action` uses no regex on outside input).

## Steps

One commit per step, made after the step's check passes. Every new test is written first and seen failing on the unchanged code; its failing output is kept for the W-row. Each test asserts its own precondition, so a false premise fails it instead of letting it pass on the old code.

### Step 1/6: Pick the base and head, test first

- Files: `tests/drifter/test_action.py` (new, first), `Source/drifter/action.py` (new), `.importlinter` (line 1 of `layers` gains `drifter.action`; ask, R4).
  - `action.py`: `choose(repo, event_name, event, ref="", base="")`, returning a pair of strings, returns the base and head as full SHAs or raises `NoBase(reason)`. Rules: with `ref` and `base` both given, both must resolve to commits (one alone is `NoBase`); on `pull_request`, base `pull_request.base.sha` and head `pull_request.head.sha` (ACT-1); on `push`, head `after`, and base `before` when it is an ancestor of head, `git merge-base before after` when it is not (a force-push), and `git merge-base origin/$DEFAULT after`, `$DEFAULT` being `repository.default_branch` when `before` is all zeros (a new branch, ACT-2). A `before` missing from the checkout is fetched once by SHA (`git fetch --no-tags origin $BEFORE`); if that fails it is `NoBase` (ACT-2). An all-zero `after` (a deleted branch) and any other event are `NoBase`. It runs git with an argument list, never a shell, and uses no regex. `main()` reads `GITHUB_EVENT_NAME`, `GITHUB_EVENT_PATH`, `DRIFTER_REF` and `DRIFTER_BASE` and the checkout path from argv, prints the base and the head, space-separated, and exits 0, or prints one `::error::No verdict:` line with the reason and exits 2. It imports nothing from `drifter` or `models`.
  - Tests, on temporary git repositories with a local bare `origin` that has `uploadpack.allowAnySHA1InWant` set, as GitHub serves a commit by SHA: (1) a pull request gives the PR base and head, and the precondition asserts the checkout's HEAD is a merge commit different from the head, so the test tells the two apart; (2) a fast-forward push gives `before`, the precondition asserting `before` is an ancestor; (3) a force-push gives the merge-base, the precondition asserting `before` exists and is not an ancestor; (4) a new branch gives the merge-base with the default branch's `origin/` ref, the precondition asserting that ref exists and differs from head; (5) a new push on the default branch itself gives base equal to head; (6) a `before` missing locally but on `origin` is fetched and used, the precondition asserting `git cat-file -e` fails before the call; (7) a `before` on neither is `NoBase`; (8) `ref` and `base` given resolve, one alone or one unresolvable is `NoBase`; (9) an all-zero `after` and an unknown event are `NoBase`; (10) `main()` prints two SHAs and exits 0, or one `::error::` line on stderr and exits 2, nothing on stdout.
- Check: `python -m pytest -q tests/drifter/test_action.py` → `10 passed`
- Trailer: `Step: 1/6`

### Step 2/6: Lock what the Action installs (step 7.7), test first

- Files: `tests/test_supply_chain_pins.py` (two tests, first), `requirements-cli.in` (new), `requirements-cli.txt` (new, compiled), `.github/workflows/ci.yml` (`pip-audit` also reads `-r requirements-cli.txt`; ask, R4).
  - `requirements-cli.in` names the three dependencies of `pyproject.toml:11` and `setuptools`, the build backend of `pyproject.toml:4`, so `pip install --no-build-isolation` needs nothing unlocked. `requirements-cli.txt` is compiled with the command its header gives, as `requirements.txt` is: `uv pip compile requirements-cli.in --universal --python-version 3.12 --generate-hashes -o requirements-cli.txt`.
  - Tests: (1) every requirement line of `requirements-cli.txt` is `name==version` followed by at least one `--hash=sha256:`; (2) every dependency of `pyproject.toml` and the build backend's name are in it. Both fail first because the file does not exist.
- Check: `python -m pytest -q tests/test_supply_chain_pins.py` → `6 passed`
- Trailer: `Step: 2/6`

### Step 3/6: Add drifter.yml with the hardening rules (step 7.6), test first

- Files: `tests/test_drifter_workflow.py` (new, first), `.github/workflows/drifter.yml` (new; ask, R4), `docs/diagrams/threat-model.md` (EP6 at :171 becomes EP6.1 `.github/workflows/drifter.yml` and EP6.2 `python -m drifter.action`, so `tests/test_threat_model.py` passes again).
  - `drifter.yml`: `on: workflow_call` with inputs `advisory` (boolean, default `true`), `repository`, `ref` and `base` (strings, default empty); top-level `permissions: contents: read`; no `secrets:`; one job with `timeout-minutes: 10`. Steps: `actions/checkout` of `inputs.repository || github.repository` at `inputs.ref || pull_request.head.sha || github.sha`, `fetch-depth: 0`, `persist-credentials: false`, into `repo/`; `actions/checkout` of `job.workflow_repository` at `job.workflow_sha`, `persist-credentials: false`, into `drifter-src/`; a step that fails unless `git -C drifter-src rev-parse HEAD` equals `job.workflow_sha`; `actions/setup-python` at `3.12.16`; `pip install --require-hashes -r drifter-src/requirements-cli.txt`, then `pip install --no-deps --no-build-isolation ./drifter-src`; `python -m drifter.action repo`, whose two SHAs feed `drifter check $HEAD --base $BASE --repo repo > $RUNNER_TEMP/drifter-answer.json || true`, and which on exit 2 leaves no answer file; `drifter report $RUNNER_TEMP/drifter-answer.json`, with `--advisory` when the input is on, `if: always()`; `actions/upload-artifact` with `if: always()`, `path` the answer file alone, `name: drifter-answer-` and the checked commit, `overwrite: true`, `if-no-files-found: warn`. Every value from the event or an input reaches a `run:` script only through `env:`.
  - Tests: one function `rule_breaks(workflow)` returns each broken rule by name, and the tests assert it returns `[]` for `drifter.yml` and names the rule for each planted break: `persist-credentials: true`, a `permissions` with a write, a `${{ }}` inside a `run:`, a `timeout-minutes` over 10 or missing, an upload path with a wildcard or a second line, a check step without `--base`, a report or upload step without `if: always()`, an install without `--require-hashes` or without `--no-deps`, a `secrets:` key, and a Python version other than the Dockerfile's. Pinning by SHA stays with `tests/test_supply_chain_pins.py`, which already reads every workflow file. `tests/test_threat_model.py::test_every_real_entry_point_has_a_row` goes red when `drifter.yml` lands and green with the EP6 rows.
- Check: `python -m pytest -q tests/test_drifter_workflow.py tests/test_threat_model.py tests/test_supply_chain_pins.py` → all passed, 0 failed
- Trailer: `Step: 3/6`

### Step 4/6: Self-test drifter.yml in CI on the fixture, test first

- Files: `tests/workflow/__init__.py` and `tests/workflow/test_answer_artifact.py` (new, first), `tests/workflow/answer_artifact.py` (new), `.github/workflows/ci.yml` (two jobs; ask, R4).
  - `ci.yml`: job `self-test`, a matrix of L0 (`9f79b3a…`, base `871c9b1…`) and L2 (`081f258…`, base `d243a81…`) on `kaan-kanadasi/doc-tracker-model-fixtures`, each `uses: ./.github/workflows/drifter.yml` with `repository`, `ref` and `base` and the default advisory, so both legs end green (L2 is drift, exit 0 in advisory mode). Job `self-test-artifacts`, `needs: self-test`, `if: always()`, downloads every `drifter-answer-*` artifact and runs `python tests/workflow/answer_artifact.py` on the download folder.
  - `answer_artifact.py` fails unless: there is one folder per case and each holds exactly one file; the file parses as JSON with the keys `aligned`, `structural`, `behavioral`, `ownership` and `within_tolerance` (AC-06, REQ-04); the answer without `within_tolerance` equals that case's `expected.drift` in `docs/contract/model-golden-outputs.json` (INV-1); and no token appears in its bytes: `ghs_`, `ghp_`, `gho_`, `ghu_`, `ghr_`, `github_pat_`, `x-access-token` (AC-09, REQ-06).
  - Tests: a folder copied from the golden answers passes; a planted token, a second file, a missing case, a wrong `drift` and a missing key each fail with the reason named.
- Check: `python -m pytest -q tests/workflow/` → all passed, 0 failed
- Trailer: `Step: 4/6`

### Step 5/6: Make the models, the spec and the threat model say the Action exists

- Files: `docs/diagrams/dependency.md` (:5, :10, :17, :42, :70, :94, :105), `docs/diagrams/data-flow.md` (:5, :12 and the diagram: the Action as the CLI way in on a runner's checkout, with the base step), `docs/diagrams/behavior.md` (after :126: how `drifter.yml` turns `drifter report`'s exit code into a job result, the artifact kept in every ending, and a missing base as no verdict), `docs/base/specifications.md` (:676-678, "Only the git readers run git", gains the Action's base step; any other line the review or the build finds untrue; R2), `docs/diagrams/threat-model.md` (:66, :130, :159, :162, :255; T22, T23 and T37 restated at :291, :292, :306 and their status at :340, :341, :355, each naming the test that holds it), `docs/diagrams/threat-model-cli.md` (:5, :23, :55), `docs/README.md` (only if a new doc file needs a line), `docs/state/WORK-ITEMS.md` (W4-2's AC label: the artifact is AC-06, no token is AC-09). All but `threat-model*.md`, `docs/README.md` and `WORK-ITEMS.md` are protected (ask, R4).
- Check: `git grep -n "not built" -- docs/diagrams/dependency.md docs/diagrams/threat-model.md docs/diagrams/threat-model-cli.md` → prints nothing
- Trailer: `Step: 5/6`

### Step 6/6: Prove it in CI and in the test repo, and record the runs

Each push and the test repository's creation are remote writes, each asked for first.

- Files: `docs/state/WORK-ITEMS.md` (the W4-2, W7-6 and W7-7 rows quote each run's id and result).
  - CI on the branch: the self-test's two legs, the artifact job and the hash-checked install green.
  - 7.7's proof: a scratch commit with one hash of `requirements-cli.txt` changed, pushed to a scratch branch and never merged, fails at the install step.
  - The test repository `kaan-kanadasi/drifter-action-test`, made with the noreply email: a small Python package, `/models` from `drifter init`, and a caller workflow on `push` and `pull_request` with `uses: MuhammadSban/DocumentationModelDrifter/.github/workflows/drifter.yml@` and step 5's full SHA. (a) With `advisory: false`, one push of two commits, the first raising volatility in `scope.json`, the second adding drift: red, with the artifact. (b) Updated `/models` from `drifter update`: green. (c) The same drift with no inputs: green with a `::warning`. (d) A push that makes no verdict: red, also in advisory mode, with the artifact. (e) A pull request in the test repository: the artifact names `pull_request.head.sha`. (f) Branch `django-timing`, from `main`, with Django's source at a pinned release under `django/` and `/models` from `drifter update`: the checkout step's and the check step's times recorded and compared with 38 s, not a gate.
- Check: `git grep -n "drifter-action-test" -- docs/state/WORK-ITEMS.md` → the W4-2 row quotes the run ids of (a) to (f)
- Trailer: `Step: 6/6`

## Done criteria

Each line is a command and the output that means done. The auditor re-runs every line at HEAD.

Baseline, the same for every Epic:

1. CI green: `gh run list --commit $(git rev-parse HEAD) --limit 1 --json conclusion --jq ".[0].conclusion"` → `success`
2. Spec lines updated: `git diff --stat main...HEAD -- docs/base/specifications.md` → every spec line this Epic made wrong is in the diff; empty when the Epic changes no behavior
3. No open row for this Epic: `git grep -n "E24" -- docs/decisions/OPEN-DECISIONS.md` → prints nothing
4. The human accepts. The one line that is the human's word and not a command: it comes after lines 1 to 3 and the Epic's own lines pass.

This Epic's own:

5. The whole suite: `python -m pytest -q` → 0 failed, except `tests/drifter/test_cli.py::test_a_closed_stdout_exits_2_with_one_line` on Windows (CLI-1's known gap, failing on `main` too)
6. Lint: `ruff check` → `All checks passed!`
7. Imports: `PYTHONPATH=Source lint-imports` → `Contracts: 5 kept, 0 broken.`
8. No contract change: `git diff --stat main...HEAD -- docs/contract/` → prints nothing
9. The CLI is untouched: `git diff --stat main...HEAD -- Source/drifter/cli.py Source/drifter/check.py Source/drifter/report.py` → prints nothing
10. No write permission, no secret: `python -c "import yaml; w = yaml.safe_load(open('.github/workflows/drifter.yml')); print(w['permissions'], 'secrets' in w[True]['workflow_call'], [j.get('permissions') for j in w['jobs'].values()])"` → `{'contents': 'read'} False [None]`
11. The filled-copy check of `docs/templates/README.md`, run on `docs/epics/E24-reusable-workflow/EPIC.md` and `DESIGN.md` → prints nothing
12. The self-test ran on HEAD: `gh run view $(gh run list --commit $(git rev-parse HEAD) --workflow CI --limit 1 --json databaseId --jq ".[0].databaseId") --json jobs --jq ".jobs[] | .name + \" \" + .conclusion"` → both `self-test` legs and `self-test-artifacts` end `success`
13. The install is hash-checked and from the workflow's own commit: `gh run view $(gh run list --commit $(git rev-parse HEAD) --workflow CI --limit 1 --json databaseId --jq ".[0].databaseId") --log | grep -c -e "--require-hashes" -e "drifter-src is job.workflow_sha"` → at least 4 (two legs, two lines each)
14. A wrong hash fails the install: `gh run view $SCRATCH --json jobs --jq ".jobs[].steps[] | select(.conclusion == \"failure\") | .name"` → the install step
15. Red on drift, then green (`$RUN_A` to `$RUN_F` and `$SCRATCH` are the run ids the W4-2 and W7-7 rows quote): `gh run view --repo kaan-kanadasi/drifter-action-test $RUN_A --json conclusion,headSha` → `failure`; `gh run download --repo kaan-kanadasi/drifter-action-test $RUN_A` → one `drifter-answer-*` folder whose answer has `aligned` `false`; run (b) → `success`
16. Advisory by default (ACT-3): run (c) → `success`, and `gh run view --log` holds a `::warning`
17. No verdict is never green: run (d) → `failure`, with a `drifter-answer-*` artifact
18. The pull request's last commit (ACT-1): run (e)'s artifact names `pull_request.head.sha`, not GitHub's merge commit
19. Django timing: `git grep -n "django-timing" -- docs/state/WORK-ITEMS.md` → the W4-2 row gives the checkout step's and the check step's seconds and compares them with 38 s
20. The docs: `git diff --stat main...HEAD -- docs/` → names `dependency.md`, `data-flow.md`, `behavior.md`, `threat-model.md`, `threat-model-cli.md`, `specifications.md` and `WORK-ITEMS.md`
21. After the merge, on the human's word: `curl -s https://documentationmodeldrifter-production.up.railway.app/system/health` → `tool_version` ends with the merge commit's short SHA

## Open questions

- Does GitHub serve a commit that a force-push left on no branch, by SHA, to `git fetch origin $BEFORE`? Step 1 fetches it when the full checkout lacks it. Not verified; if GitHub refuses, the base is `NoBase` and the check is red with no verdict, which ACT-2 allows ("If the before commit cannot be fetched, the check gives no verdict").
- Does locking `setuptools` and installing with `--no-build-isolation` belong to step 7.7? Card 7.7 names only the runtime dependencies; without the lock, pip's build isolation installs `setuptools>=64` unpinned at every run (`pyproject.toml:4`), which is T23's threat again.
- Does `docs/diagrams/data-flow.md` need a new way in, or only a sentence that the Action is the CLI way on a runner's checkout?
- Card 4.2's Done line names a "CI test [that] asserts drifter.yml passes --base"; step 3's `rule_breaks` holds it. Card 7.6 says the seven rules; step 3 asserts those and four more (report and upload `if: always()`, the hash-checked install, no `secrets:`, the Python version).

## Review

Not reviewed yet: the design reviewer writes RATIFY or REVISE here.
