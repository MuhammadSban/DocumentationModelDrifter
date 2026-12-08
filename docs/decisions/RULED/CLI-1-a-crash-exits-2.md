# CLI-1: Is it a defect that drifter check, init and update end with a traceback and exit 1 on a git failure?

ID: CLI-1 · Date: 2026-12-07 · Supersedes: none

Filed by the human. Agents cite this ruling by its ID and act on it as written.

## Ruling

Yes, it is a defect, and the fix covers every unexpected error, not only git's. In `drifter check`, `drifter init` and `drifter update`, an error that is not a `drift_error` (a git call that fails, such as an unknown commit or a folder that is no checkout; a `RecursionError`; any other exception) prints one line to stderr that names what failed, prints nothing to stdout, and exits 2, the no-verdict code. This carries out build order step 7.8 for the CLI: it closes threat T32 and the CLI's part of T05. `drifter init`'s two refusals, a models file that exists without `--force` and no git `user.email`, keep exit 1. The pod contract does not change.

## Forecloses

Not: leaving it (option 1): a crash must never read as drift.
Not: exit 1 with a clearer message: the exit code is what CI and `drifter report` read.
Not: a new `drift_error` code, or any JSON on stdout, for these errors: the contract's four codes stay as they are.
Not: changing `drifter report`, or the hosted service's answer to a crash (T05's hosted part is step 7.10).
Not: moving `drifter init`'s refusals to exit 2.

## Context

`drifter check`, `init` and `update` caught only a `drift_error`, so a failed git call or any other crash ended in a Python traceback and exit 1, the code for drift, while spec §5.2 gives 2 to "a request that fails". The options were 1 leave it, 2 catch the git failure, print one line and exit 2; the threat model (T32, T05) widened 2 to every unexpected error. Detail: `docs/decisions/OPEN-DECISIONS.md`, row CLI-1, and `docs/diagrams/threat-model.md`, T05 and T32.
