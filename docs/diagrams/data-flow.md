# Data flow of one check

Question: if I change this step, what sees it downstream?

One check has two ways in. The hosted `POST /system/analyze` reads the repository from GitHub through one kept clone per repository, refreshed with one fetch instead of cloned again; `drifter check` reads a local checkout. The GitHub Action, `drifter.yml`, is the CLI way in on a runner's checkout: its base step, `drifter.action`, first picks the base and the head from the push or pull request, then `drifter check` runs, and `drifter report` turns the saved answer into the job's result and an uploaded file. Both hand a git reader to `drifter.check`, which is where they meet: from `read_sources` to `answer` the steps are the same code. A check regenerates `structural.json` and `behavioral.json` in memory and compares them with the committed ones; it only reads `ownership.json` and `scope.json`, which a person edits by hand. A check writes nothing into the repository. Only the hosted way adds change detection and saves the result.

The boxes are those of `dependency.md`: the CLI, the hosted `/system`, the git readers, the generators, the ownership check, the comparison, change detection and the result store. This page draws what flows between them, not who may import whom.

```mermaid
flowchart TB
    accTitle: Data flow of one check
    accDescr: Two ways lead into one check. The hosted POST /system/analyze clones the repository from GitHub without file contents, later fetching in one batch only the files the check reads, detects the changed files, and hands its git reader to drifter.check. The CLI command drifter check hands a reader of the local checkout to the same code; in the GitHub Action, drifter.yml, a base step first picks base and head from the event, and drifter check runs on the runner's checkout. Inside drifter.check, read_sources reads and validates the four files in /models, scope.json picks the in-scope files, those are read and parsed, the generators build fresh structural and behavioral models, the comparison diffs them by id against the committed ones, and the ownership check judges the commits between base and head against the ownership.json at the base. The scope.json at the base judges too, per key, and the structural.json at the base when the push lowers the level. The answer has four fields. The CLI prints it and exits with a code, saving nothing. The hosted service joins it with change detection into one result, saves that as one file in the result store, and returns the saved bytes. Separately, drifter init writes all four files in /models, drifter update writes structural and behavioral, and scope.json only when its --verbosity sets a new level, and a person edits ownership and scope by hand.

    subgraph HOSTED[Hosted way in]
        Req(["POST /system/analyze<br/>repository, commit, base"])
        Clone["Git reader: one kept clone per repository<br/>cloned without file contents; fetches in one batch<br/>only the files the check reads<br/>refreshed with one fetch, kept for the next request"]
        Chg["Change detection<br/>diff base..head, classified by the mapping file<br/>changes, skipped, unmapped"]
        Req --> Clone --> Chg
    end

    subgraph LOCAL[CLI way in]
        Act(["GitHub Action, drifter.yml<br/>push or pull request"])
        BaseStep["Base step, drifter.action<br/>picks base and head with git"]
        Cmd(["drifter check<br/>commit, base"])
        Local["Git reader: local checkout<br/>read with git, nothing downloaded"]
        Act --> BaseStep --> Cmd --> Local
    end

    Regen[("/models, regenerated<br/>structural.json, behavioral.json")]
    Hand[("/models, edited by hand<br/>ownership.json, scope.json")]

    subgraph CHECK[drifter.check: the same steps for both ways in]
        Read["read_sources<br/>reads and validates the 4 files in /models"]
        Scope["scope.json picks the in-scope files"]
        Files["Read and parse each in-scope file once<br/>at most 1 MB, sized by git before it is read, UTF-8<br/>Python, JavaScript, Go, PHP, Ruby or Lua"]
        Gen["Generators<br/>fresh structural and behavioral, in memory"]
        Cmp["Comparison<br/>diff by id: ADDED, REMOVED, MODIFIED"]
        Hist["Commits base..head"]
        Own["Ownership check<br/>each non-merge commit against the rules<br/>a change to the rules: the rules judge"]
        Ans["answer<br/>aligned, structural, behavioral, ownership"]
        Read --> Scope --> Files -- shared extraction --> Gen --> Cmp
        Read -- committed structural, behavioral --> Cmp
        Read --> Hist --> Own
        Read -- ownership.json, scope.json and, for a level drop, structural.json at the base --> Own
        Cmp & Own --> Ans
    end

    Clone -- reader --> Read
    Local -- reader --> Read
    Regen -- read --> Read
    Hand -- read --> Read

    Out1(["CLI: the answer as JSON, exit 0, 1 or 2<br/>nothing saved"])
    Out3(["Action: drifter report gives the job's result<br/>the answer file uploaded as an artifact"])
    Result["AnalysisResult<br/>drift or drift_error, plus change detection"]
    Store[("Result store<br/>one file per run, hosted only")]
    Out2(["HTTP 200: the saved bytes<br/>GET /system/analysis/id serves them again"])

    Ans -- CLI --> Out1
    Out1 -- in the Action --> Out3
    Ans -- hosted --> Result
    Chg --> Result
    Result -- saved once --> Store --> Out2

    Update(["drifter update"])
    Init(["drifter init"])
    Person(["A person, in a reviewed commit"])
    Update -. writes structural, behavioral .-> Regen
    Init -. writes all 4 .-> Regen & Hand
    Person -. edits .-> Hand
```

A solid arrow is data flowing during one check. A dotted arrow is a write into `/models`, which happens outside a check and never through a link (T20). A cylinder is something stored.

## Who writes /models

| Writer | structural.json, behavioral.json | ownership.json, scope.json |
|---|---|---|
| `drifter check`, `POST /system/analyze` | regenerated in memory, never written | read only |
| `drifter init` | written from the code at the commit, with the default scope | written: ownership proposed from all history, after the admin rule for the runner, scope as the defaults, plus `verbosity` when `--verbosity` gives a level other than 4. With any of the four files present it writes nothing and exits 1, unless `--force`; `--force` replaces all four, hand edits included. When `models`, one of its four files, `.github`, `docs` or a CODEOWNERS path is a symbolic link or a Windows junction, it writes nothing and exits 1, also with `--force`. It writes the admin rule first in `ownership.json`, naming the runner's git `user.email` the first rules admin, and appends `/models/` and that email to the repository's CODEOWNERS file, creating `.github/CODEOWNERS` when none exists (OWN-5); with no email set it writes nothing and exits 1 |
| `drifter update` | rewritten from the code, with the committed `scope.json`, or at the level its `--verbosity` gives | `scope.json` read, and rewritten with the new level only when `--verbosity` is given; `ownership.json` untouched. When `models` or one of its four files is a symbolic link or a Windows junction, it writes nothing and exits 1 |
| `POST /system/generate` | returned in the response as `drifter init` would write them; nothing is written or saved | the same |
| a person | not by hand: a hand edit that does not match the code is listed on every check and makes `aligned` false at every level; `drifter check` exits 1 on it at the default volatility, 1 (Exact), and at a higher level once the model carries more changes than that level tolerates | edited by hand |

## What sees a change

Each row is one step. "Sees it" lists what is downstream of that step, so what to re-test when the step changes.

| Step | Where | Reads | Hands on | Sees a change to it |
|---|---|---|---|---|
| Hosted git reader | `GitHub_Connector.fetch` | GitHub, over git | a reader of one clone | every hosted route that clones: `/system/analyze`, `/system/generate`, `/models/view`. Not the CLI |
| Local git reader | `drifter.check.LocalReader` | the local checkout | a reader | `drifter check`, `init` and `update`. Not the hosted service |
| Change detection | `GitHub_Connector.fetch`, `.rules`, `.analysis` | the clone's diff, the mapping file | `changes`, `skipped`, `unmapped`, `status` | the hosted result and every run saved after the change. Not the drift answer, not the CLI |
| `read_sources` and its validation | `drifter.check` | the reader, the 4 files in `/models` at the head, and the ownership.json and scope.json at the base when the push changed them, and the structural.json at the base when the push lowers the level | files, models, commits, the base's rules and scope, and the files in scope at the base or the head when the two scopes differ | both ways in: the no-verdict codes `MODELS_NOT_FOUND` and `INVALID_MODELS`, each file checked against its `Source/models/` schema, which must ship in the package; a broken ownership.json or scope.json at the base, or a broken structural.json at the base for a level drop, is `INVALID_MODELS` naming the base commit (OWN-1, E21-b). A file at the base the push left as it was is not read again: one listing of the base's tree, no download. Not `init`, `update` or `/system/generate`, which do not call it, but which check a committed `scope.json` against `scope.schema.json` and `PARAMETERS` the same way |
| Scope | `drifter.check.in_scope` | `scope.json`, or the defaults | the in-scope paths | which files reach the generators in a check, `update` and `/models/view`; a check takes the union of the base's and the head's scope as well as the head's own when they differ (W0-7, E21-d); `init` and `/system/generate` use the defaults |
| Read and parse | `drifter.check._read_files`, `models.extraction` | the in-scope files | a shared extraction snapshot for each effective scope | a check, `init`, `update`, `/system/generate`: the no-verdict codes `FILE_TOO_LARGE` and `PARSE_FAILED`. Each file is parsed once |
| Generators | `models.structural_model`, `models.behavioral_model` | the shared extraction snapshot | a fresh model | everything: a check, `init`, `update`, `/system/generate`, `/models/view`. A change in their output shows as drift in every repository until its `/models` is regenerated, and changes the published answers in `docs/contract/model-golden-outputs.json` |
| Comparison | `drifter.check.differences` | fresh and committed model | the `structural` and `behavioral` lists | the answer, both ways in. Its rules are drawn in `model-seam.md` |
| Ownership check | `drifter.check.check_ownership`, and `drifter.check.check_rules`, the rules judge, for `models/ownership.json` itself | the ownership.json at the base, or the head's when the base has none or for a root commit; the commits; for the rules judge, the base's and the head's rules when they differ | the `ownership` list | the answer, both ways in. Its rules, and who is a rules admin, are drawn in `model-seam.md` |
| Ownership proposal | `models.ownership_model.propose_ownership` | all history | a proposed `ownership.json` | `init`, `/system/generate`, and `/models/view` for a repository without one. Never a check |
| `answer` | `drifter.check` | the three lists | the four fields | the CLI's output, beside `within_tolerance`, which `drifter.check.within_tolerance` decides from the answer and the stricter volatility of `scope.json` at the base and at the head, and which gives the CLI its exit code; saved to a file, the input of `drifter report`; the `drift` key of the hosted result; every tester that compares it (`docs/contract/pod-contract.md`) |
| Serialise and save | `GitHub_Connector.runs` | the result | one file per run | the bytes of the POST response and of every later GET. Runs already saved are served as they were written |
| Canonical JSON | `models.common.write_model` | a model or the answer | text | the files `init` and `update` write, the CLI's output, `/system/generate` |

`/models/view`, the console's page, reads through `Frontend.model_drift`, not through `read_sources`. It applies the check's 1 MB limit, `MAX_FILE_BYTES`, to every file it reads (the in-scope source files, the `/models` files and `scope.json`), judged from git's size before the bytes are read into memory (`GitHub_Connector/fetch.py:89-126`, `Comparison.sizes`; `Frontend/model_drift.py:61-69`). A file over it is not read, and the page names it as an error where its model would be (ruling PAGE-1; `GitHub_Connector/api.py:193-235`), never a crash and never a silent drop. A `/models` file or `scope.json` that is present but is not valid JSON, or not UTF-8, is named the same way (`Frontend/model_drift.py:54-58`, `:119-142`, `:145-156`); a missing file is no error. It does none of the other validation above (`docs/state/WORK-ITEMS.md`, W3-3). It does take one of the 2 check slots under its own deadline before it clones, as `analyze` and `generate` do, so the page cannot swamp real checks. The route is the console's own and outside the OpenAPI document, so its three optional query parameters are not in the contract (`GitHub_Connector/api.py:170-177`). `verbosity` and `volatility`, each 1 to 4, preview a level without committing it; a value outside 1 to 4 is a 422 before any clone. `panel=off` leaves out the page's own parameter stops, for the console, which frames the page under its own verbosity and volatility sliders (`:238-240`). The page's drift chip counts the differences against the commit before it under that commit's own tolerance (`:211-212`; `Frontend/model_drift.py:101-117`); the check judges a range with the stricter tolerance of base and head, so the two can differ for a push that raises volatility. `Frontend/ui.py`, the console's local server, forwards `/system/` and `/models/` to the API so that the framed page loads (`Frontend/ui.py:20-23`).

## Premises, verified

Every arrow, store and limit above, checked against the code on 2026-11-21 at `21e7921`, and re-cited on 2026-11-22 after E05 moved the slot and the deadline. Re-cited again on 2026-11-22 at `0829935`, after PR #54 to #64 moved `api.py`, `check.py` and `cli.py`; rows that cite only other files are as E05 left them, since those files have not changed. The `cli.py` line numbers were re-cited on 2026-12-06, after Epic E13 added the `report` subcommand, and the `analysis.py` ones on 2026-12-08, after Epic E23 put the deadline in `slot_until` and before the save. Paths are under `Source/`.

| Premise | Source | Holds? |
|---|---|---|
| `POST /system/analyze` calls `analyze` and returns the bytes that were saved. | `GitHub_Connector/api.py:106-109` | yes |
| `analyze` takes its deadline at arrival, validates, waits for a slot and then for the repository's lock, both within that deadline, then refreshes the kept clone through `fetch`, or clones when the cache holds none, under the same deadline. | `GitHub_Connector/analysis.py:65-98`, `:103`; `GitHub_Connector/fetch.py:338-352`, `:438-461` | yes |
| The clone is blobless and without a checkout: commits and folder listings, no file contents. | `GitHub_Connector/fetch.py:280-286` | yes |
| One blobless clone per repository is kept between requests, on the container's own disk and never on the run store's volume; the request deletes nothing. A check refreshes it with one `git fetch` and clones only when the cache holds none, and a refresh that exits non-zero is the 404 a failed clone is. | `GitHub_Connector/fetch.py:319-330`, `:376-396`, `:399-410`, `:438-461` | yes |
| With no base given, the base is the head's first parent, on both ways in; a root commit has none. A base given to the CLI is resolved to its full SHA, as the hosted way resolves it. | `GitHub_Connector/fetch.py:269`, `:322-325`; `drifter/check.py:LocalReader.__init__` | yes |
| Change detection is the clone's diff, classified by the mapping file; it does not call `drifter.check`. | `GitHub_Connector/fetch.py:272-274`, `:338-340`, `:371-373`; `GitHub_Connector/analysis.py:96-113`; `GitHub_Connector/rules.py:62-86`; `GitHub_Connector/settings.py:36` | yes |
| The hosted way calls `read_sources`, then `answer`, with the clone as reader. | `GitHub_Connector/analysis.py:178` | yes |
| The CLI calls `local_sources`, which is `read_sources` on a `LocalReader`, then `answer`. | `drifter/cli.py:96`; `drifter/check.py:350-352` | yes |
| `drifter` imports nothing from `GitHub_Connector`, so the CLI has no change detection and no result store. | `drifter/cli.py:21-39`; `drifter/check.py:24-27`; the `core` contract of `.importlinter` | yes |
| `read_sources` reads the 4 files in `/models` first, validates them, then reads the in-scope files that `scope.json` picks, after asking git their sizes: two reads, the second sized first. | `drifter/check.py:read_sources`, `_read_files` | yes |
| On the hosted way each read is one batched download; asking the sizes first runs that download, so the read after it brings nothing again. | `GitHub_Connector/fetch.py:89-126`, `Comparison.sizes`; `:128-150`, `Comparison.read` | yes |
| An in-scope file is judged by size (1 MB), then UTF-8, then syntax. The size is git's, judged before the bytes are read, so a file over the limit, and every file after it in path order, is never read into memory. | `drifter/check.py:MAX_FILE_BYTES`, `_read_files`, `_decode`; `Comparison.sizes`, `LocalReader.sizes` | yes |
| Python uses `ast.parse` of the running Python. Standalone JavaScript uses pinned Tree-sitter and lowers supported syntax into the internal AST subset. Go, PHP, Ruby and Lua use pinned Tree-sitter and registry queries for structural definitions. Go also lowers supported behavioral statements. PHP and Ruby capture relative dependencies and base types. Lua captures literal dotted dependencies. The package asks for Python 3.12 or newer; the image and CI use 3.12. | `models/common.py:parse_source`, `models/javascript_model.py`, `models/extraction.py:extract_file`; `pyproject.toml`; `Dockerfile`; `.github/workflows/ci.yml` | yes |
| The structural generator also writes text made by `ast.unparse` of the running Python. | `models/structural_model.py:_decorator` | yes |
| Both generators receive the extraction snapshot from the core or the models preview. | `drifter/check.py:generate_one`; `Frontend/model_drift.py:snapshot` | yes |
| Structural and behavioral are regenerated and diffed by id; ownership is judged, never regenerated. | `drifter/check.py:answer`, `model_differences`, `check_ownership` | yes |
| The commits judged are base..head, or the head alone for a root commit, on both ways in. They are judged against the ownership.json at the base, read through the same reader at the base commit, or the head's when the base has none or for a root commit. The code is judged with scope.json at the base as well as at the head, per key, and for a level drop at the base's level against structural.json at the base. | `GitHub_Connector/fetch.py:Comparison.log`, `Comparison.tree`, `Comparison.read`; `drifter/check.py:LocalReader.log`, `read_sources`, `_base_models`, `_base_structural`, `model_differences`, `within_tolerance`, `answer` | yes |
| The answer has four fields: `aligned`, `behavioral`, `ownership`, `structural`. The CLI prints a fifth, `within_tolerance`, which never reaches `/analyze`. | `drifter/check.py:answer`; `drifter/cli.py:main` | yes |
| The CLI prints the answer and exits 0, 1 or 2; it saves nothing. | `drifter/cli.py:main`, `_print` | yes |
| The hosted result joins the drift answer, or a drift error, with change detection. | `GitHub_Connector/analysis.py:131-147`, `:173-180` | yes |
| A run is saved once, as one file named by its id, while the clone stays in the cache. | `GitHub_Connector/analysis.py:150-151`; `GitHub_Connector/runs.py:27-44` | yes |
| The result store is `runs_dir`: the Railway volume when one is mounted, otherwise a local `runs` folder. On Railway the app does not start without a volume. | `GitHub_Connector/settings.py:30`, `:50-54`, `:68-71` | yes |
| The POST response and a later GET are the same bytes: one serialiser, and GET returns the file unchanged. | `GitHub_Connector/runs.py:17-24`, `:47-52`; `GitHub_Connector/api.py:118-126` | yes |
| `drifter init` writes four files, refuses with exit 1 when a path it would write is a symbolic link or a Windows junction, when one exists and `--force` is absent or when no git `user.email` is set, builds all four before writing any, and then writes the `/models/` CODEOWNERS line. | `drifter/cli.py:125-141`, `:150-166`, `:175-182`; `drifter/check.py:425-449` | yes |
| `drifter update` writes structural and behavioral from the committed `scope.json`; with `--verbosity` it also writes `scope.json` with the new level and regenerates at it; when `models` or one of its four files is a symbolic link or a Windows junction it writes nothing and exits 1. | `drifter/cli.py:89-95`; `drifter/check.py:458-477` | yes |
| `POST /system/generate` runs `generate_models` on a clone and saves nothing. | `GitHub_Connector/api.py:112-115`; `GitHub_Connector/analysis.py:157-169` | yes |
| `/models/view` reads through `Frontend.model_drift`, with its own decoding, and refuses a file over the check's 1 MB limit, sized by git before the read, and a `/models` file or `scope.json` that is not valid JSON or not UTF-8, as an error the page names. | `GitHub_Connector/api.py:170-255`; `GitHub_Connector/fetch.py:89-126`; `Frontend/model_drift.py:61-69`, `:82-98`, `:119-142`, `:145-156`; `tests/frontend/test_models_view.py:479-609` | yes |
| `/models/view` waits for a check slot under its own deadline, through the same code as `analyze` and `generate`, before it clones. | `GitHub_Connector/api.py:192`; `GitHub_Connector/analysis.py:65-90` | yes |
