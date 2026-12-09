# E22: A local load test and a baseline, before changing anything

Status: ratified · Owner: Kaan

W-row: W6-2 in `docs/state/WORK-ITEMS.md` (a new row, written in step 6/6; see "Coordination with Epic E21" below) · Branch: `E22-load-test-baseline`

Phase 6 build order step 5.2 (card `#s5-2`). Settled with the human in a grilling session on 2026-12-08; the answers are under "The human's answers" below.

## Goal

When this Epic closes, a new workflow, `.github/workflows/loadtest.yml`, runs on `workflow_dispatch`, weekly, and on a pull request that touches the load test. It builds the service image, starts it on a Docker network created with `--internal`, and serves it bare fixture copies from `/remotes` through `DRIFTER_REMOTE_BASE_URL=file:///remotes/`, so the container can make no outside call. From the runner it then runs the open-loop rate grid (`tools/loadtest/loadtest.py`: 1, 3, 5, 10 and 100 requests per second on `kaan-kanadasi/doc-tracker-model-fixtures`, without `/models` at `871c9b156d` and with `/models` at `9f79b3abad`, 180 s per level, the first 90 s discarded, a fresh container per level, the ramp of a fixture ending early at a "GENERATOR LIMIT") and then four locust scenarios: S1 to S3 with `locust --headless -u 40 -r 10 -t 2m`, and S4, a burst of 60 checks, with `-u 60 -r 60`. Both generators aim only at the container's address on the internal network. The job prints p50 and p95 per route, the 500 rate and the peak memory from `docker stats` to the log and the job summary, and uploads the CSVs as an artifact; it writes nothing to the repository and never fails on the numbers. Row W6-2 holds two rows: the 2026-11-24 laptop baseline, from `../loadtest-5.2/levels.csv` and `machine.json`, marked as not directly comparable (other machine, no Docker, other fixture), and the job's own first run, which is the reference that step 5.3 compares against. No `/system` route, status or the pod contract changes: this Epic only measures. The later steps of group 5 (5.1, 5.3) need these numbers.

## The human's answers

Grilling, 2026-12-08, each accepted as recommended:

- Q1 Lane: Epic E22.
- Q2 No INVARIANTS row and no planted red run: the job asserts nothing and gates nothing; its guard and summarizer have unit tests in the existing CI run.
- Q3 The workflow file lands only in the final step, with its threat-model row, after E21 merges and the branch is rebased; the human sees its diff.
- Q4 The job's first run comes from a `pull_request` trigger limited to the load test's own paths, on the E22 PR (opened on the human's OK); that run is the reference row.
- Q5 The generators run on the runner and reach the container by its IP on an `--internal` network with the default gateway mode; no port is published.
- Q6 One shared guard: a literal IP only, inside the internal network's CIDR from `docker network inspect`, that CIDR private and not loopback; everything else refused before any request; the job aborts unless the network reports `Internal: true`.
- Q7 Files under `tools/loadtest/`, tests under `tests/loadtest/` (standard library only), locust alone in a hash-locked `requirements-load.txt`, psutil dropped, a warning-only pip-audit of that lock inside the load job (`ci.yml` is E21's); `../loadtest-5.2/` untouched.
- Q8 Fixtures built on the runner, mounted read-only at `/remotes`; the laptop row is marked not directly comparable.
- Q9 A fresh container per grid level, about 50 min in all, `timeout-minutes: 75`, a `concurrency` group, a weekly cron at another hour than CI's, the GENERATOR LIMIT stop kept.
- Q10 The job fails only on setup, a refused target, a network that is not internal or a dead container, never on the numbers; summary to the log and the job summary, CSVs as an artifact, nothing written to the repository.
- Q11 One locust User class per scenario, each in its own run with `--csv`, plus a sampler of health and `GET /system/analysis/{id}` once a second.
- Q12 The container runs on the image's defaults (2 slots, 80 s) with only `DRIFTER_REMOTE_BASE_URL` and a tmpfs runs dir set, and no `RAILWAY_*` variable.
- Q13 `actions/upload-artifact` pinned by commit SHA, added to ED7 and T24 in the final step.
- Q14 The shared-doc edits are the list under "Coordination with Epic E21", which the design review extended.
- Q15 `psf/requests` pinned to a release at its commit SHA; which release is row E22-a (see Open questions Q-b).

After the design review at `01ca519`, 2026-12-08:

- S3: two tester users start a run during S1; one runs the pod suite, the other's setup gets 409 "another test session is active" (`Source/GitHub_Connector/course.py:183-188`), which is recorded as expected. The job publishes the pod suite's two fixture repositories under their contract names so the run works offline.
- E22-a: `v2.34.2`, pinned by SHA (answered in session; the ruling file is the human's to write, see Open questions Q-b).

## Relies on

- Models: `docs/diagrams/threat-model.md` changes in step 6/6 (the edits are listed under Coordination). It is a level-8 diagram (`CLAUDE.md`, authority order), so no DESIGN.md: no trust boundary moves and nothing under `Source/` changes. `docs/diagrams/dependency.md` reads (the load test lives under `tools/` and `tests/loadtest/`, outside the module map and `.importlinter`; it imports nothing under `Source/`); `data-flow.md` reads (no data moves through a check that did not before; the card's data-flow model for 5.2 draws only the measuring flow around the service); `behavior.md` reads (no route gains, loses or changes a status; the card: "Behavior: not changed by this step"); `models-folder.md`, `model-seam.md`: not touched.
- Rulings: E22-a, once the human files it (Q-b).
- Invariants: none read or changed (Q2).
- Code read, not changed: `Dockerfile` (one uvicorn worker, `DRIFTER_RUNS_DIR=/app/runs`, port 8000, runs as uid 10001); `Source/GitHub_Connector/settings.py:27`, `:40`, `:43` (defaults: `remote_base_url` `https://github.com/`, `analysis_deadline` 80, `max_concurrent` 2, the same values as the laptop run); `Source/Tester/client.py:38-57` (the tester's address guard applies only on Railway, so off Railway a tester run may target `http://127.0.0.1:8000/system` inside the container); `Source/Tester/own_system.py:12`, `:39` (that target is the tester's own system); `Source/GitHub_Connector/course.py:183-188` (one test session at a time); `Source/Tester/pod_tests.py:27`, `:32` with `docs/contract/golden-outputs.json:2` and `model-golden-outputs.json:2` (the pod suite checks `ParthGupta06/doc-tracker-fixtures` and `kaan-kanadasi/doc-tracker-model-fixtures`); `tests/connector/test_analyze_drift.py:56-65` (bare remotes with `uploadpack.allowFilter` and `uploadpack.allowAnySHA1InWant`, served through `DRIFTER_REMOTE_BASE_URL`); `tests/test_threat_model.py` (a workflow file without a row under "Entry points" fails CI); `tests/test_supply_chain_pins.py:27-30` (every workflow pins its actions by SHA).
- Outside the repository, read, never changed or deleted: `../loadtest-5.2/` (`loadtest.py`, the open-loop script behind the card's chart, its stop at `:377-381`; `seq.py`; `levels.csv`; `machine.json`; `raw/`). Step 3/6 commits an adapted copy.
- Docs read: Docker's `docker network create --internal` reference (containers on an internal network reach no other network; the host may reach any container IP directly unless the network is created with gateway mode `isolated`; read through Context7 on 2026-12-08), which is why the runner reaches the container by IP and no port is published (moby issue 36174); Locust's configuration docs (`--headless`, `-u`, `-r`, `-t`, `--host`, `--csv` writing `_stats.csv` with p50 and p95 per request name).
- Fixtures: `kaan-kanadasi/doc-tracker-model-fixtures` (the grid at `871c9b156d87040346ef667ace936bf72a6a9c1e`, "Python code, no /models yet", and `9f79b3abadd445010e876177ed42745079397d47`, "Commit /models as drifter init writes it"; also the pod suite's model fixture) and `ParthGupta06/doc-tracker-fixtures` (the pod suite's drift fixture), each mirrored from GitHub with `git clone --mirror` (every commit the pod suite and the grid name is tagged there, L-pre to L8); `psf/requests` at `v2.34.2`, commit `6e83187b8feb273ed4c6cdab5efd8d54901dfab3` (E22-a), with `/models` generated on the runner by `drifter init`, as `lt/requests` and 40 copies `lt/requests-01` to `lt/requests-40`.

### Coordination with Epic E21

E21 (steps 8.6 and 8.4) is being built at the same time. Until it merges, E22 edits none of the files E21 owns: `Source/drifter/check.py`, `Source/drifter/cli.py`, `Source/GitHub_Connector/api.py`, `Source/Frontend/model_drift.py`, `Source/Tester/pod_tests.py`, `scripts/model_fixture.py`, `tests/drifter/`, `tests/connector/test_golden.py`, `tests/tester/`, `tests/frontend/`, `docs/contract/**`, `GLOSSARY.md`, `.claude/agents/**`, `.github/workflows/ci.yml`. E22 needs none of them.

The shared docs, which both Epics touch, are edited only in step 6/6, after E21 has merged to `main` and this branch is rebased onto it. If E21 has not merged when steps 1/6 to 5/6 are committed, the work stops there and the human is told; step 6/6 starts only after the merge and the rebase. Intended edits, line numbers as of `main` at `da5f46e`:

- `docs/diagrams/threat-model.md`:
  - a new entry-point row `EP4.2 | .github/workflows/loadtest.yml | Builds the image and load-tests it on an internal Docker network, manually, weekly and on a pull request that touches the load test | TL8, and any PR author | TB7 | .github/workflows/loadtest.yml` (after `:161`);
  - ED2 (`:112`): "Actions runners for CI and the load test", citing `loadtest.yml` too;
  - ED7 (`:117`): adds `actions/upload-artifact` with its pinned SHA and cites `loadtest.yml`;
  - TB7 subgraph (`:69-73`): a node for the load job, beside the push to `main`;
  - the STRIDE element row "CI and the deploy, `ci.yml` and a push to `main`" (`:253`): names `loadtest.yml` as well, with the same threats T24 and T43;
  - T24 (`:290`): EP column adds EP4.2; "where" adds the new workflow's pins and `requirements-load.txt`; its status row (`:339`) says three requirements files are hash-locked, not both;
  - T43 (`:308`): EP column adds EP4.2; "where" adds `loadtest.yml`, also `pull_request` and `contents: read`, no secret, and that a fork PR there runs Docker for up to 75 min on GitHub's runner.
- `docs/state/WORK-ITEMS.md`: a new row W6-2 (the laptop row and the job's first run, with the run id) and a Next action line.
- `docs/diagrams/dependency.md`, `data-flow.md`, `behavior.md`, `models-folder.md`, `model-seam.md`, `docs/invariants/INVARIANTS.md`, `docs/base/specifications.md`: no change (see Relies on; the design review at `01ca519` found no line of `specifications.md` or `structure.md` that names `tools/` or the requirements files).
- `docs/decisions/OPEN-DECISIONS.md`: the whole "Epic E22" section the design review added at the end of the file (its heading, Detail line and table with row E22-a) leaves when the human files the ruling, so Done line 3 prints nothing.

## Steps

One commit per step, made after the step's check passes; the one exception is step 6/6, which has two commits with its trailer (the workflow and shared-doc edits, then the first run's numbers), as Open questions Q-a settles. Steps 1/6 to 4/6 are built test first (red, then green).

### Step 1/6: Add the target guard

`tools/loadtest/target.py`, standard library only, with one function `check(host, allowed_net)` that both generators call before any request. It accepts a host only if it is a literal IPv4 or IPv6 address (no hostname, so no DNS lookup), the address lies inside `allowed_net`, and `allowed_net` is itself a private network that is not loopback or link-local. Everything else raises `TargetRefused` with the reason: `localhost`, `127.0.0.1`, `::1`, any name (among them `*.railway.app`, `*.up.railway.app`, `*.onrender.com`), a public address, an address outside `allowed_net`, and an `allowed_net` that is public or loopback. A `http://IP:PORT` URL is accepted in the same way, by its host. `tests/loadtest/conftest.py` puts `tools/loadtest` on `sys.path`; no `__init__.py`, as no folder under `tests/` has one.

- Files: `tools/loadtest/target.py` (new), `tests/loadtest/conftest.py` (new), `tests/loadtest/test_target.py` (new)
- Check: `pytest tests/loadtest/test_target.py -q` → every test passed, none skipped; the cases include Railway, onrender, a public IP, localhost, `127.0.0.1`, a hostname, an address outside the net, a public `allowed_net`, and one accepted internal IP
- Trailer: `Step: 1/6`

### Step 2/6: Add the result summarizer

`tools/loadtest/summarize.py`, standard library only, run as `python summarize.py RESULTS_DIR`. It reads the rate grid's raw request and probe CSVs, locust's `*_stats.csv` per scenario and the `docker stats` samples (one line per second, memory in Docker's `MiB`/`GiB` format), and writes `summary.csv` with one row per level or scenario and route: requests, p50 and p95 in seconds, the 500 rate in percent, and the peak memory in MB of the container for that level or scenario. It prints the same table as Markdown, with the header `| run | route | requests | p50_s | p95_s | pct_500 | peak_mem_mb |`, for the log and `$GITHUB_STEP_SUMMARY`. Percentiles use the linear interpolation of the original script's `pct`.

- Files: `tools/loadtest/summarize.py` (new), `tests/loadtest/test_summarize.py` (new), `tests/loadtest/data/` (new, small CSV samples)
- Check: `pytest tests/loadtest/test_summarize.py -q` → every test passed; one case recomputes p50 and p95 of a known sample, one parses `1.234GiB / 15.6GiB` and `512MiB / 15.6GiB`, one counts a 500 rate
- Trailer: `Step: 2/6`

### Step 3/6: Commit the adapted open-loop script

`tools/loadtest/loadtest.py`, from `../loadtest-5.2/loadtest.py` (the original stays where it is). Changes: the host, port and `--allowed-net` come from arguments and pass `target.check` before the first request, or the script exits 2 with the reason; it no longer starts, monitors or kills a server, so psutil, `stay_awake`, the Windows socket codes and the battery check go (the job starts a fresh container per level and samples `docker stats`); it runs one rate per call; the repository and the commit come from arguments; the raw CSVs and the level row keep their columns, less the psutil ones. The stop of the original (`:377-381`: a send rate under 95 % of the offered rate, over 1 % of sockets exhausted, or a loop lag over 1 s) is kept: the script then prints `GENERATOR LIMIT at RATE/s` and exits 3, and `job.sh` (step 5/6) ends that fixture's ramp on exit 3. A level that ends normally prints `LEVEL FIXTURE RATE/s done` and exits 0.

- Files: `tools/loadtest/loadtest.py` (new), `tests/loadtest/test_loadtest.py` (new)
- Check: `pytest tests/loadtest/test_loadtest.py -q` → every test passed; one case runs the script with `--host 8.8.8.8` and with `--host localhost` and sees exit 2 and no connection attempt (the socket layer patched to fail the test if called), one case feeds the stop rule a row with a 90 % send rate and sees exit 3 and the `GENERATOR LIMIT` line
- Trailer: `Step: 3/6`

### Step 4/6: Add the locustfile and its hash-locked requirements

`tools/loadtest/locustfile.py` with one User class per scenario, picked on the command line:

- `S1`: 40 users repeat one `/system/analyze` pair on `lt/requests`.
- `S2`: 40 users, each on its own bare copy, `lt/requests-01` to `lt/requests-40`.
- `S3`: S1's users plus `Tester`, 2 users that each set up one tester session against `http://127.0.0.1:8000/system`, the container's own system, and run it; one runs the pod suite, the other's setup answers 409 "another test session is active" (`course.py:183-188`), which counts as expected under the name `tester setup (expected 409)`.
- `S4`: a burst of 60 checks on `lt/requests`, run with `-u 60 -r 60`, each user posting once.
- `Sampler`: health and `GET /system/analysis/{id}` once a second in every scenario, the id from one `/analyze` the job makes first, passed in `LOADTEST_ANALYSIS_ID`.

A `test_start` listener calls `target.check(environment.host, LOADTEST_ALLOWED_NET)` and quits the run before any user starts if it is refused. `requirements-load.in` names locust; `requirements-load.txt` is locked from it with hashes by the `uv pip compile` line at its top, as `requirements.in` is.

- Files: `tools/loadtest/locustfile.py` (new), `requirements-load.in` (new), `requirements-load.txt` (new), `tests/loadtest/test_locustfile.py` (new; `pytest.importorskip("locust")`, so CI, which does not install locust, skips it)
- Check: in a venv with `pip install --require-hashes -r requirements-load.txt`, `pytest tests/loadtest/test_locustfile.py -q -rs` → every test passed, none skipped; one case fires `test_start` with host `https://example.up.railway.app` and sees the run quit with no request sent, one case sees a 409 on the second tester setup counted as a success
- Trailer: `Step: 4/6`

### Step 5/6: Add the job script

`tools/loadtest/job.sh`, run by the workflow and on any Linux machine with Docker. In order:

1. Build the fixtures on the host, under `$WORK/remotes`: mirror `kaan-kanadasi/doc-tracker-model-fixtures` and `ParthGupta06/doc-tracker-fixtures` with `git clone --mirror` under their contract names; clone `psf/requests` at `6e83187b8feb273ed4c6cdab5efd8d54901dfab3` (E22-a), commit `drifter init`'s `/models` into it and push it as `lt/requests.git` and as 40 copies `lt/requests-01.git` to `lt/requests-40.git`; set `uploadpack.allowFilter` and `uploadpack.allowAnySHA1InWant` on every bare repo. Print `FIXTURES ready COUNT`.
2. Build the image.
3. Create the network with `--internal`, read `docker network inspect`, and abort unless it reports `Internal: true`; print `NETWORK internal=true CIDR`.
4. For each grid fixture and rate: start a fresh container (no published port, `/remotes` mounted read-only, a tmpfs runs dir, `DRIFTER_REMOTE_BASE_URL=file:///remotes/`, no `RAILWAY_*` variable), read its IP, wait for health, sample `docker stats` once a second in the background, run `loadtest.py` for one rate, remove the container; on exit 3 skip the fixture's higher rates.
5. Each locust scenario the same way, one container each, printing `SCENARIO NAME done`.
6. Run `summarize.py` over the results.

`--fixtures-only DIR` stops after part 1, so the fixture build can be checked without Docker.

- Files: `tools/loadtest/job.sh` (new)
- Check: `D=$(mktemp -d) && bash tools/loadtest/job.sh --fixtures-only "$D" && ls "$D/remotes/lt" | grep -c "^requests" && git -C "$D/remotes/kaan-kanadasi/doc-tracker-model-fixtures.git" config uploadpack.allowFilter` → `41`, then `true`
- Trailer: `Step: 5/6`

### Step 6/6: Add the workflow and the shared-doc edits, then record the first run

Precondition: E21 has merged to `main`. The workflow file cannot land before its threat-model row without turning `tests/test_threat_model.py` red, and the threat model is a shared doc (see Coordination). Rebase this branch onto `origin/main`, re-run the checks of steps 1/6 to 5/6, then build this step. If E21 has not merged, stop and tell the human; do not rebase or merge around it.

`.github/workflows/loadtest.yml` (an ask file: the human sees the diff first): `on: workflow_dispatch`, `schedule` (weekly, at an hour other than CI's `17 6 * * 1`), and `pull_request` with `paths: [tools/loadtest/**, requirements-load.txt, .github/workflows/loadtest.yml]`; `permissions: contents: read`; `timeout-minutes: 75`; a `concurrency` group so two runs never overlap; `actions/checkout` and `actions/setup-python` at CI's SHAs and `actions/upload-artifact` pinned by commit SHA; a warning-only `pip-audit` over `requirements-load.txt`; `pip install -e .` for `drifter init`; `job.sh`; the summary to `$GITHUB_STEP_SUMMARY`; the CSVs as an artifact. First commit: the workflow and every shared-doc edit listed under Coordination, with the W6-2 row holding the laptop baseline. Then the PR is opened (the human's OK first); its run is the job's first run. Second commit: that run's numbers and run id in W6-2.

- Files: `.github/workflows/loadtest.yml` (new), `docs/diagrams/threat-model.md`, `docs/state/WORK-ITEMS.md`, `docs/decisions/OPEN-DECISIONS.md` (the "Epic E22" section leaves, once the human has filed E22-a), this file
- Check: `pytest tests/test_threat_model.py tests/test_supply_chain_pins.py -q && gh run list --workflow loadtest.yml --branch E22-load-test-baseline --limit 1 --json conclusion --jq ".[0].conclusion"` → every test passed, then `success`
- Trailer: `Step: 6/6`

### Recorded during the build

- The Sampler (one user) and the Tester (two users) are fixed-count locust users on top of the 40, so the job runs S1 and S2 with `-u 41 -r 10`, S3 with `-u 43 -r 10` and S4 with `-u 61 -r 61` (`tools/loadtest/job.sh`); the 40 checking users and the burst of 60 are as above.
- A check sends only `commit_id`, so its base is the head's first parent, as in the laptop script (`../loadtest-5.2/loadtest.py:133`).
- The job gives the bare repositories under `/remotes` to uid 10001 (`sudo chown` on the runner) before the first container starts: git refuses to serve a repository another user owns, and a `safe.directory` override in the container's environment did not reach the git process that serves a local repository (the PR's second run, 48211378938, failed with `REPOSITORY_NOT_FOUND`). The container's settings stay Q12's two.
- locust exits 1 when any request failed; the job reads that as a number, and fails only on a higher exit code, a failed first check (it prints the answer and the container's log) or a container that died (Q10).

## Done criteria

Each line is a command and the output that means done. The auditor re-runs every line at HEAD.

Baseline, the same for every Epic:

1. CI green: `gh run list --workflow ci.yml --commit $(git rev-parse HEAD) --limit 1 --json conclusion --jq ".[0].conclusion"` → `success`
2. Spec lines updated: `git diff --stat main...HEAD -- docs/base/specifications.md` → empty: the Epic changes no behavior of the service
3. No open row for this Epic: `git grep -n "E22" -- docs/decisions/OPEN-DECISIONS.md` → prints nothing
4. The human accepts. The one line that is the human's word and not a command: it comes after lines 1 to 3 and the Epic's own lines pass.

This Epic's own:

5. The unit tests pass: `pytest tests/loadtest -q -rs` → every test passed; only `test_locustfile.py` may skip, and only when locust is not installed
6. The locustfile's guard bites: in a venv with `requirements-load.txt` installed, `pytest tests/loadtest/test_locustfile.py -q -rs` → every test passed, none skipped
7. Every workflow is in the threat model and pins its actions: `pytest tests/test_threat_model.py tests/test_supply_chain_pins.py -q` → every test passed
8. The job ran its grid and locust on the internal network and passed: `RUN=$(gh run list --workflow loadtest.yml --branch E22-load-test-baseline --status success --limit 1 --json databaseId --jq ".[0].databaseId") && gh run view "$RUN" --log > run.log && grep -q "NETWORK internal=true" run.log && grep -c -E "LEVEL .* done|GENERATOR LIMIT at" run.log && grep -c "SCENARIO .* done" run.log && grep -q "| p95_s |" run.log` → a level count of at least 2 (one per fixture; ten when no ramp hit its limit), then `4`, and exit 0
9. No port is published: `grep -n -E "(^|[[:space:]])(-p[[:space:]]+[0-9]|--publish|-P([[:space:]]|$))" tools/loadtest/job.sh .github/workflows/loadtest.yml` → prints nothing
10. No outside target is named: `grep -n -i -E "railway|onrender" tools/loadtest/job.sh tools/loadtest/loadtest.py tools/loadtest/locustfile.py .github/workflows/loadtest.yml` → prints nothing
11. The lock is hash-locked and installs: `grep -c -- "--hash=sha256:" requirements-load.txt && pip install --dry-run --require-hashes -r requirements-load.txt` → a number above 0, then exit 0
12. CI's workflow and E21's files are untouched: `git diff --name-only origin/main...HEAD -- .github/workflows/ci.yml Source/ scripts/ tests/drifter tests/connector tests/tester tests/frontend docs/contract GLOSSARY.md .claude/agents` → prints nothing
13. W6-2 holds both rows: `git grep -n "W6-2" -- docs/state/WORK-ITEMS.md` → a row that cites the 2026-11-24 laptop baseline (`Intel(R) Core(TM) Ultra 9 185H`) and the run id of line 8's run

## Open questions

- Q-a: R7 says the PR is opened "when the last step is committed, before the audit". Here the job's first run comes from the PR's own `pull_request` trigger (grilling Q4, option a), so step 6/6 has two commits: the workflow and shared-doc edits, then, after the PR's run, the numbers in W6-2. Is a second commit on the open PR inside R7, or does it need the human's call? Draft answer: inside R7, because the PR is still opened after the last step's first commit and before the audit, and the auditor re-runs Done at the final HEAD. Answer (design reviewer): inside R7. R7 fixes when the PR opens (after the last step is committed, before the audit) and that every commit carries its `Step:` line; it does not cap a step at one commit, and the trailer hook accepts `Step: 6/6` on both (`CLAUDE.md` R7; `docs/epics/README.md` Lifecycle 3 and 4; `.claude/hooks/step-trailer.py:14`). The cap is the template's line "One commit per step", copied at this file's line 36, which must then name step 6/6's two commits as the exception. (It now does, at line 68, under Steps; checked at `84afc9e`.)
- Q-b: the human accepted pinning requests to "the latest 2.32.x" (grilling Q15), on the drafter's belief that 2.32.x was the latest line. The latest release on 2026-12-08 is `v2.34.2` (`gh api repos/psf/requests/releases/latest`), and this draft pins it, because the point of the question was the latest release at a pinned SHA. Confirm with the human. Not answerable from code, a model or a ruling: it contradicts the human's recorded answer, so it is the human's call (R1), row E22-a in `docs/decisions/OPEN-DECISIONS.md`. The tag and SHA hold (`gh api repos/psf/requests/commits/v2.34.2` gives `6e83187b…`). Answer (the human, in session, 2026-12-08): `v2.34.2`, pinned by SHA. The ruling file `docs/decisions/RULED/E22-a-*.md` is the human's to write (R1); row E22-a leaves OPEN-DECISIONS.md when it is filed.
- Q-c: the GitHub-hosted runner has 4 vCPUs; the generator may not reach 100 /s there. The script then prints "GENERATOR LIMIT" and stops the ramp, and the job still passes (grilling Q9, Q10). Is a grid that stops early enough for Done line 8? Draft answer: yes, the stop and the rate it stopped at are recorded in W6-2. Answer (design reviewer): yes. The Goal (line 11) says the job "never fails on the numbers", and the stop is a number: `../loadtest-5.2/loadtest.py:377-381` stops on a send rate under 95 %, over 1 % exhausted sockets or a loop lag over 1 s, and the laptop's own 100 /s row already met it (`levels.csv`, `fast,100`: `pct_client_socket_exhausted` 25.4). Done line 8, which demands "the rate grid's ten levels", must then accept a `GENERATOR LIMIT` line in their place.

## Review

REVISE · design-reviewer at 01ca519 · 2026-12-08

Holding: every `file:line` under Relies on says what it claims (`settings.py:27`, `:40`, `:43`; `client.py:38-57`; `own_system.py:12`, `:39`; `test_analyze_drift.py:56-65`; `Dockerfile`, one worker, `/app/runs`, uid 10001, port 8000); `tests/test_threat_model.py` fails on a workflow without an entry-point row (`real_workflows`, `without_a_row`); both fixture SHAs and `v2.34.2` at `6e83187b…` exist (`gh api`); the filled-copy check prints nothing. No DESIGN.md holds: `CLAUDE.md`'s authority order names five models in `docs/diagrams/` and ranks every other diagram, `threat-model.md` among them, at level 8, and no trust boundary moves. No INVARIANTS row holds: the job asserts nothing and gates nothing. R2: no line of `specifications.md` or `structure.md` names `tools/` or the requirement files, so none turns untrue. Docker's `--internal` reachability from the host was not re-run here; the job's own `Internal: true` abort and Done line 8 test it.

Must change for RATIFY:

- The grilling answers are not in this file, though line 16 says they are; Q2, Q4, Q9, Q10 and Q15 are cited as authority for the no-INVARIANTS call, the PR trigger, the early stop and the requests pin. Record Q1 to Q15, one line each (line 16; `git grep -n -i grill` finds nothing else).
- The threat-model edits are incomplete under R6 and the page's own "Keeping it true" line. Besides EP4.2, ED7 and T24's "where" cell: T24's EP column and its status row, which says "both requirements files are hash-locked" and will be three (`threat-model.md:290`, `:339`); T43, a fork PR running its own code, now also through `loadtest.yml` with Docker for up to 75 min (`:308`); the STRIDE element row "CI and the deploy, `ci.yml`" (`:253`), which must cover the new process or get a row of its own; ED2's "Actions runners for CI" (`:112`) and the TB7 subgraph (`:69-73`) if the job is drawn. List each in Coordination.
- S3 cannot do what it says. Two tester setups against one system: the second gets 409, "another test session is active" (`Source/GitHub_Connector/course.py:183-188`, one session for up to 720 s). And the pod suite clones `ParthGupta06/doc-tracker-fixtures` and `kaan-kanadasi/doc-tracker-model-fixtures` (`docs/contract/golden-outputs.json:2`, `model-golden-outputs.json:2`, read by `Source/Tester/pod_tests.py:27`, `:32`), which `job.sh` never publishes under `/remotes` (step 5/6 builds only `lt/…`), so its cases fail fast. Make S3 one tester run and publish both repositories under their contract names, or say S3 measures failing cases.
- The GENERATOR LIMIT stop has no owner. The original stops a ramp inside one call (`../loadtest-5.2/loadtest.py:377-381`); step 3/6 makes it one rate per call and keeps the stop, but step 5/6's loop does not read it. Say how `loadtest.py` reports the stop (an exit code or a line) and that `job.sh` ends the grid on it.
- Done line 10 fails on the script it checks: `-p ` matches `mkdir -p`, which step 5/6's `$WORK/remotes` build will almost surely use. Anchor it to `docker run`, e.g. `grep -n -E "docker (run|create).*( -p |--publish)" …`, and keep `railway|onrender` as a separate grep.
- Done line 8 is partly prose: "its log shows …" is no command. Give it one, e.g. `gh run view "$RUN" --log | grep -c …` per string, with the expected count, and accept a `GENERATOR LIMIT` line in place of the missing levels (Q-c).
- Done line 1 can pick the wrong run once two workflows run on one commit: add `--workflow ci.yml`. Done line 9 needs a trailing space after the SHA, so a pin with no comment fails it; use `pytest tests/test_supply_chain_pins.py -q`, which already checks every workflow (`tests/test_supply_chain_pins.py:27-30`).
- Steps 5/6 and 6/6 each have more than one check command. Join each into one (`&&`), with one expected output. Step 6/6's two commits need the exception at line 36 (Q-a).
- Step 2/6 claims a laptop row recomputed from `../loadtest-5.2/raw/` matches `levels.csv`, but its check has no such case and the raw files lie outside the repository. Commit a small slice with its expected p50 and p95 as a test case, or drop the claim.
- Step 1/6's `tests/loadtest/__init__.py` "if needed" is not a decided file. No folder under `tests/` has one, and with one the package `loadtest` would shadow `tools/loadtest/loadtest.py` on `sys.path`. Drop it.
- The Goal says locust runs `-u 40 -r 10` over S1 to S4; step 4/6 gives S4 `-u 60 -r 60`. Make them agree. Also name which fixture and commit each grid level uses: "with and without `/models`" matches `fixtures.git` at its two SHAs, but step 5/6 also builds `requests.git`.

Open questions: Q-a and Q-c answered above from `CLAUDE.md` R7 and `loadtest.py:377-381`; Q-b is the human's call, row E22-a in `docs/decisions/OPEN-DECISIONS.md`, added by this review under a new heading "Epic E22" at the end of the file.

REVISE · design-reviewer at 490ec6d · 2026-12-08

Holding: all eleven findings at `01ca519` are answered (`git diff 01ca519 490ec6d`): Q1 to Q15 recorded; every threat-model edit listed (`threat-model.md:69-73`, `:112`, `:117`, `:161`, `:253`, `:290`, `:308`, `:339` say what Coordination says); S3 is one pod-suite run plus an expected 409 (`course.py:183-188`, passed through by `Source/Tester/api.py:71-76`; `TARGET_URL` at `api.py:22` accepts `http://127.0.0.1:8000/system`) and both contract repositories are published; the stop exits 3 and `job.sh` reads it (original `../loadtest-5.2/loadtest.py:377-381`); Done 1 has `--workflow ci.yml`; Done 8 is a command; steps 5/6 and 6/6 have one command each; the laptop recompute claim and `__init__.py` are gone; Goal and step 4/6 agree on S4 and name each grid commit. Re-checked: `settings.py:27`, `:40`, `:43`; `client.py:38-57`; `own_system.py:12`, `:39`; `pod_tests.py:27`, `:32`; `golden-outputs.json:2`, `model-golden-outputs.json:2`; `test_analyze_drift.py:56-65`; `test_supply_chain_pins.py:27-30`; CI cron `17 6 * * 1` (`ci.yml:10`); `machine.json` names `Intel(R) Core(TM) Ultra 9 185H`; every model-golden `commit_id` and both grid SHAs are tagged on GitHub (`git ls-remote`, tags L-pre to L8), so a `--mirror` serves the pod suite; `v2.34.2` is `6e83187b…` (`gh api`); the card's "Behavior: not changed by this step" and data-flow text hold (`phase6-steps/live-2026-12-06/step-5.2.md:43-49`). The filled-copy check prints nothing. No DESIGN.md and no INVARIANTS row hold as the first review found. E22-a's open row does not by itself bar RATIFY: it has its row and blocks only step 5/6 and Done 3; no open-decision gate runs on this branch (`.claude/hooks/` holds only `step-trailer.py`; `open-decision-gate.py` exists only on the local branch `backup/local-work-2026-12-07`, `be26221`, and its `\bE22-` match on the Epic cell would not match the row's `E22` anyway).

Must change for RATIFY:

- Done 3 fails as planned. `git grep -n "E22" -- docs/decisions/OPEN-DECISIONS.md` also prints the section heading and its Detail line (`OPEN-DECISIONS.md:43`, `:45`), and step 6/6 and Coordination (line 64) remove only "row E22-a". Say the whole "Epic E22" section leaves with the row.
- One claim fails: Relies on (line 46) says both fixtures are "mirrored with `git clone --mirror` as Epic E20 does", but E20 mirrors only `ParthGupta06/doc-tracker-fixtures` and builds the model fixture with `scripts/model_fixture.py` (`docs/closed/E20-pod-suite-in-ci/EPIC.md:43`; `tests/tester/test_pod_suite_in_process.py:49`). Either build it with `scripts/model_fixture.py` as E20 does (run, not edited, so E21's ownership holds, and the goldens and fixture cannot drift apart), or drop "as Epic E20 does".
- Step 5/6's check writes to `"$TMP/lt"`; `TMP` is unset on Linux, where the step says `job.sh` runs, so the check builds under `/lt`. Use `D=$(mktemp -d)` and `"$D"`.
- Done 9 misses a published port on a continuation line (`docker run \` then `-p 8000:8000` on the next line), the form a long `docker run` in `job.sh` will likely take. Grep for the flag itself, e.g. `grep -n -E "(^|[[:space:]])(-p[[:space:]]+[0-9]|--publish|-P([[:space:]]|$))" …`, which `mkdir -p` does not match.

Open questions: Q-a and Q-c stay answered as at `01ca519`. Q-b is answered by the human in session; it keeps row E22-a in `docs/decisions/OPEN-DECISIONS.md` until the human files `RULED/E22-a-*.md`. No new row needed.

RATIFY · design-reviewer at 84afc9e · 2026-12-08

- All four findings at `490ec6d` are answered (`git diff 490ec6d 84afc9e`): Coordination (line 64) and step 6/6's Files say the whole "Epic E22" section of `OPEN-DECISIONS.md` (`:43-49`, heading, Detail line, table) leaves, so Done 3 prints nothing once E22-a is filed; "as Epic E20 does" is gone and the new claim holds: all ten model-golden `commit_id`s and both grid SHAs are tags L-pre to L8 on `kaan-kanadasi/doc-tracker-model-fixtures` (`git ls-remote --tags`; `docs/contract/model-golden-outputs.json`), so a `--mirror` serves them; step 5/6's check uses `D=$(mktemp -d)`; Done 9 greps the flag itself, which `mkdir -p` does not match and a continuation line does not escape.
- Fresh pass: the filled-copy check (`docs/templates/README.md:14`) prints nothing; every step names its files, one check with its done output and its trailer; Done 1 to 3 and 5 to 13 are commands with expected output, 4 is the human's acceptance; `threat-model.md:69-73`, `:112`, `:117`, `:161`, `:253`, `:290`, `:308`, `:339` say what Coordination says, unchanged since `da5f46e` (`git diff --stat da5f46e HEAD` touches only this file and `OPEN-DECISIONS.md`); no DESIGN.md needed, as both earlier reviews found (no level-6 model changes; `threat-model.md` ranks at level 8, `CLAUDE.md` authority order).
- Fixed in place: Q-a's answer cited "line 36" for the one-commit rule; the exception now sits at line 68, noted in the answer.
- Not a finding, carried forward: row E22-a stays open until the human files `RULED/E22-a-*.md` (R1); it blocks step 5/6 and Done 3 only, as the Epic says. Docker's `--internal` host reachability was not run here; the job's `Internal: true` abort and Done 8 test it.

Open questions: Q-a and Q-c answered (sources above); Q-b answered by the human in session, row E22-a until the ruling is filed. No new row needed.

