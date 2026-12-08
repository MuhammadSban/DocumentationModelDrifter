# The CLI never writes through a link

Epic: `docs/closed/E18-no-write-through-a-link/EPIC.md`

## Intended structure

One check, in one function, in `Source/drifter/cli.py`, run before anything is written or any folder is created.

- **The check:** `_refuse_links(top, names) -> bool`. For each name, in the order given, it asks `(top / name).is_symlink() or (top / name).is_junction()`. Both look at the entry itself and follow nothing, so a dangling link is a link. On the first link it prints `drifter: NAME is a link; init and update write nothing through a link`, NAME being the offending path, to stderr and returns true; with none it returns false. `top` is the checkout's top folder from `git rev-parse --show-toplevel`, which the developer chose; only paths below it come from the repository.
- **Who calls it:** `_init`, first, right after `_models_folder`, before the "exists; use --force" guard and the email check; and `_command`'s `update` branch, first, after `_models_folder` and before `regenerate_models`. Each returns 1 when it is true. `_write`, `_own_models` and `drifter check` are unchanged.
- **The paths:** every path the command writes, and every folder on the way to it, so no part of a written path can be a link. Checking each folder and file by itself is enough: `top` is not the repository's, and below it these are all the parts there are.

```mermaid
flowchart TB
    accTitle: The paths drifter init and drifter update check before they write
    accDescr: Under the checkout's top folder, both commands check the folder models and its four files, behavioral.json, ownership.json, scope.json and structural.json. drifter init also checks the folder .github and .github/CODEOWNERS, the file CODEOWNERS at the top, and the folder docs and docs/CODEOWNERS. If any of these is a symbolic link or a Windows junction, the command prints its path, writes nothing and exits 1.

    Top[("The checkout's top folder, from git, not checked")]

    subgraph Both["Checked by init and by update"]
        Models["models/"]
        Files["models/behavioral.json, models/ownership.json, models/scope.json, models/structural.json"]
    end

    subgraph InitOnly["Checked by init only: the CODEOWNERS paths"]
        Github[".github/"]
        GhOwners[".github/CODEOWNERS"]
        TopOwners["CODEOWNERS"]
        Docs["docs/"]
        DocsOwners["docs/CODEOWNERS"]
    end

    Top --> Models --> Files
    Top --> Github --> GhOwners
    Top --> TopOwners
    Top --> Docs --> DocsOwners
```

A folder ends in `/`. Every box below the top folder is refused when it is a link.

```mermaid
flowchart TB
    accTitle: How drifter init and drifter update end, after this Epic
    accDescr: The command finds the top folder, then checks every path it would write. A symbolic link or a Windows junction, dangling or not, ends the command with the path on stderr, nothing written and exit 1. With no link it goes on as before: init's own refusals exit 1, a no-verdict code or any other error exits 2 (CLI-1), and a write exits 0.

    Start(["drifter init or drifter update"])
    Find["find the top folder"]
    Check{"a path it would write is a link?"}
    Refused(["refused: the path on stderr, nothing written, exit 1"])
    Before["as before: init's refusals exit 1, no verdict or another error exits 2, written exits 0"]

    Start --> Find --> Check
    Check -- yes --> Refused
    Check -- no --> Before
```

Models that change: `behavior.md` gains the ending "refused: a path is a link", in a table of how init and update end that replaces the one sentence at `:106`; `data-flow.md` and `models-folder.md` say in the writer rows that neither command writes through a link, and `data-flow.md`'s line under the diagram says the dotted writes never go through one. `dependency.md` is unchanged: no import moves. At level 8, `threat-model.md` and `threat-model-cli.md` record T20 as mitigated.

What a complete solution would add, and this one leaves out (the house rule "simplest solution first"; the human chose refusing every link):

- **The instant between the check and the write.** A process that swaps a path for a link after the check and before the write is not stopped. Closing it means opening each file relative to an opened folder with `O_NOFOLLOW` (`os.open` with `dir_fd`), which Windows does not offer. Only a process already running with the developer's rights can use the window; a committed repository cannot.
- **A real `docs` folder that is a link.** A repository whose `docs` is a link inside its own checkout is refused by init, even when init would write `.github/CODEOWNERS` and never touch `docs`. A complete solution checks only the CODEOWNERS path init picks, or resolves each path and accepts a link that stays inside the checkout.
- **Links that stay inside the checkout.** Every link is refused, also one from `models` to another folder of the same checkout. Resolving each path and requiring it under the top folder would allow those.
- **update's `ownership.json`.** update refuses when `models/ownership.json` is a link, though it never writes that file, because one list of the four files serves both commands (the human's decision 3).
- **Hard links.** A hard link is not a link to `is_symlink()`. git cannot commit one, so a repository cannot plant it; a local process can.

## Premises, verified

Every fact the structure rests on, checked against the disk at `6d7e7d9` before it is written here. The merge of main at `6089257` moved these `cli.py` lines and moved update into `_command` (CLI-1); the code each row names is otherwise as it was.

| Premise | How verified | Holds? |
|---|---|---|
| `_write` and `_own_models` write with `write_bytes` and never look at what sits at the path; `models.mkdir` and `path.parent.mkdir` follow a link | `Source/drifter/cli.py:113-124`, `:138-142` | yes |
| init's only guard is `exists()`, which follows a link, so a dangling link passes it | `Source/drifter/cli.py:94-97`; `Path.exists` follows links (Python docs, pathlib) | yes |
| update writes with no guard, from `regenerate_models`: structural, behavioral, and scope with `--verbosity` | `Source/drifter/cli.py:71-74`; `Source/drifter/check.py:458-477` | yes |
| init picks the first CODEOWNERS of `.github/CODEOWNERS`, `CODEOWNERS`, `docs/CODEOWNERS` that `is_file()`, or creates `.github/CODEOWNERS` | `Source/drifter/cli.py:87`, `:116` | yes |
| The four files are `MODEL_FILES` | `Source/drifter/check.py:30` | yes |
| `_models_folder` only runs `git rev-parse` and writes nothing, so calling it before the check writes nothing | `Source/drifter/cli.py:132-135` | yes |
| The project requires Python 3.12 or newer, which has `Path.is_junction()`; it returns false on a platform without junctions, so on Linux the check is `is_symlink()` | `pyproject.toml:10`; Python 3.12 docs, `pathlib.Path.is_junction` and `os.path.isjunction` ("Always return False if junctions are not supported on the current platform"), via Context7 `/python/cpython` | yes |
| `is_symlink()` is true for a dangling link | it reads the entry with `lstat`, not its target (Python docs, `Path.is_symlink`); seen red-then-green in step 1's dangling-link test | yes; the test proves it |
| `drifter check` reads regular files only | `Source/drifter/check.py:44` | yes |
| The append in `report.py` writes to the path in the runner's `GITHUB_STEP_SUMMARY` variable, which no file in the repository sets | `Source/drifter/report.py:60-64` | yes |
| The pod contract says nothing about how init or update refuse or exit; it mentions init only for the bytes it writes | `grep -n -i "init\|update\|exit" docs/contract/pod-contract.md` → `:125`, `:130`, `:133`, `:175`, `:188`, `:216`, `:222`, `:239`, `:260`, none about a refusal or an exit code; `docs/contract/pod-contract.openapi.yml:71`, `:390` | yes |
| No pytest configuration exists yet, so `[tool.pytest.ini_options]` in `pyproject.toml` is the only one | `ls pytest.ini setup.cfg tox.ini` → none; `pyproject.toml` has no `[tool.pytest` section | yes |
| CI runs plain `pytest` on Linux, so `addopts` reaches it, and today only `tests/connector/test_golden.py` (offline) and `tests/common/test_seam.py` (a schema not written) can skip | `.github/workflows/ci.yml:55`; `grep -rn "skipif\|pytest.skip" tests` | yes |
| CI has one job, so the macOS proof changes one line, `runs-on`, on a scratch branch; `macos-latest` supports symlinks for an ordinary user, and `sys.platform` there is `darwin`, so the symlink tests run and the junction test skips | `.github/workflows/ci.yml:16-17` (one job, `runs-on: ubuntu-latest`); the skip conditions test `sys.platform == "win32"` only (EPIC.md Step 1) | yes; Step 4's run shows it |
| No existing test in `tests/drifter/test_cli.py` has "link" or "junction" in its name, so line 9's `-k` selects only the new tests | `grep -n "def test_.*link\|def test_.*junction" tests/drifter/test_cli.py` → nothing | yes |
| An ordinary Windows user can make a junction with `mklink /J`, and not a symlink without Developer Mode | Microsoft's `mklink` docs; the human's decision of 2026-12-07 | yes |

## Must stay true

| ID | What must stay true | Check |
|---|---|---|
| INV-1 | The same repository version, `/models` and tool version give byte-identical models: without a link, init and update write exactly what they wrote before | `python -m pytest -q tests/drifter/test_cli.py -k "init or update"` → a last line starting `N passed`, with no `failed`; those tests are unchanged (EPIC.md Done 11) |
| T20 | No run of `drifter init` or `drifter update` writes through a link the repository commits | EPIC.md Done 8 (the six symlink tests ran in CI, on Linux), Done 17 (they ran on macOS, from a scratch branch) and Done 10 (the junction test, on Windows) |
| CLI exit codes | init and update exit 1 on a refusal, 2 with no verdict or on any other error (CLI-1), 0 when written; `drifter check` and `drifter report` keep theirs | `python -m pytest -q tests/drifter --deselect tests/drifter/test_cli.py::test_a_closed_stdout_exits_2_with_one_line` → a last line starting `N passed`, with no `failed`; the deselected test is main's, and fails on Windows (EPIC.md Done 5) |
