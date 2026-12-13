# Wave-one structural adapter design

Epic `docs/closed/E33-wave-one-structural-parity/EPIC.md`

## Intended structure

Register `.php`, `.rb` and `.lua` in the shared extractor. Pin each grammar in the service and CLI install inputs and locks. Start from the E14 queries and verify their captures against the production vocabulary and the chosen grammar. Retain definition and supported relationship facts from one parse per file. Resolve relationships against the effective scope. Keep `structural.json` on its current schema and use path-based IDs for the new languages. New scopes may include eligible files for each adapter. Existing repositories keep their committed patterns.

PHP uses named classes, interfaces, functions and methods, with literal local includes and inheritance where unambiguous. Ruby uses named classes and methods within their lexical modules, with literal `require_relative`, unambiguous inheritance and O1's class-method distinction. Lua uses functions and named table methods with stable owner names. Its literal dotted `require` paths create an edge when they resolve to a unique file in scope. Cover these rules in conformance and drift goldens.

The prototype measured two PHP parse failures in the pinned WordPress checkout. Verify the chosen parser against those cases and the full pinned corpus. O2 requires a syntax failure for any unreadable in-scope file. Any explicit test scope exclusions for a known fixture need a recorded path and reason. Each step records the corpus check and uses the language's native source syntax.

Update the source lists in `data-flow.md`, the dispatch description in `model-seam.md` and the extraction responsibilities in `dependency.md` alongside the relevant adapter. Both the CLI and hosted service use the same read and extraction path.

## Behavioral follow-up

After the E33 structural release, add one behavioral adapter per language to the shared miner. Start each adapter with a native version of the existing nine-transition fixture, using PHP `$this`, Ruby instance variables or Lua's table receiver. Compare the exact transition pairs, trigger IDs, state types and guards. Each language gets a passing implementation commit with its fixtures. Exercise unresolved writes or calls in the same step so the fixture checks both missed and extra transitions.

Wave two adds TypeScript, Scala and Rust. O3's Go package graph, the Python migration under W5-3 and O5, and the N1 experiment and N2 decision remain tracked separately. Record results in the Phase 6 evidence once the code and checks land.

## Premises, verified

| Premise | How verified | Holds? |
| --- | --- | --- |
| The extractor has a registered parser path and supports the same parsed inputs across both models. | `Source/models/extraction.py:43` and `:113` | Yes |
| Prototype queries and native structural samples exist for the three languages. | `git ls-files docs/research/language-engine-prototype/queries docs/research/language-engine-prototype/samples` | Yes |
| The pinned reference corpus records PHP syntax gaps and has no post-scope parse failures for Ruby or Lua at the measured pins. | `docs/research/language-engine-prototype/RESULTS.md` under O2 | Yes |
| The behavioral fixture checks a shared set of nine transitions and rejects extra output for Python, JavaScript and Go. | `tests/behavioral/test_language_parity.py:117` and `:137` | Yes |

## Must stay true

| ID | What must stay true | Check |
| --- | --- | --- |
| INV-1 | The same in-scope source and tool version produce deterministic model bytes. | Existing connector goldens and new language conformance and ordering checks. |
| INV-3 | Extraction and generators stay in the models layer. | `lint-imports` in CI. |
| O1 and O2 | IDs remain unique and syntax errors fail the check with the affected file. | Per-language structural guards and invalid-source fixtures. |
| O4 | Behavioral adapters use the shared miner after their structural release. | Existing E32 parity regression for E33 and exact fixture checks for each new language in the behavioral follow-up. |
