# Threat model

Question: who can attack this tool, through which entry point, what do they gain, and what stops them?

This page follows the four steps of OWASP's threat modeling process (community.owasp.org/Threat_Modeling_Process): scope, threats, countermeasures, assessment. It ranks at level 8 of the authority order in `CLAUDE.md`: `dependency.md` and `data-flow.md` outrank it, and where they disagree with this page, "Checked against the models" below says which side is wrong. The words trust level, entry point, exit point, asset, trust boundary, T-id and flood are defined in `GLOSSARY.md`.

Two pages hold the closer diagrams: `threat-model-hosted.md` for the hosted service, and `threat-model-cli.md` for the CLI and the Action.

Keeping it true: a change that adds an entry point or moves a trust boundary updates this page in the same change. `tests/test_threat_model.py` fails when a route, a `drifter` subcommand or a workflow has no row under "Entry points". A T-id is never reused.

## 1. Scope

### Header

| Field | Value |
|---|---|
| Commit modeled | `44a6e43` (`origin/main`, 2026-12-06), which holds Epic E16 (VOL-1, VOL-2): the scope, the diagrams and the first threat list. The rows under "The threats" and "Countermeasures" are edited with each change that touches them, so their statuses are those of `main`; they were last counted on 2026-12-10, at the tag `v1.2.2` (`5c34ac3`) |
| Owner | Kaan Kanadasi |
| Participants | Kaan Kanadasi; Claude (the writing session) |
| Reviewer | A fresh reviewer agent for the code citations and the cross-check; Kaan Kanadasi for every ruling |

### The tester and the course routes

The tester (EP2.1 to EP2.7) and the `/system/test` routes (EP1.7, EP1.8) exist for the course's cross-testing and are not part of the released tool: `pip install -e .` installs only the packages `drifter` and `models` (`pyproject.toml`, `packages`), so it does not install them.

Their threats (T08 to T15, T34, T36, T39) therefore apply to the hosted course service only. None is a release gate, and their fixes are planned after the tag. T10's second path, T34's `/models/view` half and T36's check routes enter outside this group and follow their own rows; T08, T09, T13 and T39 are accepted and have no fix. T16, T25 and T28 also touch the tester and follow their own rows.

They stay in the model because the routes are public, need no login, and share a process with the check routes (T10).

### Layer 0: the context

```mermaid
flowchart TB
    accTitle: Threat model, layer 0: the context and its trust boundaries
    accDescr: Six trust boundaries around one tool. TB1 is the internet with no login: any caller or web page, Team 16's tester and a visitor's browser reach the hosted service through Railway's edge proxy. TB2 is the Railway container, one uvicorn process running as uid 10001, holding the hosted routes, the drifter core, the result store and the log lines. TB4 is GitHub: the service clones the analysed repository, whose content an attacker controls, and the browser polls api.github.com. TB6 is third-party origins: the browser loads a script from cdn.jsdelivr.net and fonts from Google Fonts, and the tester calls any public system URL. TB5 is the adopter's runner or developer machine, where a PR author pushes to a checkout that the CLI reads and writes; the GitHub Action, drifter.yml, runs the CLI there with a read-only token. TB7 is the operator plane: a maintainer sets Railway and GitHub settings, and a push to main is deployed once CI is green; the load job tests the image on an internal Docker network on GitHub's runner.

    subgraph TB1["TB1: the internet, no login"]
        Caller(["Any caller or web page<br/>TL1"])
        T16(["Team 16's tester<br/>TL2"])
        Browser(["A visitor's browser<br/>console, models page, tester page"])
    end

    subgraph TB6["TB6: third-party origins"]
        CDN["cdn.jsdelivr.net<br/>Google Fonts"]
        Target["Any public system URL<br/>a tester target"]
    end

    subgraph TB4["TB4: GitHub"]
        Repo[("Analysed repository<br/>attacker-controlled, TL3")]
        REST["api.github.com REST"]
    end

    Edge["Railway's edge proxy"]

    subgraph TB2["TB2: the Railway container, one uvicorn process, uid 10001 (TL9)"]
        Hosted["Hosted routes<br/>/system, the console, /tester"]
        Core["drifter core<br/>parsers, glob, comparison, ownership"]
        Store[("Result store<br/>the volume")]
        Logs[("Log lines<br/>stdout")]
    end

    subgraph TB5["TB5: the adopter's runner or developer machine"]
        Author(["PR author<br/>TL4"])
        Checkout[("The adopter's checkout<br/>code, /models, history")]
        CLI["drifter CLI<br/>check, init, update, report"]
        Action["GitHub Action, drifter.yml<br/>read-only token, no secrets"]
    end

    subgraph TB7["TB7: the operator plane"]
        Op(["Maintainer<br/>TL8"])
        Settings["Railway and GitHub settings<br/>env, volume, tags, branch protection"]
        Main["A push to main<br/>deployed once CI is green"]
        Load["The load job, loadtest.yml<br/>the image on an internal network"]
    end

    Caller & T16 & Browser -- HTTP --> Edge --> Hosted
    Browser -- polls the head SHA --> REST
    Browser -- loads script and fonts --> CDN
    Hosted --> Core
    Hosted -- clones, fetches blobs --> Repo
    Hosted -- saves and reads runs --> Store
    Hosted -- writes --> Logs
    Hosted -- setup and test calls --> Target
    Author -- pushes --> Checkout
    CLI -- reads, and writes /models --> Checkout
    Action --> CLI
    Action -- reads, never writes --> Checkout
    Op --> Settings
    Op --> Main
    Op --> Load
    Settings -- env and volume --> Hosted
    Main -- a new image --> Hosted

```

A rounded box is a party, a cylinder is a store. TB3 is not used: the ids follow the planning page, and an id is never reused.

### Trust boundaries

| ID | Boundary | What crosses it |
|---|---|---|
| TB1 | The internet, with no login | Every HTTP request to the hosted service. No route asks who is calling. |
| TB2 | The Railway container: one uvicorn process as uid 10001 (`Dockerfile:12`, `:34`) | Everything a request makes the process do. The parsers run inside it with no isolation of their own, so they are an attack surface, not a boundary. |
| TB4 | GitHub | The bytes of an analysed repository, which its author controls, and the browser's calls to `api.github.com`. |
| TB5 | The adopter's runner or developer machine | A PR author's commits, which the CLI reads, and the files the CLI writes. |
| TB6 | Third-party origins | A script and fonts loaded by the browser, and the replies of a tester target. |
| TB7 | The operator plane | Railway and GitHub settings, and a push to `main` that becomes the running image. |

### External dependencies

| ID | Dependency | What the tool relies on it for | Seen in |
|---|---|---|---|
| ED1 | Railway | The edge proxy, the container runtime, the volume, env vars, log storage | `Dockerfile:34`, `Source/GitHub_Connector/settings.py:57-71` |
| ED2 | GitHub | git over HTTPS for clones; `api.github.com` from the browser; Actions runners for CI, the load test and the adopters' `drifter.yml` | `Source/GitHub_Connector/settings.py:27`, `Source/Frontend/index.html:377`, `.github/workflows/ci.yml`, `.github/workflows/loadtest.yml`, `.github/workflows/drifter.yml` |
| ED3 | The Docker base image and Debian packages | `python:3.12.16-slim-trixie`, pinned by the digest of its multi-platform index, plus `git` and `ca-certificates` from apt, unpinned | `Dockerfile:4-9` |
| ED4 | PyPI | `requirements.txt`, hash-locked in the image; `requirements-cli.txt`, hash-locked for the Action; `pyproject.toml` leaves `jsonschema` unpinned for `pip install -e .` | `Dockerfile:24`, `.github/workflows/drifter.yml:69`, `pyproject.toml` |
| ED5 | cdn.jsdelivr.net | mermaid 11.4.1, loaded by the models page | `Source/Frontend/model_viewer.py:63` |
| ED6 | Google Fonts | The fonts of the tester page | `Source/Tester/page.html:8-10` |
| ED7 | Third-party Actions | `actions/checkout` v7.0.1, `actions/setup-python` v7.1.0, `actions/upload-artifact` v7.0.2 and `actions/download-artifact` v8.0.2, pinned by commit SHA | `.github/workflows/ci.yml:21-23`, `:86-89`, `.github/workflows/loadtest.yml:32-34`, `:56`, `.github/workflows/drifter.yml:38`, `:47`, `:62`, `:98`, `.github/workflows/cross-os.yml:29`, `:33` |

### Trust levels

| ID | Who | Note |
|---|---|---|
| TL1 | Anonymous internet caller | Includes any web page that drives a visitor's browser. No route asks for a login. |
| TL2 | Team 16's tester | Has the same rights as TL1: the service cannot tell them apart. |
| TL3 | Author of an analysed repository | Anyone who can push to a public GitHub repository; controls every byte the check reads. |
| TL4 | PR author in an adopter's repository | May push commits; owns nothing under the rules. |
| TL5 | Owner or rules admin in an adopter's repository | Named in `ownership.json` at the base. |
| TL6 | Adopter's workflow | The runner and its `GITHUB_TOKEN`, which `drifter.yml` holds to `contents: read`. Its entry points are EP6.1 and EP6.2. |
| TL7 | Developer running the CLI | On their own machine, with their own file rights. |
| TL8 | Maintainer | Holds this repository's GitHub settings and the Railway project. |
| TL9 | Container process, uid 10001 | What every hosted request runs as, the parsers included (`Dockerfile:12`, `:34`). |

### Entry points

"In the code" names each entry point exactly as the code does: a route as its method and path, a subcommand as `drifter NAME`, a workflow as its file. It is the only column `tests/test_threat_model.py` reads. A row with "—" there has no such name and is not checked by the test.

| ID | In the code | What it is | Admits | Crosses | Where |
|---|---|---|---|---|---|
| EP1.1 | `POST /system/analyze` | Runs one check on a clone and saves the run | TL1, TL2 | TB1 | `Source/GitHub_Connector/api.py:106` |
| EP1.2 | `POST /system/generate` | Returns the four `/models` files for a commit | TL1, TL2 | TB1 | `Source/GitHub_Connector/api.py:112` |
| EP1.3 | `GET /system/analysis/{analysis_id:path}` | Serves a saved run | TL1, TL2 | TB1 | `Source/GitHub_Connector/api.py:118` |
| EP1.4 | `GET /system/health` | Answers the warm-up call | TL1, TL2 | TB1 | `Source/GitHub_Connector/api.py:145` |
| EP1.5 | `GET /system` | Lists the routes | TL1 | TB1 | `Source/GitHub_Connector/api.py:129` |
| EP1.6 | `GET /system/openapi.json` | The OpenAPI document, registered by FastAPI | TL1 | TB1 | `Source/GitHub_Connector/api.py:55` |
| EP1.7 | `POST /system/test/setup` | Opens the one course session | TL1, TL2 | TB1 | `Source/GitHub_Connector/course.py:205` |
| EP1.8 | `GET /system/test/report` | Reports a session's coverage and frees the system | TL1, TL2 | TB1 | `Source/GitHub_Connector/course.py:214` |
| EP1.9 | `GET /` | The console page | TL1 | TB1 | `Source/GitHub_Connector/api.py:158` |
| EP1.10 | `GET /app.css` | The shared stylesheet | TL1 | TB1 | `Source/GitHub_Connector/api.py:164` |
| EP1.11 | `GET /models/view` | Draws one commit's models as a page, on a clone | TL1 | TB1 | `Source/GitHub_Connector/api.py:170` |
| EP2.1 | `POST /tester/test/setup` | Takes a tester seat and calls the target's setup | TL1 | TB1 | `Source/Tester/api.py:51` |
| EP2.2 | `POST /tester/test/run` | Runs the pod tests against the target | TL1 | TB1 | `Source/Tester/api.py:112` |
| EP2.3 | `GET /tester/test/report` | Returns a session's stored report | TL1 | TB1 | `Source/Tester/api.py:137` |
| EP2.4 | `GET /tester/progress` | Returns the results decided so far | TL1 | TB1 | `Source/Tester/api.py:152` |
| EP2.5 | `GET /tester` | The tester page | TL1 | TB1 | `Source/Tester/api.py:163` |
| EP2.6 | `GET /tester/catalog` | Lists the tests and the preset targets | TL1 | TB1 | `Source/Tester/api.py:169` |
| EP2.7 | `POST /tester/unit/{group}` | Runs one pytest group in a subprocess | TL1 | TB1 | `Source/Tester/api.py:179` |
| EP3.1 | `drifter check` | Checks a commit of a local checkout | TL7; TL6 through `drifter.yml` | TB5 | `Source/drifter/cli.py:46` |
| EP3.2 | `drifter init` | Writes the four `/models` files and the CODEOWNERS line | TL7 | TB5 | `Source/drifter/cli.py:50` |
| EP3.3 | `drifter update` | Rewrites `structural.json` and `behavioral.json` | TL7 | TB5 | `Source/drifter/cli.py:59` |
| EP3.4 | `drifter report` | Turns a saved answer into annotations and a job summary | TL7; TL6 through `drifter.yml` | TB5 | `Source/drifter/cli.py:67` |
| EP4.1 | `.github/workflows/ci.yml` | Runs pip-audit, pytest, ruff and the import check on every pull request and every push, and weekly on `main`; calls `drifter.yml` on the public fixture as its self-test | TL8, and any PR author | TB7 | `.github/workflows/ci.yml:5-10` |
| EP4.2 | `.github/workflows/loadtest.yml` | Builds the image and load-tests it on an internal Docker network, manually, weekly and on a pull request that touches the load test | TL8, and any PR author | TB7 | `.github/workflows/loadtest.yml` |
| EP4.3 | `.github/workflows/cross-os.yml` | Runs pytest on Windows and macOS on every pull request, every push to a branch other than `main`, weekly and on demand; does not gate Railway's deploy | TL8, and any PR author | TB7 | `.github/workflows/cross-os.yml:6-14` |
| EP5.1 | — | Repository content the check reads: source files, the four `/models` files, commit metadata | TL3, TL4 | TB4, TB5 | `Source/GitHub_Connector/fetch.py:266-277`, `Source/drifter/check.py:641` |
| EP5.2 | — | Replies from a tester target URL | TL1: anyone can host one | TB6 | `Source/Tester/client.py:84-99` |
| EP5.3 | — | `message` events posted to the console window | TL1: any window | TB1 | `Source/Frontend/index.html:874` |
| EP5.4 | — | Environment variables and Railway settings | TL8 | TB7 | `Source/GitHub_Connector/settings.py:18-70`, `Source/GitHub_Connector/fetch.py:160-166` |
| EP5.6 | — | A push to `main`, which Railway deploys once CI is green | TL8, and any PR author once their PR is merged | TB7 | `CLAUDE.md` R3; `.github/workflows/ci.yml:5-7` |
| EP5.5 | — | `Frontend/ui.py`, the local console proxy on 127.0.0.1 | TL7 | TB5 | `Source/Frontend/ui.py:52-54` |
| EP6.1 | `.github/workflows/drifter.yml` | The reusable workflow an adopter calls with one `uses:` line: checks out the caller and drifter at `job.workflow_sha`, installs hash-locked, runs `drifter check` and `drifter report`, uploads the answer file. Read-only token, no secrets, no cache | TL6 | TB5 | `.github/workflows/drifter.yml:8-30` |
| EP6.2 | `python -m drifter.action` | Picks the base and the head from the GitHub event and the `ref` and `base` inputs; run only by `drifter.yml` | TL6 | TB5 | `Source/drifter/action.py:22` |

### Exit points

| ID | Exit point | Where |
|---|---|---|
| XP1 | HTTP responses: results, error bodies, the HTML pages | `Source/GitHub_Connector/api.py:66-74`, `:244` |
| XP2 | Outbound git to GitHub | `Source/GitHub_Connector/fetch.py:284-288` |
| XP3 | Outbound tester calls to a target URL | `Source/Tester/client.py:84-88` |
| XP4 | Run files in the result store | `Source/GitHub_Connector/runs.py:41-42` |
| XP5 | Log lines on stdout | `Source/Tester/client.py:122`; uvicorn's access log |
| XP6 | The pytest subprocess and its returned output | `Source/Tester/unit_tests.py:32-37` |
| XP7 | The CLI's stdout and exit code | `Source/drifter/cli.py:192-195`, `:104` |
| XP8 | The CLI's writes: the `/models` files and CODEOWNERS | `Source/drifter/cli.py:189`, `:161` |
| XP9 | The reporter's output: workflow commands and the job summary | `Source/drifter/report.py:59-66` |
| XP10 | The browser's calls to GitHub REST, the CDN and Google Fonts, and `postMessage` to the parent window | `Source/Frontend/index.html:377`, `Source/Frontend/model_viewer.py:63`, `:236` |

### Assets

| ID | Asset | Who wants it |
|---|---|---|
| A1 | The verdict: a true `aligned` and a complete list of differences and violations | TL4, to pass a change unseen |
| A2 | The rules in `/models`: `ownership.json` and `scope.json` | TL4 |
| A3 | The hosted service's capacity: 2 check slots, the thread pool, CPU, memory, temp disk | TL1, TL3 |
| A4 | Saved runs in the result store | TL1 |
| A5 | Sessions: the one course session, the 50 tester seats | TL1 |
| A6 | Secrets: none baked in today; Railway env vars, and later an adopter's `GITHUB_TOKEN` | TL1, TL3, TL4 |
| A7 | The developer's or runner's working tree | TL3, TL4 |
| A8 | The supply chain: the image, the lock file, the Actions, the release | anyone upstream |
| A9 | The operator plane: Railway and GitHub settings, tags, branch protection | TL1, TL4 |
| A10 | The record of who asked for what | any attacker, to deny it |
| A11 | A visitor's browser on our origin | TL1, TL3 |
| A12 | The container's network position | TL1 |

### Open assumptions

| ID | Assumption | Status | Decides |
|---|---|---|---|
| OA1 | Railway's memory limit for the container | checked: 8 GB per replica, which is the plan's limit; the service sets no lower one (the service's Settings, Replica Limits, read 2026-12-10) | T04's rank |
| OA2 | Whether Railway's edge sets an `X-Forwarded-For` the service can trust | open | T07's per-client cap |
| OA3 | Railway's edge body-size cap | open | T36 |
| OA4 | Whether env vars beyond the `RAILWAY_*` and `DRIFTER_*` ones are set | open | T16 |
| OA5 | The repository's visibility | checked: public (Kaan Kanadasi, on GitHub, 2026-12-06) | T16, T24 |
| OA6 | The size of the Railway volume that holds the result store | checked: 500 MB, of which 52 MB was used (`railway volume list`, read 2026-12-09); the plan allows up to 5 GB | T35: how fast it bites, and the threshold of D7.8's storage alert |

### Checked against the models

Every box and flow of the three threat diagrams, against `dependency.md` and `data-flow.md`. "Gap in the models" means the models do not draw the part; neither model is a deployment view, so most gaps are by their question, not an error.

| Part or flow here | In the models | Verdict |
|---|---|---|
| Hosted routes | `dependency.md`: "Hosted /system", and layer 1 `GitHub_Connector.api` and `Tester` | matches; the model's box names 4 routes and the text adds the console and the pages, so it is coarser, not wrong |
| drifter core | `dependency.md`: "The system behind the entry points"; `data-flow.md`: `drifter.check` | matches |
| Result store | `dependency.md`: "Result store", "hosted only, durable"; `data-flow.md`: "Result store", "one file per run, hosted only" | matches |
| Analysed repository, and the clone | `dependency.md`: "Analysed repository", and "GitHub clone for hosted"; `data-flow.md`: "Git reader: fresh clone from GitHub" | matches |
| drifter CLI and the adopter's checkout | `dependency.md`: "drifter CLI"; `data-flow.md`: "Git reader: local checkout" | matches |
| GitHub Action and its base step | `dependency.md`: the boxes "GitHub Action, drifter.yml" and "Base step, drifter.action"; `data-flow.md`: the same two in the CLI way in | matches |
| Team 16's tester, any caller | `dependency.md`: "Tester, ours or Team 16's" | matches; the model has no anonymous caller because it asks who is meant to call, not who can |
| Tester target, and the tester's outbound calls | `dependency.md` layer 1: `Tester`, "its HTTP client" | matches the module map; no model draws the flow |
| Railway's edge proxy, the container, uid 10001 | not drawn | gap in the models |
| Log lines | not drawn | gap in the models |
| The browser, cdn.jsdelivr.net, Google Fonts, api.github.com from the browser | `dependency.md` names `Frontend` as "the pages" only | gap in the models |
| The operator plane and a push to `main` | not drawn; `CLAUDE.md` R3 states the deploy rule | gap in the models |

## 2. Threats

Filled in round by round, one trust boundary at a time. A threat enters only with the human's ruling on it. The ids run from T01 to T43 without T42: T42 was proposed in round 5 and not recorded, and its number is not reused. The ids D7.1 to D7.8 are decision ids of the Phase 6 build order page. D7.1, D7.2, D7.4, D7.5 and D7.8 are filed in `docs/decisions/RULED/`, and only D7.3 is open, as row D7.3 of `docs/decisions/OPEN-DECISIONS.md`. TM-1, TM-2 and TM-3, filed there too, are the rulings for the accepted risks T09, T26 and T43. "Where" is the code the threat lives in; "Model part" is the part or flow of `dependency.md` or `data-flow.md` it attaches to. Paths are under `Source/`.

### STRIDE per element

Each element of the three diagrams, with the STRIDE letters that apply to its type: S and R for an external entity, all six for a process, T, R, I and D for a store, T, I and D for a flow. A letter has a T-id, or one line saying why it has none.

| Element or flow | Type | Letters with a T-id | Letters with none, and why |
|---|---|---|---|
| Any caller or web page | external entity | S: T13. R: T13, T29 | — |
| PR author or repository owner | external entity | S: T01 | R: git keeps each commit with its author; a forged author is T01 |
| Analysed repository | external entity | S: T38 | R: a check names its commit by SHA, which fixes the content |
| Hosted routes, `GitHub_Connector.api` | process | T: T27, T28, T34. R: T29. I: T15, T28, T39. D: T07, T10, T34, T36 | S: no route takes an identity. E: no privileged route exists |
| `analysis` and `fetch`, the hosted check | process | T: T30. R: T29. I: T16, T30. D: T04, T06, T07. E: T19 | S: it takes no identity; the clone URL is built from a validated name |
| The drifter core: parsers, glob, comparison, ownership | process | S: T01, T38. T: T02, T03, T33, T38, T41. D: T05, T31. E: T02 | R: the core keeps no record; the hosted record is T29. I: it reads only the repository it is given and returns only what differs in it |
| Tester and its client | process | S: T13. T: T34. R: T13. I: T11, T15. D: T10, T12. E: T11 | — |
| pytest subprocess | process | I: T15, T16. D: T14 | S, T, R, E: the caller chooses only a group name, and the subprocess runs the image's own tests as the service's own user |
| CLI | process | T: T20, T33. R: T32. D: T05, T31, T32 | S: it runs as the developer and takes no identity. I: it prints only what it read from the developer's own checkout. E: it runs with the developer's own rights; a write outside the checkout through a link is T20, refused since 7.5 |
| Reporter | process | T: T21 | S, R, I, D, E: it reads one saved answer and prints; it holds no identity, record, secret or privilege |
| The Action, `drifter.yml` | process | S: T01. T: T23, T33, T40. I: T22, T37. E: T22, T40 | R: each run leaves its job log and the answer artifact; D: the job stops after 10 minutes (`timeout-minutes`), and a hang costs only the adopter's own runner |
| CI, the load test and the deploy: `ci.yml`, `loadtest.yml` and a push to `main` | process | T: T24. E: T43 | S, R, I, D: the human judges the path to `main` secure enough, by R3 and R4; T42 was proposed for it and not recorded |
| Result store | store | T: T17, T18. R: T29. I: T18. D: T35 | — |
| Log lines | store | R: T29. I: T15, T16 | T: only Railway access can edit them. D: they go to stdout, and their storage is Railway's |
| Sessions | store | I: T39. D: T08, T09, T39 | T: a session holds only an id and a time, both set by setup. R: T29 covers the missing record of callers |
| The rules in `/models` | store | T: T02, T03, T41 | R: git keeps each change with its author. I: the files are public in the repository. D: a broken file gives no verdict, never a wrong one (OWN-1) |
| Repository to clone | flow | D: T04, T06 | T: git checks each object against its hash, and the commit is named by SHA. I: public repositories only |
| Tester to target | flow | I: T11. D: T12 | T: the tester sends fixed bodies and treats each reply as the target's own, untrusted answer |
| Browser to CDN, Google Fonts and GitHub REST | flow | T: T25 | I: the pages hold no secret. D: a missing file leaves a diagram undrawn or a font replaced |
| Console and a framing or framed window | flow | T: T26 | I: the message carries four integers and no secret. D: the listener reads two of them and redraws |

### The threats

| T-id | Threat | STRIDE | Enters | Where | Model part |
|---|---|---|---|---|---|
| T01 | Anyone sets `user.email` to an owner's address, and the ownership check accepts the commit | S | EP5.1, through EP3.1, EP1.1 | `drifter/check.py:284`, `author = commit.author_email.lower()`, in `check_ownership`; `:628-631`, `_record`, which takes the email from the commit | `data-flow.md`: the box "Ownership check, each non-merge commit against the rules", and the flow "ownership.json at the base" |
| T02 | Self-grant: a non-owner adds themselves to `ownership.json` and edits the owned file in the same push | T, E | EP5.1, through EP3.1, EP1.1 | `drifter/check.py:375-384`, `_base_models`, which reads the rules at the base; `:296-311`, `check_rules`, which judges the grant itself | `data-flow.md`: the box "Ownership check, each non-merge commit against the rules", and the flow "ownership.json at the base" |
| T03 | Loosen `scope.json` in the push that drifts. Before 8.4 and 8.6, raising `volatility`: since VOL-1 the tolerance no longer turns `aligned`, which stays false; it decides `within_tolerance` and the exit code of `drifter check`, both then read from the head's `scope.json`, so the push exited 0. Lowering `verbosity` and regenerating the models at the lower level, or narrowing `include` for drift in a new file: the worse cases, because the differences themselves were hidden and `aligned` itself turned true. Run before 8.4 and 8.6: a narrowed `include` with a new file answered `aligned` true; a lowered `verbosity` in `scope.json` alone answered false, and true once `drifter update --verbosity 1` had regenerated the models. Since 8.4 and 8.6 (Epic E21) `scope.json` is judged from the base as well, per key | T | EP5.1, through EP3.1, EP1.1 | `drifter/check.py:84`, `BASE_FILES`, which now reads `scope.json` at the base; `:166`, `within_tolerance`, with the stricter volatility of base and head; `:400`, `read_sources`, which takes the union of both scopes when they differ; `:212`, `model_differences`, and `:413`, `_base_structural`, which compare a lowered level at the base's level too | `data-flow.md`: the row `answer`, "the stricter volatility of `scope.json` at the base and at the head" |
| T04 | Memory: every in-scope blob was downloaded and held in memory before any size was judged; a 99 MB file of zeros costs about 100 KB to push, and a few of them got the container killed. Path 1, the check, until E26 (step 7.11); path 2, `/models/view`, read the same way with no size limit at all, until E25 (step 7.17). A blob over the limit is still downloaded into the clone on disk, only never read into memory | D | EP5.1, through EP1.1, EP1.2, EP1.11 | Path 1, closed: `drifter/check.py:484-505`, `_read_files`, sizes every in-scope file with the reader's `sizes` (`GitHub_Connector/fetch.py:89-126`, `Comparison.sizes`, on the hosted way; `drifter/check.py:613-623`, `LocalReader.sizes`, on the CLI) and reads with `Comparison.read` (`fetch.py:128-150`) only the files before the first one over the limit; shown by `tests/drift/test_drift.py`: `test_no_blob_over_the_limit_reaches_cat_file_batch`, `test_three_50_mb_files_stay_bounded_in_memory`. Path 2, closed: `Frontend/model_drift.py:61-69`, `_read`, sizes every file with `GitHub_Connector/fetch.py:89-126`, `Comparison.sizes` (`git cat-file --batch-check`), before any read; the blobs are still downloaded | `data-flow.md`: "Read and parse every in-scope file, at most 1 MB", and its paragraph on `/models/view`, which "applies the check's 1 MB limit" |
| T05 | Deep nesting raises `RecursionError`, which nothing catches: the hosted check answers 500 instead of a no-verdict code, and the CLI exits 1, the drift code, with a traceback. Measured on Python 3.13: a 3 KB line of `-` signs | D | EP5.1, through EP1.1, EP1.2, EP1.11, EP3.1, EP3.2, EP3.3 | `models/common.py:39-47`, `parse_files`, which catches `SyntaxError` and `ValueError` only; `drifter/cli.py:84-104`, `_command`, which catches `DriftError` only, for check, init and update, and since 7.8 (W7-8, CLI-1) `main`, `:73-81`, which turns any other error into one line and exit 2; `Frontend/model_drift.py:94-98`, `snapshot`, which catches `ParseFailed` and `UnicodeDecodeError` only; `GitHub_Connector/api.py:77-82`, `_crash` | `data-flow.md`: "Read and parse", with the no-verdict code `PARSE_FAILED` |
| T06 | A huge history fills the temp disk and holds a check slot while it is cloned | D | EP5.1, through EP1.1, EP1.2, EP1.11 | `GitHub_Connector/fetch.py:282-288`, `_clone`; `GitHub_Connector/settings.py:39-40`, the two time limits | `data-flow.md`: "Git reader: fresh clone from GitHub, commits and folder listings, no file contents" |
| T07 | Slot hogging, a flood on the 2 check slots: any caller keeps both busy with slow repositories, and every other check waits out its 80 s deadline and answers 500 `ANALYSIS_FAILED` | D | EP1.1, EP1.2, EP1.11 | `GitHub_Connector/analysis.py:70-82`, `slot_until`; `GitHub_Connector/settings.py:43`, `max_concurrent` | `data-flow.md`: the hosted way in, premise "`analyze` takes its deadline at arrival, validates, waits for a slot" |
| T08 | Anyone holds the single course session for 720 s by opening it and never reading its report | D | EP1.7 | `GitHub_Connector/course.py:168-180`, `Sessions.open`; `:31`, `RELEASE_AFTER` | `dependency.md` layer 2: `GitHub_Connector.course` |
| T09 | Setup-then-report loops grow `course.py`'s `_opened` and `_frozen` maps by one entry per session, without end, until a restart | D | EP1.7, EP1.8 | `GitHub_Connector/course.py:161-162`, the two maps; `:177-178`, where `Sessions.open` adds to them | `dependency.md` layer 2: `GitHub_Connector.course`, "sessions" |
| T10 | The 40-thread pool fills and every sync route stalls: a flood on the thread pool. Path 1: 40 tester setups or runs aimed at a slow target, each holding a thread for up to 90 s. Path 2: 40 analyze calls waiting for a slot, each holding a thread for up to 80 s | D | EP2.1, EP2.2; EP1.1, EP1.2, EP1.11 | Path 1: `Tester/api.py:64-65`, `test_setup`, and `:127`, `test_run`; `Tester/client.py:16`, `CALL_TIMEOUT`; `Tester/api.py:32`, `MAX_SESSIONS`. Path 2: `GitHub_Connector/analysis.py:74`, `slot_until` | `dependency.md` layer 1: `Tester`, and `GitHub_Connector.api`; no model draws the thread pool |
| T11 | SSRF by DNS rebinding in the tester client: the attacker's DNS answers the guard's lookup with a public address and the connection's lookup with a private one, so the tester's calls go inside Railway's network and the reply text comes back in the tester's report | I, E | EP2.1, EP2.2 | `Tester/client.py:45-64`, `check_target`, which resolves the host once; `:81`, `OPENER.open`, which resolves it again | `dependency.md` layer 1: `Tester`, "its routes, its HTTP client and its tests" |
| T12 | A hostile target streams a huge reply, which is read whole into memory | D | EP5.2 | `Tester/client.py:89`, which read the reply with `resp.read()` and no size limit until 2026-12-10; now `_read`, `:112-117`, under `MAX_REPLY_BYTES`, `:18` | `dependency.md` layer 1: `Tester`, "its routes, its HTTP client and its tests" |
| T13 | Our tester sends POSTs to any public URL on request, from our address | S, R | EP2.1, EP2.2 | `Tester/api.py:64-65`, `test_setup`; `Tester/client.py:77-88`, `call` | `dependency.md` layer 1: `Tester`, "its routes, its HTTP client and its tests" |
| T14 | Back-to-back `POST /tester/unit/{group}` calls keep one CPU busy with a pytest subprocess for as long as the caller keeps asking | D | EP2.7 | `Tester/api.py:179-189`, `unit`; `Tester/unit_tests.py:26-37`, `run_group`; `:23`, `TIMEOUT` | none: the pytest subprocess is a gap in the models; `dependency.md` layer 1 names `Tester`, "its tests" |
| T15 | Tester errors return internal text: the exception's type and message from a run that aborted, and the last 300 characters of pytest's stderr | I | EP2.2, EP2.7 | `Tester/api.py:130-132`, `test_run`; `Tester/unit_tests.py:44-45`, `run_group` | `dependency.md` layer 1: `Tester` |
| T16 | A future credential in the environment leaks through git, pytest's stderr or the logs: git and the pytest subprocess inherit every variable, and pytest's stderr tail is returned to the caller (T15) | I | EP5.4 | `GitHub_Connector/fetch.py:160-161`, `self.env = {**os.environ, ...}`; `Tester/unit_tests.py:36`, `env={**os.environ, ...}` | `dependency.md`: the box "Git readers", whose last line is "the only parts that run git"; no model draws the pytest subprocess |
| T17 | A run file is overwritten or edited after it was saved, so a later GET serves a changed result | T | EP1.1; EP5.4 for an operator | `GitHub_Connector/runs.py:32-44`, `save`, which refuses an id that exists at `:37-38`; ids come from `GitHub_Connector/analysis.py:124` | `data-flow.md`: "Result store", premise "A run is saved once, as one file named by its id" |
| T18 | Path traversal through the analysis id: `GET /system/analysis/{analysis_id:path}` takes slashes, so a crafted id could name a file outside the store | T, I | EP1.3 | `GitHub_Connector/api.py:118-121`, `get_analysis`; `GitHub_Connector/runs.py:14`, `ANALYSIS_ID`, checked in `load` at `:49` | `data-flow.md`: "GET /system/analysis/id serves them again" |
| T19 | Repository content makes git run a command, through a hook, a filter or a config value | E | EP5.1 | `GitHub_Connector/fetch.py:170-173`, `_Git.run`, and `:282-288`, `_clone`, with no checkout; `drifter/check.py:641`, the local reader's git call | `dependency.md`: the box "Git readers", whose last line is "the only parts that run git" |
| T20 | `drifter update` or `drifter init --force` writes through a symlink: a repository commits `models`, one of its files or a CODEOWNERS path as a link, and the write lands wherever it points | T | EP3.2, EP3.3 | `drifter/cli.py:185-189`, `_write`; `:150-166`, `_own_models`; `:169-172`, `_models_folder`; each follows links. Since 7.5, `:175-182`, `_refuse_links`, called first by `_init` (`:129`) and by update (`:91`), refuses a link before any of them runs | `data-flow.md`: the writer rows `drifter init` and `drifter update` |
| T21 | A file name or a message forges workflow commands in the reporter's output, by ending the line and starting a command of its own | T | EP5.1, through EP3.4 | `drifter/report.py:214-222`, `_command`, which escapes `%`, CR and LF, and `:` and `,` in a property | `data-flow.md`: the row `answer`, "saved to a file, the input of `drifter report`" |
| T22 | `drifter.yml` misused: called from `pull_request_target`, an input pasted into a shell line, or a token that checkout leaves on disk for later steps | E, I | EP6.1 | `.github/workflows/drifter.yml`: only `workflow_call`, `permissions: contents: read`, no secrets, `persist-credentials: false` on both checkouts, and every event value reaches a shell through `env:`. A caller on `pull_request_target` still gets a read-only token, and nothing from the checkout is run | `dependency.md`: the box "GitHub Action, drifter.yml" |
| T23 | The Action resolves `jsonschema` and its dependencies unpinned at every run, so a compromised or broken release reaches every adopter at once | T | EP6.1; ED: PyPI | `.github/workflows/drifter.yml:69-70`: `requirements-cli.txt`, every package hash-locked, installed with `--require-hashes`, then drifter itself with `--no-deps --no-build-isolation`; `pyproject.toml:11` still leaves `jsonschema` unpinned for `pip install -e .` on a developer's machine | no model draws packaging |
| T24 | A moved action tag, a re-pushed image tag or a dependency with a known CVE | T | EP4.1, EP4.2; ED: GitHub Actions, Docker Hub, PyPI | `.github/workflows/ci.yml:21`, `actions/checkout`, and `:23`, `actions/setup-python`, each pinned by commit SHA, as are the same two and `actions/upload-artifact` in `.github/workflows/loadtest.yml:32-34`, `:56`; `requirements-load.txt`, hash-locked and installed with `--require-hashes` on the runner only (`loadtest.yml:39`), audited warning-only (`:42-48`); `Dockerfile:4`, the base image pinned by the digest of its index; `.github/workflows/ci.yml:28-54`, the `pip-audit` step over three requirements files; `Dockerfile:7-9`, the apt packages, unpinned and not audited | no model draws the supply chain |
| T25 | A compromised file on a third-party origin runs script on our origin. Second where: the tester page loads a stylesheet from Google Fonts, which can restyle the page but cannot run script | T | XP10 | `Frontend/model_viewer.py:63`, `MERMAID`, a module from cdn.jsdelivr.net with the version pinned and no integrity check. Second where: `Tester/page.html:8-10` | no model draws what the browser loads from other origins |
| T26 | Any window posts a `level` message to the console, which does not check where it came from | T | EP5.3 | `Frontend/index.html:874-880`, the `message` listener | `data-flow.md`: "the console, which frames the page"; the messages are not drawn |
| T27 | Stored XSS on the models page through an id, a path or an email taken from the repository | T | EP5.1, through EP1.11 | `Frontend/model_viewer.py`, `render`, which escapes values, and `:817`, mermaid's `securityLevel: "strict"` | `dependency.md` layer 2: `Frontend`, "the pages" |
| T28 | No Content-Security-Policy, X-Frame-Options or nosniff header on any response, the three HTML pages included | T, I | EP1.9, EP1.11, EP2.5 | `GitHub_Connector/api.py:158-161`, `console`; `:244`, the models page; `Tester/api.py:163-166`, `page`; no middleware was added in `GitHub_Connector/api.py:52-58` until 2026-12-10; now `SecurityHeaders`, at the end of that file | `dependency.md` layer 1: `GitHub_Connector.api`, "the console and the pages" |
| T29 | No record of who asked for which check: a saved run names the repository and the commits, not the caller, and no log line ties a request to a repository | R | EP1.1, EP1.2, EP1.11 | `GitHub_Connector/analysis.py:123-139`, the fields of a saved run; `Dockerfile:34`, uvicorn started with its default access log; the only log line the code wrote until 2026-12-10 is `Tester/client.py:120-122`, `_log`; now also `GitHub_Connector/api.py`, `_audited`, at the end of the file | none: log lines are a gap in the models |
| T30 | SSRF or option injection through `repository` or `commit_id` | T, I | EP1.1, EP1.2, EP1.11 | `GitHub_Connector/analysis.py:34-48`, `REPOSITORY`, `SHA` and `validate`; `GitHub_Connector/fetch.py:240-243`, `_remote_url` | `data-flow.md`: premise "`analyze` takes its deadline at arrival, validates" |
| T31 | ReDoS: a `scope.json` or `ownership.json` pattern of stacked `**` plus a long file name made the old glob's regex backtrack for minutes; the regex held the interpreter lock, so the whole process froze, health included, and the CLI hung. Measured on Python 3.13.13 with the old regex `models.common.glob`: one file name took 7.5 s, and a longer one did not finish in 110 s; the exact inputs are kept in `tests/drifter/test_glob_cost.py` (ruling E19-c). Since 7.9 the same inputs answer in under 1 s of CPU time | D | EP5.1, through EP1.1, EP1.2, EP1.11, EP3.1 | `models/common.py:69-152`, `Glob`, which `glob` returns; called from `drifter/check.py:250-252`, `_matches`, and the ownership check | `data-flow.md`: "scope.json picks the in-scope files" and "Ownership check"; `dependency.md` layer 4: `models.common`, "the glob" |
| T32 | Any unexpected CLI error exits 1, the code that means past tolerance, with no JSON: a crash reads as drift | R, D | EP3.1, EP3.2, EP3.3 | `drifter/cli.py:84-104`, `_command`, which catches `DriftError` only, and since 7.8 (W7-8, CLI-1) `main`, `:73-81`, which turns any other error into one line and exit 2; `:104`, where 1 is the drift code | `data-flow.md`: the row `answer`, "gives the CLI its exit code" |
| T33 | A two-commit push or a force-push judged from the first parent: the first commit grants or loosens, the second uses it, and the second is clean when it is compared with its own parent | T | EP3.1, EP1.1 | `drifter/check.py:574-576`, in `LocalReader.__init__`, `base = parents[0]` when no base is given; `drifter/action.py:22`, `choose`, which gives `drifter.yml` the push's `before`, a new branch's split point or the pull request's base, never the first parent; `drifter/cli.py:48`, `--base`; `GitHub_Connector/fetch.py:271`, `_first_parent`, when the request carries no `base_commit` | `data-flow.md`: the flow "ownership.json at the base" |
| T34 | Any website makes its visitors' browsers send tester setups as `text/plain`, which needs no CORS preflight, or load `/models/view`, so the load of T07 and T10 arrives from the visitors' addresses | D, T | EP2.1, EP1.11 | `Tester/api.py:42-48`, `_object`, which parses the body whatever its Content-Type; `GitHub_Connector/api.py:170-192`, `models_view` | `dependency.md` layer 1: `Tester`, and `GitHub_Connector.api`; `data-flow.md`: "`/models/view` ... does take one of the 2 check slots" |
| T35 | No retention: each `POST /system/analyze` adds one run file and no code deletes one, so the volume fills and every later analyze answers 500 `STORAGE_FAILED` | D | EP1.1 | `GitHub_Connector/runs.py:32-44`, `save`; called at `GitHub_Connector/analysis.py:141` | `data-flow.md`: "Result store, one file per run, hosted only", and the step "Serialise and save" |
| T36 | No request body-size cap: a route reads the whole body before it judges it | D | EP2.1, EP2.2; EP1.1, EP1.2, EP1.7 | `Tester/api.py:42-48`, `_object`; `GitHub_Connector/api.py:106-113`, the two body routes; no limit is set in `Dockerfile:34` | `dependency.md` layer 1: `Tester`, and `GitHub_Connector.api` |
| T37 | The Action's artifact step uploads more than the answer file, which publishes repository content or a persisted token | I | EP6.1 | `.github/workflows/drifter.yml:95-103`: one upload, of `$RUNNER_TEMP/drifter-answer.json` alone, outside the checkout; neither checkout keeps a token | `data-flow.md`: "Action: drifter report gives the job's result, the answer file uploaded as an artifact" |
| T38 | Case or Unicode look-alike paths dodge an owner rule on a checkout whose file system folds them: the rule is matched on the exact bytes of the path | S, T | EP5.1 | `drifter/check.py:250-252`, `_matches`; `models/common.py:67-93`, `glob` | `data-flow.md`: "Ownership check" |
| T39 | Anyone who knows the active session id reads the session's report, which also releases the session for the next setup | I, D | EP1.8 | `GitHub_Connector/course.py:182-190`, `Sessions.report` | `dependency.md` layer 2: `GitHub_Connector.course`, "sessions" |
| T40 | A pull request edits the adopter's caller workflow so drifter never runs, and keeps a job of the same name, so the required check still passes | T, E | EP6.1 | the adopter's repository, its caller workflow; nothing in our code can stop it | `dependency.md`: the box "GitHub Action, drifter.yml" |
| T41 | A change to `ownership.json` hidden in a merge commit passes when an author allowed to make it changed the same file in the range: the rules judge reads no merge commit's own changes | T | EP5.1, through EP3.1, EP1.1 | `drifter/check.py:296-311`, `check_rules`, where `:305` judges the merge commits only when no other commit touches the file; `:277-279`, in `check_ownership`, "a merge is never judged" | `data-flow.md`: the box "Ownership check", with "a change to the rules: the rules judge" |
| T43 | A pull request from a fork runs its own code in our CI | E | EP4.1, EP4.2 | `.github/workflows/ci.yml:5-13`: the trigger is `pull_request`, not `pull_request_target`, and `permissions` is `contents: read`; the workflow uses no secret. `.github/workflows/loadtest.yml:7-19` is the same: `pull_request`, `contents: read`, no secret; a fork PR that touches the load test runs Docker on GitHub's runner for up to 75 minutes | no model draws CI |

## 3. Countermeasures

One row per T-id: the human's rank and strategy, who accepted an accepted risk, the step that carries the fix out, and the status on `main` today, as each change left it (the header says when the rows were last counted). Ranks follow OWASP's qualitative questions: remote, without authentication, automatable, the damage, how many parts it reaches.

| T-id | Rank | Strategy | Accepted by | Fixing step | Status today | Proof |
|---|---|---|---|---|---|---|
| T01 | High | accept and document (D7.4): GitHub review, CODEOWNERS with required review, is the authority for who made a change | Kaan Kanadasi, 2026-11-26 (D7.4) | 4.4, the adopter docs. 4.4 lands after the tag, so one line on it is in the root README's section "Adopt the check" (REL-2), which gated the tag | not mitigated | — |
| T02 | High | mitigate | — | 3.1 to 3.3, merged | fully mitigated, for one range from base to head; the case of two pushes is ruled in OWN-3 | `tests/drifter/test_cli.py::test_a_non_owner_who_grants_themselves_ownership_in_the_same_push_is_a_violation`; `tests/connector/test_analyze_drift.py::test_a_self_grant_in_one_push_is_the_same_violation_through_the_route` |
| T03 | High | mitigate (W0-7, E21-a to E21-d): the stricter of base and head judges volatility, include and exclude; a verbosity drop is red when a model changes at the base's level | — | 8.4 and 8.6, both release gates, done (Epic E21) | fully mitigated, for one range from base to head; a level drop with no `structural.json` at the base is red, not hidden | `tests/drifter/test_cli.py::test_raising_volatility_in_the_same_push_as_the_drift_is_red`; `tests/drifter/test_cli.py::test_excluding_a_folder_in_the_same_push_as_drift_there_is_red`; `tests/drifter/test_cli.py::test_adding_a_function_and_lowering_the_level_in_one_commit_is_red` |
| T04 | High | mitigate. D7.3 is option a, a per-file cap only, decided by the human on 2026-12-09 (quoted in Epic E26): many files just under the cap stay possible, accepted for now | — | 7.17 for path 2 (Epic E25); 7.11 for path 1 (Epic E26) | mitigated, since 7.11 (W7-11, Epic E26): the check sizes every in-scope file with git before reading, and never reads a file over the 1 MB limit, nor any file after it, into memory; three 50 MB files peak at 80 KB of Python memory, against 315 MB before. `/models/view` does the same since 7.17 (W7-17, Epic E25) and names the file on the page (PAGE-1) | `tests/frontend/test_models_view.py`: `test_a_source_file_one_byte_over_the_limit_is_an_error_naming_it_and_never_read`, and the same for `ownership.json` and `scope.json`, each asserting the file is never given to `Comparison.read` or `cat-file --batch`; `tests/connector/test_fetch.py::test_sizes_come_from_git_without_reading_the_bytes`; `tests/drift/test_drift.py`: `test_no_blob_over_the_limit_reaches_cat_file_batch`, `test_three_50_mb_files_stay_bounded_in_memory`, `test_an_earlier_bad_encoding_is_reported_before_a_later_oversized_file` |
| T05 | Medium | mitigate | — | 7.8 for the CLI's exit code, and 7.10 | partly mitigated, since 7.8 (W7-8, Epic E17, ruling CLI-1): in `drifter check`, `init` and `update` a `RecursionError` prints one line to stderr, nothing to stdout, and exits 2, the no-verdict code, not 1. The hosted check still answers 500 on it, which is 7.10's | `tests/drifter/test_cli.py::test_any_other_error_exits_2_with_one_line_naming_its_type`, which raises `RecursionError` inside `drifter check` |
| T06 | Low | mitigate | — | 5.3 | partly mitigated: 60 s per git call, 80 s in all. The clone is no longer deleted after the request (Epic E30), so what bounded disk use is now three limits in `Source/GitHub_Connector/fetch.py`: at most `CACHED_REPOS` repositories cached, the whole cache under `MAX_CACHE_BYTES` with the least recently used evicted first and an over-budget repository's own clone dropped so the next check clones it clean, and a refusal to clone below `MIN_FREE_BYTES` of free disk. The last is what keeps exhaustion a 500: a clone that fails on a full disk would otherwise read as 404 `REPOSITORY_NOT_FOUND`, reporting a healthy public repository as missing. Auto-gc is off inside a kept clone, on purpose, so nothing there reclaims and the budget is the only thing that does | `tests/connector/test_errors.py::test_deadline_is_80_s` shows the 80 s setting only; `tests/connector/test_cache.py::test_a_disk_too_full_to_clone_is_a_500_not_a_404`, `::test_a_clone_that_runs_out_of_space_is_a_500_not_a_404`, `::test_the_budget_evicts_another_repo_before_it_clones` and `::test_an_over_budget_repo_drops_its_own_clone_and_clones_again` hold the disk bounds |
| T07 | High | accept, for now | Kaan Kanadasi, 2026-12-06 (D7.1) | none yet. The check of OA2 and the per-client cap are decided after the tag, with step 7.12, in a new ruling that supersedes D7.1 | not mitigated: nothing caps one caller's share. One hold does end at 80 s, and health stays up. Manual control, unverified: Railway's edge WAF has an Under Attack Mode that can be switched on during a flood (Railway's docs, networking/waf). It turns away non-browser traffic, including Team 16's tester and graders' API calls, so switching it on during a grading window would fail the grading: an incident switch, not standing protection. Unverified until someone confirms, in the Railway dashboard or its CLI, that our plan includes it | `tests/connector/test_slots.py::test_slot_wait_past_the_deadline_is_analysis_failed` shows that a wait past the deadline answers 500 `ANALYSIS_FAILED`, with a 0.5 s deadline; not a fix |
| T08 | Medium | accept. The fix would need a contract change with Team 16, and the human decided against changing the contract; the course PDF allows one active session at a time with a 409 (page 7, "Session state and concurrency") | Kaan Kanadasi, 2026-12-06 (D7.2) | none | partly mitigated: an unread session is released after 720 s | `tests/connector/test_sessions.py::test_one_session_at_a_time` |
| T09 | Low | accept. A cap would let a very old session id be set up again and would drop old reports, and the human does not want to move away from the course PDF's session rules; a restart is the recovery: "a restart clears sessions and tester reports" (`docs/contract/pod-contract.md` §2) | Kaan Kanadasi, 2026-12-06 (TM-1) | none | not mitigated | — |
| T10 | High | mitigate | — | 5.4, which covers both paths and is not on the release path, so T10 is open at the tag, on the hosted service | not mitigated; only the async routes survive, `/system/health` among them. Manual control, unverified: Railway's edge WAF has an Under Attack Mode that can be switched on during a flood (Railway's docs, networking/waf). It turns away non-browser traffic, including Team 16's tester and graders' API calls, so switching it on during a grading window would fail the grading: an incident switch, not standing protection. Unverified until someone confirms, in the Railway dashboard or its CLI, that our plan includes it | `tests/connector/test_slots.py::test_health_answers_while_40_checks_wait` shows the state, not a fix |
| T11 | Medium | mitigate | — | 7.12 | partly mitigated: internal names and non-public addresses are refused and no redirect is followed; the second lookup is not pinned to the first | `tests/tester/test_client.py::test_guard_refuses_a_public_name_that_resolves_to_a_private_address_on_railway`, `::test_redirect_target_is_never_called` |
| T12 | Low | mitigate | — | 7.12, dropped; built as a small change on 2026-12-10 | mitigated, since 2026-12-10: the client reads at most `MAX_REPLY_BYTES` (10 MiB) plus one byte of a reply, an error reply included, and refuses one that is longer as a call with no reply, so that test fails and the run goes on. A call still ends at 90 s | `tests/tester/test_client.py::test_a_reply_of_exactly_the_cap_is_read`, `::test_a_reply_one_byte_over_the_cap_is_refused_and_logged`, `::test_an_error_reply_over_the_cap_is_refused_too` |
| T13 | Low | accept, for now. The fix is a token on `/tester/*` (D7.1 option c) or a list of allowed targets, decided after the tag with T07 | Kaan Kanadasi, 2026-12-06 (D7.1) | none: step 7.12's card names no change for it | partly mitigated: non-public targets are refused, no redirect is followed and the bodies are fixed | `tests/tester/test_client.py::test_guard_sends_nothing_to_a_refused_target` |
| T14 | Medium | mitigate: keep each group's result in memory after its first run, since the tests run against the deployed code and cannot change until the next deploy. This does not depend on D7.1 | — | 7.12 | partly mitigated: one run at a time, a second call gets 409, and a run is stopped at 120 s | `tests/tester/test_api.py::test_unit_run_second_call_gets_409_at_once` |
| T15 | Low | mitigate | — | 7.12 | not mitigated | — |
| T16 | Medium | mitigate | — | 9.4 and 9.5, neither on the release path | not mitigated; no credential is set today, so nothing leaks yet | — |
| T17 | Low | mitigate | — | 9.2 | partly mitigated: `save` refuses an existing id and no route writes to one, and a test holds the guard; whoever has Railway access can still edit a file | `tests/connector/test_write_once_restart.py::test_a_second_save_to_a_saved_id_is_refused_and_keeps_the_first_bytes` |
| T18 | Low | mitigate | — | 7.10 | mitigated, since 2026-12-10: `load` matches the id against `^an-[0-9a-f]{32}\Z` before it touches the disk, and tests hold the guard with a real file planted at each crafted id's target | `tests/connector/test_input_guards.py::test_load_reads_no_file_for_an_id_that_is_not_an_analysis_id`, `::test_the_route_answers_404_and_never_the_file` |
| T19 | Low | mitigate | — | 9.4 | partly mitigated: the clone has no checkout and git runs with no credential helper; no test holds it | — |
| T20 | Medium | mitigate | — | 7.5, a release gate | fully mitigated, for a link the repository commits, since 7.5 (W7-5, Epic E18): init and update refuse before any write when `models`, one of its four files or, for init, `.github`, `docs` or a CODEOWNERS path is a symbolic link or a Windows junction, dangling or not, and exit 1 with nothing written. The instant between the check and the write is open only to a process already running with the developer's rights (TL7) | `tests/drifter/test_cli.py::test_update_refuses_a_model_file_linked_outside_the_checkout`, `::test_init_force_refuses_a_model_file_linked_outside_the_checkout`, `::test_init_refuses_models_linked_to_an_empty_outside_folder`, `::test_init_refuses_a_dangling_link_and_creates_nothing`, `::test_init_refuses_a_codeowners_linked_outside_the_checkout`, `::test_init_refuses_a_github_folder_linked_outside_the_checkout`: the six symlink tests, which run in CI only; `::test_init_refuses_models_as_a_junction_to_an_empty_outside_folder`, on Windows only |
| T21 | Medium | mitigate | — | 4.1, merged | fully mitigated | `tests/drifter/test_report.py::test_a_path_holding_a_forged_command_gives_exactly_the_escaped_annotations`; `::test_a_no_verdict_message_is_escaped_and_its_code_is_not` |
| T22 | Medium | mitigate | — | 7.6, in the same PR as 4.2, a release gate | mitigated, since 7.6 (W7-6, Epic E24): the rules above hold in `drifter.yml` and a test names each one a planted break would undo. Still open: an adopter's own caller workflow can grant more to its other jobs | `tests/test_drifter_workflow.py::test_drifter_yml_holds_every_rule`, `::test_each_planted_break_is_named` |
| T23 | Medium | mitigate | — | 7.7, a release gate | mitigated for the Action, since 7.7 (W7-7, Epic E24): `requirements-cli.txt` is hash-locked and audited by `pip-audit`, and a wrong hash fails the install (scratch run 48324210808, quoted in W7-7); the service image is hash-locked (`Dockerfile:24`). Still open: `pip install -e .` on a developer's machine resolves unpinned | `tests/test_supply_chain_pins.py::test_the_action_lock_pins_every_package_by_hash`, `::test_the_action_lock_holds_every_dependency_and_the_build_backend` |
| T24 | Medium | mitigate | — | 7.4, not on the release path | partly mitigated, since 7.4 (W7-4): every action, in all three workflows, is pinned by commit SHA and the base image by digest, so a moved tag changes nothing; the four requirements files are hash-locked, the image installs with `--require-hashes` (`Dockerfile:24`) and so does the load job (`requirements-load.txt`, runner only); `pip-audit` reports a known vulnerability in any of CI's three files, and in `requirements-load.txt` only as the load job's warning. Still open: on a push or a pull request the audit only reports, so a pin with a known advisory still deploys (the human's decision, 2026-12-07), and the weekly run fails only after the fact, and GitHub turns a public repository's schedule off after 60 days with no activity; the apt packages are unpinned, and nothing audits them or the base image's own OS packages | `tests/test_supply_chain_pins.py`, which fails on an action by tag or a base image without a digest; CI run 47954053052, green with the pins; CI run 47954628440, a scratch pin of `idna==3.6` whose `pip-audit` step failed while the job stayed green. The weekly run's failing job is not yet seen |
| T25 | Low | accept, for now (D7.5 option a). Looked at again if the console or the tester ever gets a session or a token | Kaan Kanadasi, 2026-12-06 (D7.5) | none | partly mitigated: mermaid's version is pinned; there is no integrity check | — |
| T26 | Low | accept | Kaan Kanadasi, 2026-12-06 (TM-2) | none | partly mitigated: only two numbers are read, and they move a slider | — |
| T27 | Low | mitigate | — | 7.10 | partly mitigated: values are escaped and mermaid runs strict; no test holds it | — |
| T28 | Low | mitigate | — | 7.13, dropped; see its note below. Two headers built as a small change on 2026-12-10 | partly mitigated, since 2026-12-10: every HTTP response carries `X-Content-Type-Options: nosniff` and `X-Frame-Options: SAMEORIGIN`, so no page of ours is framed by another site. No Content-Security-Policy is sent: the console loads a third-party script and fonts (D7.5), so a policy would have to allow them | `tests/connector/test_headers_and_audit.py::test_every_answer_carries_the_two_headers`, `::test_a_refused_request_carries_the_two_headers`, `::test_no_content_security_policy_is_claimed` |
| T29 | Low | mitigate: one log line per check with time, route, repository, commit and analysis id; the caller's address is added once OA2 is answered, with a retention period decided then | — | the line was built as a small change on 2026-12-10; the caller's address still waits for OA2, with T07 | partly mitigated: since 2026-12-10 each answered `analyze` and `generate` prints one line to stderr with the time, the route, the repository, the commits and the saved run's id. It names no caller, a refused or failed check prints none (uvicorn's access log has its route and status), and the lines live only as long as Railway keeps its logs | `tests/connector/test_headers_and_audit.py::test_an_answered_check_prints_one_line_naming_the_repository_the_commit_and_the_run`, `::test_generate_prints_its_line_without_a_run`, `::test_a_refused_check_prints_no_line` |
| T30 | Low | mitigate | — | 7.10, which adds the option-shaped test case | mitigated, since 2026-12-10: both values and `base_commit` are matched before any git call, and tests send URL-shaped, option-shaped and malformed values to `/analyze` and `/generate` and show the clone is never reached. A `repository` that starts with a hyphen passes the pattern; it reaches git only inside the one clone URL argument, which a test pins | `tests/connector/test_input_guards.py::test_a_repository_that_is_not_owner_name_is_400_before_any_git_call`, `::test_a_commit_that_is_not_7_to_40_hex_is_400_before_any_git_call`, `::test_a_repository_the_pattern_accepts_reaches_git_only_inside_the_clone_url` |
| T31 | High | mitigate | — | 7.9, before the tag | fully mitigated, since 7.9 (W7-9, Epic E19): `glob` matches with `Glob`, which uses no regex and answers in time at most the pattern's length times the path's, and a pattern over 4096 characters in `scope.json` or `ownership.json` is INVALID_MODELS | `tests/drifter/test_glob_cost.py`; `tests/test_regex_list.py`; `tests/drift/test_drift.py::test_a_pattern_over_4096_characters_is_invalid_models` |
| T32 | Medium | mitigate | — | 7.8, a release gate | fully mitigated, since 7.8 (W7-8, Epic E17, ruling CLI-1): in `drifter check`, `init` and `update` every error that is not a `drift_error`, a failed git call included, prints one line to stderr, nothing to stdout, and exits 2; 1 still means past tolerance only. One gap, on Windows only: when stdout is closed early, Python's flush at exit fails with `OSError` 22 and the process exits 120, which is still not 1; main's CI runs on Linux | `tests/drifter/test_cli.py::test_an_unknown_commit_exits_2_with_one_line_and_no_traceback`, `::test_a_folder_that_is_no_checkout_exits_2_with_one_line`, `::test_a_path_that_is_not_utf8_exits_2_with_one_line`, `::test_a_closed_stdout_exits_2_with_one_line` (fails on Windows, the gap above), `::test_any_other_error_exits_2_with_one_line_naming_its_type` |
| T33 | High | mitigate | — | 8.6, 4.2 and 7.6, all release gates; `drifter.yml` never falls back to the first parent (ACT-2). After those steps the default without `--base`, and the hosted route without `base_commit`, still compare with the first parent only; the adopter docs must say to always give the base, and that line is in the root README's section "Adopt the check" (REL-2), which gated the tag | partly mitigated: with the push's base given, both commits are violations, and `drifter.yml` gives it, except for a new repository's root commit, judged with its own rules (OWN-2, E24-b). Still open: `drifter check` without `--base` and the hosted route without `base_commit` | `tests/drifter/test_cli.py::test_a_grant_in_one_commit_and_an_edit_in_the_next_are_a_violation_with_the_push_base`; `tests/drifter/test_action.py::test_a_force_push_is_judged_from_before_itself`, `::test_a_new_repository_with_several_commits_is_judged_from_its_root` |
| T34 | Low today; Medium once a per-client cap exists, because it defeats one | mitigate | — | 7.12; see its note below on 415 | not mitigated | — |
| T35 | Medium | accept, with one control: a storage alert when the volume is nearly full (D7.8 option a). Nothing is deleted, so the pod contract's promise that saved results are durable is untouched. A cap on saved runs is not planned, because it would need a clarifying sentence in the contract | Kaan Kanadasi, 2026-12-06 (D7.8) | none: no step sets up the storage alert. The alert is unverified until someone confirms in the Railway dashboard whether Railway can alert on volume usage or whether it needs a small check of our own; OA6 sets its threshold | not mitigated: the 2 check slots only slow the filling | — |
| T36 | Low | mitigate | — | 7.12 | not mitigated; OA3, the edge's cap, is open | — |
| T37 | Low | mitigate | — | 7.6, a release gate | mitigated, since 7.6 (W7-6, Epic E24): one upload of the answer file alone, and CI's self-test checks each artifact holds one file and no token prefix | `tests/test_drifter_workflow.py::test_each_planted_break_is_named`, the rule "upload one file"; `tests/workflow/test_answer_artifact.py::test_a_second_file_is_reported`, `::test_a_token_in_the_answer_is_reported` |
| T38 | Low | mitigate | — | 4.4, a warning in the adopter docs, and 7.10, the test | not mitigated | — |
| T39 | Low | accept, for T08's reason: the fix would need a credential for the tester, a contract change the human decided against | Kaan Kanadasi, 2026-12-06 (D7.2) | none | not mitigated | — |
| T40 | High | transfer, to the adopter's GitHub settings | — | 4.4, the adopter docs. One line on protecting the caller workflow is in the root README's section "Adopt the check" (REL-2), which gated the tag | not mitigated | — |
| T41 | Low | accept (OWN-7): left to required review of `/models/` on GitHub (CODEOWNERS); step 4.4 documents it and says to keep the admin rule short | Kaan Kanadasi, 2026-12-06 (OWN-7) | none | not mitigated | — |
| T43 | Low | accept | Kaan Kanadasi, 2026-12-07 (TM-3) | none | partly mitigated: the trigger and the read-only token are the guard; no test holds it | — |

### Threat profile

42 threats are recorded, T01 to T43 without T42. Status on `main`, counted from the status column of the table above (last counted 2026-12-10):

| Status | Count | T-ids |
|---|---|---|
| Not mitigated | 13 | T01, T07, T09, T10, T15, T16, T34, T35, T36, T38, T39, T40, T41 |
| Partly mitigated | 16 | T05, T06, T08, T11, T13, T14, T17, T19, T24, T25, T26, T27, T28, T29, T33, T43 |
| Fully mitigated | 13 | T02, T03, T04, T12, T18, T20, T21, T22, T23, T30, T31, T32, T37 |

| Rank | Count | T-ids |
|---|---|---|
| High | 9 | T01, T02, T03, T04, T07, T10, T31, T33, T40 |
| Medium | 12 | T05, T08, T11, T14, T16, T20, T21, T22, T23, T24, T32, T35 |
| Low | 21 | T06, T09, T12, T13, T15, T17, T18, T19, T25, T26, T27, T28, T29, T30, T34, T36, T37, T38, T39, T41, T43 |

| Strategy | Count | T-ids |
|---|---|---|
| Mitigate | 30 | T02, T03, T04, T05, T06, T10, T11, T12, T14, T15, T16, T17, T18, T19, T20, T21, T22, T23, T24, T27, T28, T29, T30, T31, T32, T33, T34, T36, T37, T38 |
| Accept | 11 | T01, T07, T08, T09, T13, T25, T26, T35, T39, T41, T43 |
| Transfer | 1 | T40 |
| Eliminate | 0 | — |

Open at the tag, at rank High: T07 and T10, on the hosted service only, and T01 and T40, which the adopter's GitHub settings cover and the root README's section "Adopt the check" (REL-2) names. T03 and T31 are closed by release gates: 8.4 and 8.6 (Epic E21) and 7.9 (Epic E19). T33 is closed by its gates (8.6, 4.2, 7.6) when the base is given; without one the first parent still judges.

### Notes for the fixing steps

What a later step must respect when it carries out a fix. Each is the human's, 2026-12-06.

| Step | For | Note |
|---|---|---|
| 7.12 | T14 | For the build order page: the step's card names no change for T14 today and should gain this one: keep each pytest group's result in memory after its first run. |
| 7.12 | T34 | The card answers a non-JSON request with 415. The course PDF lists 400 for invalid requests and does not mention 415 (page 7, "Errors"). Check the pod contract before 7.12 is built. Checked at the modeled commit: `docs/contract/pod-contract.md` §7 lists only 400, 404 and 500 for the project routes, "400 `INVALID_REQUEST` (never 422)", and neither OpenAPI file in `docs/contract/` names 415; `pod-tester.openapi.yml` gives 400 for an invalid `POST /test/setup`. So 415 is outside the contract as written, and the contract outranks the card. |
| REL-2's adopt section | T01 | For the build order page: step 4.4 lands after the tag, so one line saying an author email is a claim and GitHub review is the authority belongs in REL-2's adopt section, which gates the tag. Done at v1.2.0: the line is in the root README's section "Adopt the check". |
| REL-2's adopt section | T33 | For the build order page: one line saying to always give the base belongs in REL-2's adopt section, which gates the tag, because the default without `--base`, and the hosted route without `base_commit`, compare with the first parent only, also after steps 8.6, 4.2 and 7.6. Done at v1.2.0: the line is in the root README's section "Adopt the check". |
| REL-2's adopt section | T40 | For the build order page: step 4.4 lands after the tag while `drifter.yml` ships at the tag, so one line on protecting the caller workflow belongs in REL-2's adopt section. Done at v1.2.0: the line is in the root README's section "Adopt the check". |
| 7.10 | T30 | Done 2026-12-10 as a small change: `tests/connector/test_input_guards.py` adds the option-shaped cases for `repository` and `commit_id`, and the cases for T18. |
| 7.11 | T04 | For the build order page: step 7.11 must cover both readers, the check's and `/models/view`'s. D7.3 is decided between options a and b when 7.11 is planned, after its measurement. Option b needs a wording note in `docs/contract/pod-contract.md` §9, because `docs/contract/pod-contract.openapi.yml:378` describes `FILE_TOO_LARGE` as "an in-scope file is over 1 MB". Since E25 (step 7.17, 2026-12-09) `/models/view` has the per-file cap, so 7.11 adds to it only what D7.3 adds beyond a per-file cap, the total under option b. Done by E26 (2026-12-09) under D7.3 option a, a per-file cap only, so nothing is added beyond it. |
| no step yet | T13 | For the build order page: no step carries T13. Its fix, a token on `/tester/*` (D7.1 option c) or a list of allowed targets, is decided after the tag with T07. |
| 7.12 | T09 | For the build order page: T09 stays accepted, with no cap, and a restart is the recovery. Step 7.12's card still plans the cap and its Done line checks it: the card must drop the cap on `course.py`'s two maps and the "60 setup-report loops" check. |
| no step yet | T35 | For the build order page: no step sets up the storage alert. Its terms are D7.8: T35 is accepted, nothing is deleted, and no cap on saved runs is planned. |
| no step yet, group 7 | T07, T10 | For the build order page: group 7 has no step for an incident note; one line belongs in the operations docs, on the edge WAF's Under Attack Mode and why it must stay off during a grading window. |
| a step after the tag | T29 | For the build order page: no step carries T29 yet. Planned with T07: one log line per check with time, route, repository, commit and analysis id; the caller's address and a retention period once OA2 is answered. |
| 7.13 | T28 | For the build order page: 7.13 finds missing headers with a scanner, but its card names no change that adds them. |

## 4. Assessment

What this model holds, and how it was checked.

| Deliverable | Where | State |
|---|---|---|
| Diagrams | Layer 0 above; `threat-model-hosted.md`; `threat-model-cli.md` | three diagrams, each checked against `dependency.md` and `data-flow.md` in its "Checked against the models" table |
| Threat list | "The threats" | 42 threats, each with its STRIDE letters, its entry point, its code location and its model part |
| STRIDE coverage | "STRIDE per element" | every letter that applies to an element has a T-id or one line saying why not |
| Control list | "Countermeasures" and "Threat profile" | every T-id has a rank, a strategy, a fixing step or the name of who accepted it, and a status |

Checks run at the modeled commit:

| Check | Result |
|---|---|
| The card's Done line: every T-id from T01 to T40 appears in this file | passes; T41 and T43 are added, and T42 was proposed and not recorded |
| `pytest tests/test_threat_model.py` | passes: 18 routes, 4 subcommands and 3 workflows each have a row under "Entry points", and a fake route is reported (re-run by Epic E24) |
| Every `file:line` citation opened on disk after `main` moved to `44a6e43` | done by the writing session, and again by the reviewer |
| Review by a fresh agent with no context, 2026-12-07, at `099d891` | 149 code citations: 144 held, 5 were off by a few lines, none was wrong. 14 proof tests all exist; 3 showed less than their row said. No model quote was wrong; 4 were composites. It found 8 false or contradicting statements and 10 inexact ones; all are corrected in this file and in `threat-model-hosted.md`. It could not check the step numbers, the Railway claims, or T04's "100 KB" |

Still open, and what each waits for:

| Item | Waits for |
|---|---|
| OA2 to OA4 | a look at the Railway dashboard. OA1 and OA6 were read on 2026-12-10 and 2026-12-09 |
| The storage alert (T35) and Under Attack Mode (T07, T10) | someone confirming in the Railway dashboard or its CLI that our plan has them; both are marked unverified |
| The thirteen "Notes for the fixing steps", for the build order page | the human, who edits that page |

What this model does not do: it ranks by OWASP's qualitative questions, not by a score; it tests no attack beyond the input quoted under T05, the timing under T31 and the three runs under T03; and its test checks that each entry point has a row, not that a row is still true.
