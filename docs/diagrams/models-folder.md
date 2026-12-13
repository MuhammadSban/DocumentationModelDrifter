# The /models folder

Question: which four files does `/models` hold, and what does each contain?

Every model file shares one layout: sorted keys, 2-space indent, LF, one trailing newline, lists sorted by id, no line numbers (spec §3.2). Structural, behavioral and ownership also carry a `schema_version`; scope.json has none (SCOPE-1). Each file's shape is checked against its `Source/models/` schema. Structural follows `docs/base/structure.md`. Behavioral follows `docs/base/behavioral.md`. Ownership is checked, never regenerated.

```mermaid
classDiagram
    accTitle: The four files in /models
    accDescr: scope.json picks which files feed the structural and behavioral generators. structural.json holds nodes and edges, behavioral.json states and transitions, ownership.json an ordered list of rules.

    class scope["scope.json"] {
        picks generator input, sets model parameters
        include: committed source patterns or defaults selected by init
        exclude: language-specific test, fixture and vendor patterns for a new scope
        verbosity: 1 to 4, absent means 4
        volatility: 1 to 4, absent means 1, a check parameter
        defaults written by init
        patterns: mapping-v1.1.yaml glob, at most 4096 characters
        schema: scope.schema.json, shape only
        levels checked against PARAMETERS in check.py
    }
    class structural["structural.json"] {
        what exists, how parts relate
        nodes: id, kind, file
        kinds: module, class, function, method
        functions and methods: async, decorators, params
        how much of it: scope.json verbosity
        edges: id, kind, source, target, file
        edge kinds: imports, inherits
        settled in structure.md
        schema: structural.schema.json
    }
    class behavioral["behavioral.json"] {
        what may happen, in what order
        states: id, kind, file, machine, variable, value
        transitions: id, kind, file, source, target, trigger, guard
        string or Boolean values of supported variables
        settled in behavioral.md
        schema: behavioral.schema.json
    }
    class ownership["ownership.json"] {
        who may change what
        rules: pattern, owners, in order
        first match wins
        no match: open to anyone
        every path, scope ignored
        rename judged at its old path
        patterns: mapping-v1.1.yaml glob, at most 4096 characters
        schema: ownership.schema.json
    }

    scope ..> structural : picks the files for
    scope ..> behavioral : picks the files for
```

## The verbosity ladder

For a repository without a committed scope, `init` starts with `**/*.py` and excludes `tests/**`.
It adds the JavaScript extensions (`.js`, `.mjs`, `.cjs`, `.jsx`) or a Go, PHP, Ruby, or Lua pattern
when eligible files are present. The new scope includes the corresponding exclusions for tests,
fixtures, or vendored code. A committed scope, including `{}` and its legacy defaults, is used
as supplied. See [the scope specification](../base/specifications.md#32-the-three-models-and-the-system-model) for the exact patterns.

`scope.json`'s `verbosity` says how much of the code `structural.json` describes. Each level keeps everything the level below it keeps, so a level is a subset of the one above. An absent key means 4, which is what the generator wrote before the parameter existed, so a repository that declares none holds byte-identical models. `drifter init --verbosity` sets it before the first model is generated; afterwards `drifter update --verbosity` changes it, regenerating at the new level and making it the baseline.

The console's models page previews any level without committing one, and says which level it is drawing and which the repository commits. The console previews a volatility level the same way: it frames the page under its own two sliders, one per parameter, and asks for it with `panel=off` so that the sliders are the only control. Rendered to a file by `python -m Frontend.model_viewer`, where there is no server to ask for another level, the page names the level the folder's own `scope.json` declares.

**Change the level with `drifter update --verbosity`, which is one commit.** It writes the new level into `scope.json` and regenerates at it together, so the commit that carries both is aligned. Editing `scope.json` by hand and then running `update` without the flag does **not** work the same way: `update` reads the scope **committed at the commit**, not the working tree, so it regenerates at the old level and leaves the repository in drift. That trap is why the flag exists (verified by hand, 2026-11-22). Without the flag `update` writes the two models and leaves `scope.json` exactly as it was, as it always has.

| Level | Name | `structural.json` holds | Answers |
|---|---|---|---|
| 1 | Overview | the 6 most connected `module` nodes, and the `imports` edges between them | which parts depend on which |
| 2 | Types | up to 12 modules and 8 classes, the most connected of each, with the `imports` and `inherits` edges between kept nodes | plus: which types extend which |
| 3 | Members | up to 20 modules, 15 classes, 20 functions and 20 methods, with no `async`, `decorators` or `params` | plus: what each type and module offers |
| 4 | Full | every node and edge, with `async`, `decorators` and `params` | plus: the signature of each one |

The caps are `BUDGETS` in `Source/models/structural_model.py`. Each kind is ranked by how many edges touch a node across the whole model, most first, with the id breaking ties, so a level's nodes are a subset of the level above. A kind with fewer nodes than its cap keeps them all. The only edges are `imports` and `inherits`, so functions and methods touch none, and their cap keeps the first 20 of each by id.

Level 3 is why `structural.schema.json` holds three node variants and not two: a member named without its signature is neither a `plainNode`, whose `kind` is `class` or `module`, nor a `functionNode`, which requires all three attributes, so it is a `memberNode`. The variant is additive, so `schema_version` stays 1. Behavioral has no ladder: it emits every state and transition at every level while row N2 is unruled. Ownership has none either, being checked and never regenerated. The seam's side of this is "Generation parameters" in `model-seam.md`; the design is `docs/closed/E02-model-parameters/DESIGN.md`.

## Volatility

`scope.json`'s `volatility` is a check parameter: it changes how the check judges the differences it finds, never which differences it finds or what a generator emits. It says how many changed elements one model may carry and stay within tolerance, each model counted on its own.

| Level | Name | Changed elements tolerated per model |
|---|---|---|
| 1 | Exact | 0, the default: any difference is drift |
| 2 | Light | 3 |
| 3 | Moderate | 9 |
| 4 | Loose | 29 |

Every difference is still listed at every level, and `aligned` is false whenever one is listed (VOL-1); the level decides only `within_tolerance`, which `drifter check` prints beside the four fields and takes its exit code from. An ownership violation is never tolerated. An absent key means 1, and a value outside 1 to 4 is `INVALID_MODELS`. No command sets a new volatility value: a person edits it by hand. `drifter init` leaves it out of a new scope and preserves it when reusing a committed scope. The levels are `TOLERATED` in `Source/drifter/check.py`.

## Who writes /models

| Writer | structural.json, behavioral.json | ownership.json, scope.json |
|---|---|---|
| `drifter check`, `POST /system/analyze` | regenerated in memory, never written | read only |
| `drifter init` | written from the code at the commit, using its committed scope when present or the new-repository defaults | written: ownership proposed from all history, scope reused or defaulted, with the CLI verbosity level. Existing include/exclude patterns and volatility are preserved. The admin rule comes first in `ownership.json`, naming the runner's git `user.email` the first rules admin, and init appends `/models/` and that email to CODEOWNERS (OWN-5); with no email set it writes nothing and exits 1. With any of the four files present it writes nothing and exits 1, unless `--force`; `--force` replaces all four, hand edits included. When `models`, one of its four files, `.github`, `docs` or a CODEOWNERS path is a symbolic link or a Windows junction, it writes nothing and exits 1, also with `--force` |
| `drifter update` | rewritten from the code, with the committed `scope.json`, or at the level its `--verbosity` gives | `scope.json` read, and rewritten with the new level only when `--verbosity` is given; `ownership.json` untouched. When `models` or one of its four files is a symbolic link or a Windows junction, it writes nothing and exits 1 |
| `POST /system/generate` | returned in the response as `drifter init` would write them; nothing is written or saved | the same |
| a person | not by hand: a hand edit that does not match the code is listed on every check and makes `aligned` false at every level; `drifter check` exits 1 on it at the default volatility, 1 (Exact), and at a higher level once the model carries more changes than that level tolerates | edited by hand |
