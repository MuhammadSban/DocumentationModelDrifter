# E32 design for shared transition checks

## What the seam needs to answer

Which state changes can the existing static miner justify for the nine portable fixture pairs? The answer uses the current behavioral schema. It adds no new state type or transition kind.

## Flow

1. The shared extractor parses a Go file once and reuses the same top-level definitions that structural extraction names. Before dropping its tree, it lowers supported method and function bodies into the existing statement representation, with a receiver binding where applicable.
2. The Go normalizer reads direct fields on a stable pointer receiver, named parameters, strict equality and inequality, early exits and single assignments. Recognized same-file constants resolve to literal strings or Booleans. Ambiguous values and unknown effects remain unrecognized.
3. The existing miner consumes the normalized statements and records the state pairs using the same ID scheme and structural triggers. The generic literal guard and destination rules accept Boolean values as well as strings. Version 2 already represents Boolean states.
4. CI compares exact directed pairs for the three workflows across all three languages. This detects both a missing edge and an extra one. The real-world JavaScript benchmark remains an independent check.

## Checks

| Premise | Check |
| --- | --- |
| The existing Go grammar and structural query are available. | Run `python -m pytest -q tests/languages/test_go.py -k order_conforms`. |
| The current source has one shared behavioral recording path and already supports Boolean state values. | Run `git grep -n -e 'def _record' -e 'BOOLEAN_SCHEMA_VERSION' -- Source/models/behavioral_model.py` and read the type constraint in `Source/models/behavioral.schema.json`. |
| Every equivalent fixture yields the agreed pairs and no extra pairs. | Run `python -m pytest -q tests/behavioral/test_language_parity.py`. |
| The existing pinned JavaScript workflows stay green. | Run `python docs/research/javascript_behavioral_coverage.py`. |
