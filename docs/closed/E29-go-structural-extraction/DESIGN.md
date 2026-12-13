# E29 design for shared extraction and Go structural support

## What the seam needs to answer

What information does a given set of files provide to both model generators, and which file failed before a verdict could be produced? A Facts snapshot associates each in-scope path with either legacy syntax or structural definitions. The snapshot holds path-tagged data for one scope. The public model files keep the existing schemas and IDs.

## Flow

1. The reader asks Git for sizes and reads only the permitted prefix of files. For each path in sorted order, it checks the deadline, decodes the text, and parses that one file. The size, encoding and syntax error order from E26 stays observable.
2. Legacy Python and JavaScript use their existing parsers. Go uses the pinned Tree-sitter grammar and the registered query to extract struct, function, receiver and parameter facts. The Go syntax tree is discarded after these facts are built.
3. Once a scope is known, the extractor assembles the snapshot. JavaScript import and export binding is resolved separately for each effective scope using the same previously parsed trees, so narrowing the scope still changes the available bindings.
4. Structural and behavioral generators share the snapshot. Structural generation projects Go definitions into the existing element kinds and applies the same verbosity rules. Legacy generator entry points still accept source dictionaries during migration.

## Limits

The first Go model describes files, structs, functions and receiver methods. Duplicate `init` declarations after the first get source-order counters. Interfaces and embedding do not create elements or inheritance edges in this slice. Package import edges belong to O3. Go behavioral inference belongs to a later change under O4.

The default scope for a repository with Go includes eligible `.go` files and applies the measured M1 exclusions and `*_test.go` to those files. Explicit scopes continue to decide every file in an existing baseline.

## Checks

| Premise | Check |
| --- | --- |
| The original Go query recognizes structs and receiver methods. | Run `python -m unittest -v tests.test_queries.QueryFiles.test_go_query_loads_and_reads_its_sample` from `docs/research/language-engine-prototype`. |
| Generators and the preview have public call paths that need the same snapshot. | Run `git grep -n 'generate_one(' -- Source` and verify the check, regeneration and models preview call sites. |
| Size and syntax failures keep their path order and the deadline is checked between parses. | Run the existing drift size and encoding tests and `tests/connector/test_deadline.py`. |
| Go is available through normal model generation and the CLI. | Run the new Go language regressions with `python -m pytest -q tests/languages/test_go.py`. |
| The registry rejects unknown captures and accounts for each top-level grammar declaration kind. | Run `python -m pytest -q tests/languages/test_go.py -k 'vocabulary or coverage'`. |
| Production Go can read the E15 corpus without failed parses. | Run `python -m pytest -q tests/languages/test_go.py -k corpus` with `DRIFTER_GO_CORPUS` pointing to the pinned Go checkouts. |
| Existing model goldens stay stable. | Run `python -m pytest -q tests/connector/test_model_golden.py`. |
