# E22: A local load test and a baseline, before changing anything

Status: draft · Owner: Kaan

W-row: W6-2 in `docs/state/WORK-ITEMS.md` (a new row, written in step 6/6; see "Shared docs" below) · Branch: `E22-load-test-baseline`

Phase 6 build order step 5.2 (card `#s5-2`). Settled with the human in a grilling session on 2026-12-08 (Q1 to Q15, all accepted as recommended).

## Goal

When this Epic closes, a new workflow, `.github/workflows/loadtest.yml`, runs on `workflow_dispatch`, weekly, and on a pull request that touches the load test. It builds the service image, starts it on a Docker network created with `--internal`, and serves it bare fixture copies from `/remotes` through `DRIFTER_REMOTE_BASE_URL=file:///remotes/`, so the container can make no outside call. From the runner it then runs the open-loop rate grid (`tools/loadtest/loadtest.py`: 1, 3, 5, 10 and 100 requests per second, with and without `/models`, 180 s per level, the first 90 s discarded, a fresh container per level) and then `locust --headless -u 40 -r 10 -t 2m` over scenarios S1 to S4, both aimed only at the container's address on the internal network. It prints p50 and p95 per route, the 500 rate and the peak memory from `docker stats` to the log and the job summary, and uploads the CSVs as an artifact; it writes nothing to the repository and never fails on the numbers. Row W6-2 holds two rows: the 2026-11-24 laptop baseline, from `../loadtest-5.2/levels.csv` and `machine.json`, marked as not directly comparable (other machine, no Docker, other fixture), and the job's own first run, which is the reference that step 5.3 compares against. No `/system` route, status or the pod contract changes: this Epic only measures. The later steps of group 5 (5.1, 5.3) need these numbers.

## Relies on

- Models: `docs/diagrams/threat-model.md` changes in step 6/6 (a new entry point row for `loadtest.yml`, the ED7 row and T24's "where" cell gain `actions/upload-artifact`; the job sits in TB7, the operator plane, beside `ci.yml`). It is a level-8 diagram, so no DESIGN.md: no boundary moves and nothing under `Source/` changes. `docs/diagrams/dependency.md` reads (the load test lives under `tools/` and `tests/loadtest/`, outside the module map and `.importlinter`; nothing under `Source/` is imported by it); `data-flow.md` reads (no data moves through a check that did not before; the card's data-flow model for 5.2 draws only the measuring flow around the service); `behavior.md` reads (no route gains, loses or changes a status; the card: "Behavior: not changed by this step"); `models-folder.md`, `model-seam.md`: not touched.
- Rulings: none filed is read or changed. The human's grilling answers of 2026-12-08 (Q1 to Q15) are recorded in this file, not as rulings.
- Invariants: none read or changed. The load job asserts no property of the code, only measures, and never gates a merge or a deploy, so it gets no INVARIANTS row and needs no planted red run (grilling Q2). The guard and the summarizer it relies on are covered by unit tests in the existing CI run.
- Code read, not changed: `Dockerfile` (one uvicorn worker, `DRIFTER_RUNS_DIR=/app/runs`, port 8000, runs as uid 10001); `Source/GitHub_Connector/settings.py:27`, `:40`, `:43` (defaults: `remote_base_url` `https://github.com/`, `analysis_deadline` 80, `max_concurrent` 2, the same values as the laptop run); `Source/Tester/client.py:39-57` (the tester's address guard applies only on Railway, so off Railway a tester run may target `http://127.0.0.1:8000/system` inside the container); `Source/Tester/own_system.py:12`, `:39` (that target is the tester's own system); `tests/connector/test_analyze_drift.py:56-65` (bare remotes with `uploadpack.allowFilter` and `uploadpack.allowAnySHA1InWant`, served through `DRIFTER_REMOTE_BASE_URL`); `tests/test_threat_model.py` (`real_workflows`, `test_every_real_entry_point_has_a_row`: a workflow file without a row under "Entry points" fails CI).
- Outside the repository, read, never changed or deleted: `../loadtest-5.2/` (`loadtest.py`, the open-loop script behind the card's chart; `seq.py`; `levels.csv`; `machine.json`; `raw/`). Step 3/6 commits an adapted copy.
- Docs read: Docker's `docker network create --internal` reference (containers on an internal network reach no other network; the host may reach any container IP directly unless the network is created with gateway mode `isolated`; read through Context7 on 2026-12-08), which is why the runner reaches the container by IP and no port is published (moby issue 36174); Locust's configuration docs (`--headless`, `-u`, `-r`, `-t`, `--host`, `--csv` writing `_stats.csv` with p50 and p95 per request name).
- Fixtures, pinned: `kaan-kanadasi/doc-tracker-model-fixtures` at `871c9b156d87040346ef667ace936bf72a6a9c1e` ("Python code, no /models yet") and `9f79b3abadd445010e876177ed42745079397d47` ("Commit /models as drifter init writes it"); `psf/requests` at `v2.34.2`, commit `6e83187b8feb273ed4c6cdab5efd8d54901dfab3`, with `/models` generated on the runner by `drifter init`.

### Coordination with Epic E21

E21 (steps 8.6 and 8.4) is being built at the same time. Until it merges, E22 edits none of the files E21 owns: `Source/drifter/check.py`, `Source/drifter/cli.py`, `Source/GitHub_Connector/api.py`, `Source/Frontend/model_drift.py`, `Source/Tester/pod_tests.py`, `scripts/model_fixture.py`, `tests/drifter/`, `tests/connector/test_golden.py`, `tests/tester/`, `tests/frontend/`, `docs/contract/**`, `GLOSSARY.md`, `.claude/agents/**`, `.github/workflows/ci.yml`. E22 needs none of them.

The shared docs, which both Epics touch, are edited only in step 6/6, after E21 has merged to `main` and this branch is rebased onto it. If E21 has not merged when steps 1/6 to 5/6 are committed, the work stops there and the human is told; step 6/6 starts only after the merge and the rebase. Intended edits:

- `docs/diagrams/threat-model.md`: a new row `EP4.2 | .github/workflows/loadtest.yml | Builds the image and load-tests it on an internal Docker network, manually, weekly and on a pull request that touches the load test | TL8, and any PR author | TB7 | .github/workflows/loadtest.yml`; ED7 names `actions/upload-artifact` with its pinned SHA; T24's "where" cell adds the new workflow's pins and `requirements-load.txt`. The "Keeping it true" line, the TB table and the threat rows otherwise unchanged.
- `docs/state/WORK-ITEMS.md`: a new row W6-2 (the laptop row and the job's first run, with the run id) and a Next action line.
- `docs/diagrams/dependency.md`, `data-flow.md`, `behavior.md`, `models-folder.md`, `model-seam.md`, `docs/invariants/INVARIANTS.md`, `docs/base/specifications.md`: no change intended (see Relies on). The design reviewer may challenge this.
- `docs/decisions/OPEN-DECISIONS.md`: no row intended. A row that R1 requires goes at the end of the table in this worktree only.

## Steps

One commit per step, made after the step's check passes. Steps 1/6 to 4/6 are built test first (red, then green).

### Step 1/6: Add the target guard

`tools/loadtest/target.py`, standard library only, with one function `check(host, allowed_net)` that both generators call before any request. It accepts a host only if it is a literal IPv4 or IPv6 address (no hostname, so no DNS lookup), the address lies inside `allowed_net`, and `allowed_net` is itself a private network that is not loopback or link-local. Everything else raises `TargetRefused` with the reason: `localhost`, `127.0.0.1`, `::1`, any name (among them `*.railway.app`, `*.up.railway.app`, `*.onrender.com`), a public address, an address outside `allowed_net`, and an `allowed_net` that is public or loopback. A `http://IP:PORT` URL is accepted in the same way, by its host. `tests/loadtest/conftest.py` puts `tools/loadtest` on `sys.path`.

- Files: `tools/loadtest/target.py` (new), `tests/loadtest/__init__.py` (new, empty, if needed to avoid a name clash), `tests/loadtest/conftest.py` (new), `tests/loadtest/test_target.py` (new)
- Check: `pytest tests/loadtest/test_target.py -q` → every test passed, none skipped; the cases include Railway, onrender, a public IP, localhost, `127.0.0.1`, a hostname, an address outside the net, a public `allowed_net`, and one accepted internal IP
- Trailer: `Step: 1/6`

### Step 2/6: Add the result summarizer

`tools/loadtest/summarize.py`, standard library only, run as `python summarize.py RESULTS_DIR`. It reads the rate grid's raw request and probe CSVs, locust's `*_stats.csv` per scenario and the `docker stats` samples (one line per second, memory in Docker's `MiB`/`GiB` format), and writes `summary.csv` with one row per level or scenario and route: requests, p50 and p95 in seconds, the 500 rate in percent, and the peak memory in MB of the container for that level or scenario. It also prints the same table as Markdown, for the log and `$GITHUB_STEP_SUMMARY`. Percentiles use the interpolation of the original script's `pct`, so a laptop row recomputed from `../loadtest-5.2/raw/` matches `levels.csv`.

- Files: `tools/loadtest/summarize.py` (new), `tests/loadtest/test_summarize.py` (new), `tests/loadtest/data/` (new, small CSV samples)
- Check: `pytest tests/loadtest/test_summarize.py -q` → every test passed; one case recomputes p50 and p95 of a known sample, one parses `1.234GiB / 15.6GiB` and `512MiB / 15.6GiB`, one counts a 500 rate
- Trailer: `Step: 2/6`

### Step 3/6: Commit the adapted open-loop script

`tools/loadtest/loadtest.py`, from `../loadtest-5.2/loadtest.py` (the original stays where it is). Changes: the host, port and `--allowed-net` come from arguments and pass `target.check` before the first request, or the script exits 2 with the reason; it no longer starts, monitors or kills a server, so psutil, `stay_awake`, the Windows socket codes and the battery check go (the job starts a fresh container per level and samples `docker stats`); it runs one rate per call; fixture names and SHAs come from arguments; the raw CSVs and the level row keep their columns, less the psutil ones, so `summarize.py` reads both. The "GENERATOR LIMIT" stop stays.

- Files: `tools/loadtest/loadtest.py` (new), `tests/loadtest/test_loadtest.py` (new)
- Check: `pytest tests/loadtest/test_loadtest.py -q` → every test passed; one case runs the script with `--host 8.8.8.8` and with `--host localhost` and sees exit 2 and no connection attempt (the socket layer patched to fail the test if called)
- Trailer: `Step: 3/6`

### Step 4/6: Add the locustfile and its hash-locked requirements

`tools/loadtest/locustfile.py` with one User class per scenario, picked on the command line: `S1` (40 users repeat one `/system/analyze` pair on the requests fixture), `S2` (40 users, each on its own bare copy, `lt/requests-01` to `-40`), `S3` (S1's users plus 2 that each make one tester setup and run against `http://127.0.0.1:8000/system`, the container's own system), `S4` (a burst of 60 checks, `-u 60 -r 60`, each user posting once), and `Sampler` (health and `GET /system/analysis/{id}` once a second, the id from one `/analyze` the job makes first, passed in `LOADTEST_ANALYSIS_ID`). A `test_start` listener calls `target.check(environment.host, LOADTEST_ALLOWED_NET)` and quits the run before any user starts if it is refused. `requirements-load.in` names locust; `requirements-load.txt` is locked from it with hashes by the `uv pip compile` line at its top, as `requirements.in` is.

- Files: `tools/loadtest/locustfile.py` (new), `requirements-load.in` (new), `requirements-load.txt` (new), `tests/loadtest/test_locustfile.py` (new; `pytest.importorskip("locust")`, so CI, which does not install locust, skips it)
- Check: in a venv with `pip install --require-hashes -r requirements-load.txt`, `pytest tests/loadtest/test_locustfile.py -q -rs` → every test passed, none skipped; one case fires `test_start` with host `https://example.up.railway.app` and sees the run quit with no request sent
- Trailer: `Step: 4/6`

### Step 5/6: Add the job script

`tools/loadtest/job.sh`, run by the workflow and on any Linux machine with Docker. In order: build the fixtures on the host (clone the two pinned repositories, commit `drifter init`'s `/models` into the requests copy, push each into a bare repo under `$WORK/remotes` with `uploadpack.allowFilter` and `uploadpack.allowAnySHA1InWant`, and the 40 copies for S2); build the image; create the network with `--internal` and abort unless `docker network inspect` reports `Internal: true`; for each grid level start a fresh container (no `-p`, `/remotes` mounted read-only, a tmpfs runs dir, `DRIFTER_REMOTE_BASE_URL=file:///remotes/`, no `RAILWAY_*` variable), read its IP, wait for health, sample `docker stats` once a second in the background, run `loadtest.py` for one rate, remove the container; then the locust scenarios the same way; then `summarize.py`. `--fixtures-only DIR` stops after the fixtures, so the fixture build can be checked without Docker.

- Files: `tools/loadtest/job.sh` (new)
- Check: `bash tools/loadtest/job.sh --fixtures-only "$TMP/lt"` → exits 0 and `ls "$TMP/lt/remotes/lt"` lists `fixtures.git`, `requests.git` and `requests-01.git` to `requests-40.git`; `git -C "$TMP/lt/remotes/lt/fixtures.git" config uploadpack.allowFilter` → `true`
- Trailer: `Step: 5/6`

### Step 6/6: Add the workflow and the shared-doc edits, then record the first run

Precondition: E21 has merged to `main`. The workflow file cannot land before its threat-model row without turning `tests/test_threat_model.py` red, and the threat model is a shared doc (see Coordination). Rebase this branch onto `origin/main`, re-run the checks of steps 1/6 to 5/6, then build this step. If E21 has not merged, stop and tell the human; do not rebase or merge around it.

`.github/workflows/loadtest.yml` (an ask file: the human sees the diff first): `on: workflow_dispatch`, `schedule` (weekly, at an hour other than CI's `17 6 * * 1`), and `pull_request` with `paths: [tools/loadtest/**, requirements-load.txt, .github/workflows/loadtest.yml]`; `permissions: contents: read`; `timeout-minutes: 75`; a `concurrency` group so two runs never overlap; `actions/checkout` and `actions/setup-python` at CI's SHAs and `actions/upload-artifact` pinned by commit SHA; a warning-only `pip-audit` over `requirements-load.txt`; `pip install -e .` for `drifter init`; `job.sh`; the summary to `$GITHUB_STEP_SUMMARY`; the CSVs as an artifact. In the same commit, the shared-doc edits listed under Coordination, with the W6-2 row holding the laptop baseline. Then the PR is opened (the human's OK first); its run is the job's first run, and its numbers and run id are added to W6-2 in a second commit with this step's trailer.

- Files: `.github/workflows/loadtest.yml` (new), `docs/diagrams/threat-model.md`, `docs/state/WORK-ITEMS.md`, this file
- Check: `pytest tests/test_threat_model.py -q` → every test passed; then, after the PR run, `gh run list --workflow loadtest.yml --branch E22-load-test-baseline --limit 1 --json conclusion --jq ".[0].conclusion"` → `success`
- Trailer: `Step: 6/6`

## Done criteria

Each line is a command and the output that means done. The auditor re-runs every line at HEAD.

Baseline, the same for every Epic:

1. CI green: `gh run list --commit $(git rev-parse HEAD) --limit 1 --json conclusion --jq ".[0].conclusion"` → `success`
2. Spec lines updated: `git diff --stat main...HEAD -- docs/base/specifications.md` → empty: the Epic changes no behavior of the service
3. No open row for this Epic: `git grep -n "E22" -- docs/decisions/OPEN-DECISIONS.md` → prints nothing
4. The human accepts. The one line that is the human's word and not a command: it comes after lines 1 to 3 and the Epic's own lines pass.

This Epic's own:

5. The unit tests pass: `pytest tests/loadtest -q -rs` → every test passed; only `test_locustfile.py` may skip, and only when locust is not installed
6. The locustfile's guard bites: in a venv with `requirements-load.txt` installed, `pytest tests/loadtest/test_locustfile.py -q -rs` → every test passed, none skipped
7. Every workflow is in the threat model: `pytest tests/test_threat_model.py -q` → every test passed
8. The job ran its grid and locust on the internal network and passed: `gh run list --workflow loadtest.yml --branch E22-load-test-baseline --limit 1 --json conclusion --jq ".[0].conclusion"` → `success`; its log shows `"Internal": true` (or `Internal: true`), the rate grid's ten levels and the four locust scenarios, and a Markdown table with p50, p95, the 500 rate and peak memory
9. Every action is pinned by SHA: `grep -E "uses: " .github/workflows/loadtest.yml | grep -v -E "@[0-9a-f]{40} " ` → prints nothing
10. No port is published and no outside target is named: `grep -n -E -- "-p |--publish|railway|onrender" .github/workflows/loadtest.yml tools/loadtest/job.sh` → prints nothing
11. The lock is hash-locked: `grep -c -- "--hash=sha256:" requirements-load.txt` → a number above 0, and `pip install --dry-run --require-hashes -r requirements-load.txt` → exits 0
12. CI's workflow and E21's files are untouched: `git diff --name-only origin/main...HEAD -- .github/workflows/ci.yml Source/ scripts/ tests/drifter tests/connector tests/tester tests/frontend docs/contract GLOSSARY.md .claude/agents` → prints nothing
13. W6-2 holds both rows: `git grep -n "W6-2" -- docs/state/WORK-ITEMS.md` → a row that cites the 2026-11-24 laptop baseline (`Intel(R) Core(TM) Ultra 9 185H`) and the run id of line 8's run

## Open questions

- Q-a: R7 says the PR is opened "when the last step is committed, before the audit". Here the job's first run comes from the PR's own `pull_request` trigger (grilling Q4, option a), so step 6/6 has two commits: the workflow and shared-doc edits, then, after the PR's run, the numbers in W6-2. Is a second commit on the open PR inside R7, or does it need the human's call? Draft answer: inside R7, because the PR is still opened after the last step's first commit and before the audit, and the auditor re-runs Done at the final HEAD.
- Q-b: the human accepted pinning requests to "the latest 2.32.x" (grilling Q15), on the drafter's belief that 2.32.x was the latest line. The latest release on 2026-12-08 is `v2.34.2` (`gh api repos/psf/requests/releases/latest`), and this draft pins it, because the point of the question was the latest release at a pinned SHA. Confirm with the human.
- Q-c: the GitHub-hosted runner has 4 vCPUs; the generator may not reach 100 /s there. The script then prints "GENERATOR LIMIT" and stops the ramp, and the job still passes (grilling Q9, Q10). Is a grid that stops early enough for Done line 8? Draft answer: yes, the stop and the rate it stopped at are recorded in W6-2.

## Review

