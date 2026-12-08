# A crash in the CLI exits 2, never 1

Epic: `docs/closed/E17-cli-crash-exits-2/EPIC.md`

## Intended structure

One catch, in one place: `drifter.cli.main`, the entry point every subcommand goes through.

- **What is caught:** the body of `main` that runs `init`, `update` and `check` (`Source/drifter/cli.py:68-83`), with its `except DriftError` (the no-verdict JSON and exit 2) and its final `_print`, moves unchanged into a new private `_command(args)`. `main` calls it inside one `try` whose `except Exception` turns everything else into one line on stderr and exit 2. Nothing of the three commands runs outside the handler. `_print` encodes the whole answer before it writes (`:147`), so a failure to encode, such as a path that is not UTF-8 reaching the answer as a lone surrogate, leaves stdout empty. `drifter report` is dispatched before the `try` (`:66-67`) and stays outside it, as CLI-1 rules.
- **The one line:** a new private helper `_failure(exc) -> str` in `cli.py`. A `subprocess.CalledProcessError`, which the git calls that can fail a command raise (`Source/drifter/check.py:641`, `check=True`; `Source/drifter/cli.py:134`; `_email` at `:109` runs without `check` and reads a missing email as ""), gives `git failed: ` and git's own error line, decoded with `errors="replace"`: the last line starting `fatal:` or `error:`, else the last non-empty line, so a hint git prints after the error is not taken for it; anything else gives its type name and text. The line goes to `sys.stderr`, whose error handler is `backslashreplace`, so neither step can raise inside the handler. For a `BrokenPipeError` the handler also points stdout's descriptor at `os.devnull`, so Python's shutdown flush has nowhere to fail and the exit stays 2. The line is printed after `drifter: `, the prefix the CLI's other messages use (`Source/drifter/cli.py:96`, `:100`).
- **What does not move:** the core (`drifter.check`) raises as before and catches nothing new; the hosted service, which never calls `drifter.cli` (`docs/diagrams/dependency.md`, the CLI is an entry point), keeps its own 500 for a crash (T05's hosted part, step 7.10); the four `drift_error` codes and the pod contract are untouched; `init`'s two refusals keep exit 1.

Rulings carried out: CLI-1. Models that change: `behavior.md`, the CLI endings table, its report ending and its premises; `data-flow.md`, only the `cli.py` line citations of its premises `:116` and `:132`. `data-flow.md` already draws the CLI's output as "exit 0, 1 or 2", which stays true. The threat model is left to its owner (EPIC.md, Goal).

## Premises, verified

Every fact the structure rests on, checked against the disk before it is written here, at `1834b6c`.

| Premise | How verified | Holds? |
|---|---|---|
| `main` catches only `DriftError` for check, init and update | `Source/drifter/cli.py:68-79` | yes |
| A failed git call ends in a traceback and exit 1 today | in a fresh `git init` folder with one empty commit, `python -m drifter.cli check nosuchcommit` printed 24 lines ending `subprocess.CalledProcessError: Command '['git', '-C', '.', 'rev-parse', '--verify', 'nosuchcommit^{commit}']' returned non-zero exit status 128.` and exited 1; `check --repo notarepo` on a plain folder did the same | yes |
| The git calls that can fail a command raise `CalledProcessError` and keep git's stderr in it; `_email` does not raise | `Source/drifter/check.py:641` (`subprocess.run([...], input=input, capture_output=True, check=True)`); `Source/drifter/cli.py:134` (`capture_output=True, check=True`); `Source/drifter/cli.py:109` (`capture_output=True`, no `check`) | yes |
| The spec already gives exit 2 to a request that fails | `docs/base/specifications.md:568` | yes |
| The contract fixes the `drift_error` codes to four, so a git failure has no code of its own | `docs/contract/pod-contract.openapi.yml:373` (`enum: [MODELS_NOT_FOUND, INVALID_MODELS, PARSE_FAILED, FILE_TOO_LARGE]`) | yes |
| `drifter report` already treats a missing or empty answer file as no verdict, exit 2 | `docs/diagrams/behavior.md:118`; `tests/drifter/test_report.py::test_a_missing_empty_or_broken_answer_file_is_no_verdict` | yes |
| No test expects a crash to escape `cli.main` | `git grep -n "pytest.raises" -- tests/drifter/test_cli.py` prints `:1254` (`check.local_sources`, not `cli.main`) and `:1416` (`SystemExit`, argparse) only | yes |
| A committed path that is not UTF-8 makes `check` crash in `_print` today, after the whole check has run | at `a8debc5`, after `drifter init`, a blob committed at `src/bad\377.py` made `drifter check` end in `UnicodeEncodeError: ... surrogates not allowed` from `cli.py:147`, exit 1 (the design review of `a8debc5`); `Source/drifter/check.py:636` decodes paths with `surrogateescape`, `Source/models/common.py:58` writes with `ensure_ascii=False` | yes |
| ruff does not select the blind-except rule, so `except Exception` needs no `noqa` | `pyproject.toml:27` (`select = ["E4", "E7", "E9", "F", "S602", "S604", "S605"]`) | yes |

## Must stay true

| ID | What must stay true | Check |
|---|---|---|
| INV-1 | A verdict's bytes on stdout do not change: the catch adds an ending, not a field | `P tests/drifter/test_cli.py -k test_an_aligned_checkout_prints_the_answer_and_exits_0` → a last line starting `1 passed`, with no `failed` |
| INV-3 | Imports follow the module map: the change adds only the standard library's `os` | `PYTHONPATH=Source lint-imports` → a line `Contracts: 5 kept, 0 broken.` |
| CLI-1 | A crash in check, init or update exits 2 with one line on stderr and nothing on stdout; `init`'s refusals keep exit 1 | EPIC.md Done lines 9 and 10 |
