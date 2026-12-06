# Judge ownership with the rules at the base

Epic: `docs/epics/E11-ownership-at-base/EPIC.md`

## Intended structure

The seam is the `Reader` protocol in `Source/drifter/check.py`. It has two adapters, `LocalReader` (a checkout, for the CLI) and `Comparison` (a blobless clone, for the hosted service, in `Source/GitHub_Connector/fetch.py`), so it is a real seam. Its interface grows by one attribute and one optional argument:

- `base: str | None`: the full SHA of the base, or None for a root commit. `Comparison` holds it already; `LocalReader` holds it today as typed (`--base HEAD~2` stays `HEAD~2`) and now resolves it, so the attribute means the same on both adapters.
- `tree(commit=None)` and `read(paths, commit=None)`: at the head when `commit` is absent, so every present caller is unchanged. `Comparison.read` already takes the commit; `Comparison.tree` delegates to its existing `tree_at`, which stays because `Frontend/model_drift.py` calls it.

The base logic lives once, in `read_sources`, not in each adapter. After the head's four files are read and validated, for each name in `BASE_FILES = ("ownership.json",)`:

| At the base | `Sources.base_models[name]` | Reads |
|---|---|---|
| no base (a root commit) | the head's parsed copy (OWN-2) | nothing more |
| no `models/NAME` in the base's tree | the head's parsed copy (G1) | one tree listing |
| the same blob id as the head | the head's parsed copy | one tree listing |
| another blob | the base's copy, through `_model` and `_schema_rule` | one tree listing and one batched read |
| another blob, broken | `INVALID_MODELS`, message `models/NAME at the base SHA40: …` (OWN-1) | the same |

`answer(sources)` passes `sources.base_models["ownership.json"]` to `check_ownership(rules, commits)`, which does not change. `answer` stays a pure function of `Sources`. `sources.models["ownership.json"]` still holds the head's copy, validated as today, so a broken head copy is still reported first.

Why `base_models` keyed by file name rather than an ownership-only field: step 8.6 judges `include`, `exclude` and `volatility` with the stricter of base and head (W0-7). It adds `"scope.json"` to `BASE_FILES` and reads `sources.base_models["scope.json"]` next to `sources.models["scope.json"]`; the G1 and OWN-2 fallbacks then make the stricter of head and head the head, with nothing new. No `scope.json` rule is built in this Epic.

Cost on the hosted way: when `ownership.json` is unchanged in the push, the common case, the base read is one `ls-tree` of the base in the clone, which has every tree already, and no download, so the check still makes the two batched reads it makes today (data-flow.md, "On the hosted way each read is one batched download"). When the push changes the file, one more batched read of one blob.

Models that change: `model-seam.md` (the checker gets `ownership.json` at the base), `data-flow.md` (the arrow into the ownership check, its rows and premises), `behavior.md` (a new cause of `INVALID_MODELS`, the "Drifted and back" line, a premise). `dependency.md` does not change: no import is added or removed.

Known properties, recorded and not built (the human, 2026-12-05): a squash merge's commit is authored by the PR's author with that person's web commit email, a `users.noreply.github.com` address when their email is private, so an owner listed by another email is flagged on the push to `main` (step 4.4's adopter docs); a handover inside one push is a false alert (G2, step 4.4); without `--base` only the head commit is judged.

## Premises, verified

| Premise | How verified | Holds? |
|---|---|---|
| The `Reader` protocol has `head`, `tree()`, `read(paths)` and `log()`, and no `base` | `Source/drifter/check.py:62-77` | yes |
| `Comparison` holds `base` as a full SHA or None, and reads at another commit with `read(paths, commit)` and `tree_at(commit)` | `Source/GitHub_Connector/fetch.py:51-58`, `:73-109`, `:266-269` | yes |
| `LocalReader` keeps `base` as given; only the default (the first parent) is a full SHA | `Source/drifter/check.py:403-409` | yes |
| `answer` judges ownership with the head's `ownership.json` | `Source/drifter/check.py:99` | yes |
| `read_sources` validates all four head files before reading the in-scope files | `Source/drifter/check.py:298-314` | yes |
| `Frontend/model_drift.py` calls `tree_at`, so it must stay | `Source/Frontend/model_drift.py:54`, `:88` | yes |
| A fake reader in the tests has `base = None` and a `tree()` without a commit, and stays valid, because a missing base reads no base tree | `tests/connector/test_javascript_analysis.py:20-37` | yes |
| `Comparison.read` raises `ANALYSIS_FAILED` for a path not at the commit, so the base read must look at the base's tree first | `Source/GitHub_Connector/fetch.py:91-95` | yes |
| The default base is the head's first parent on both ways in | `Source/drifter/cli.py:37`; `Source/drifter/check.py:406-408`; `Source/GitHub_Connector/fetch.py:269` | yes |
| A root commit is judged alone, with its own rules, and a test pins it | `tests/drifter/test_cli.py::test_a_root_commit_judges_only_itself` | yes |
| A batched read runs one `fetch --stdin`; it adds a promisor pack only for blobs the clone does not hold yet, so the skip is guarded by counting batch fetches, not packs | `Source/GitHub_Connector/fetch.py:97-104`; `tests/connector/test_fetch.py::test_one_read_leaves_exactly_two_promisor_packs`; the design reviewer's scratch run at 28c2292 (a second read of a held blob left the pack count at 3) | yes |
| Baseline at fccc4ce: `python -m pytest -q` | 551 passed | yes |

## Must stay true

| ID | What must stay true | Check |
|---|---|---|
| INV-1 | The same repository version, `/models` and tool version give byte-identical models and answers; the published goldens do not move. | `python -m pytest tests/connector/test_model_golden.py -q -rs` → passed, 0 skipped; `git diff --stat fccc4ce HEAD -- docs/contract` → empty |
| INV-2 | A commit that changes a file its author does not own is a violation, and no author can change the ownership or scope rules to pass their own change (`INVARIANTS.md:17`). This Epic closes the one-push self-grant for `ownership.json`; the two-push case is step 3.3 and `scope.json` is step 8.6, so the grade stays DEFERRED. | `python -m pytest tests/drifter tests/ownership -q` → all pass |
| E11-1 | Both ways in give the same answer: `POST /system/analyze` and `drifter check` read the same `Sources` and print the same bytes. | `python -m pytest tests/connector/test_fetch.py tests/connector/test_analyze_drift.py -q` → all pass |
| E11-2 | `check_ownership` does not change; only the rules it is given do. | Done 6 in `EPIC.md` |
| INV-3 | Module boundaries unchanged. | `PYTHONPATH=Source lint-imports` → contracts kept |
