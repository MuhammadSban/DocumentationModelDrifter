# Language rollout and REQ-02 follow-up

The final Phase 6 submission covers `v1.3.0` (`83b82fe`). This note records the language changes and their validation. The earlier `v1.2.2` evidence remains in the release history. [Release notes](../../../releases/v1.3.0.md) · [Phase 6 evidence history](history.md)

## Barshan Bhunia's contributions

Barshan developed the initial behavioral generator. The Phase 4 plan assigns him the generator, schema and goldens. LANG-2 assigns him the shared extraction path (W5-2), the language rollout and the Python migration (W5-3). O4 assigns him Python and JavaScript behavioral work and requires each new language to ship structural support before it inherits the behavioral miner. [Initial generator](https://github.com/MuhammadSban/DocumentationModelDrifter/commit/8ed6534) · [Phase 4 plan](../../../base/phase4.md) · [LANG-2](../../../decisions/RULED/LANG-2-research-before-the-tag.md) · [O4](../../../decisions/RULED/O4-behavioral-models-are-inherited.md)

| Work | Result | Evidence |
|---|---|---|
| E08 and follow-ups | Improved Python behavioral extraction and added standalone JavaScript extraction. Follow-ups covered enum values, compound guards, JavaScript property access and Boolean reducer states. | [Initial PR #66](https://github.com/MuhammadSban/DocumentationModelDrifter/pull/66) · [Closed Epic and audit](../../../closed/E08-javascript-extraction/EPIC.md) · [PR #86](https://github.com/MuhammadSban/DocumentationModelDrifter/pull/86) · [PR #87](https://github.com/MuhammadSban/DocumentationModelDrifter/pull/87) |
| E27 | Recovered three JavaScript cancellation transitions in pinned `p-cancelable` source and raised the benchmark to 5/9. | [Merged PR #104](https://github.com/MuhammadSban/DocumentationModelDrifter/pull/104) · [E27 closeout](../../../closed/E27-guarded-javascript-symbol-states/EPIC.md#audit) |
| E28 | Recovered four JavaScript connection transitions in pinned `ws` source and raised the same benchmark to 9/9 with zero extra transitions. | [Merged PR #105](https://github.com/MuhammadSban/DocumentationModelDrifter/pull/105) · [E28 closeout](../../../closed/E28-javascript-connection-lifecycle/EPIC.md#audit) |
| E29 | Added shared parse-once extraction and the Go structural adapter. | [Merged PR #106](https://github.com/MuhammadSban/DocumentationModelDrifter/pull/106) · [E29 closeout](../../../closed/E29-go-structural-extraction/EPIC.md#audit) |
| E32 | Verified 9/9 directed transition pairs with zero extras in each of Python, JavaScript and Go on the shared fixtures. | [Merged PR #110](https://github.com/MuhammadSban/DocumentationModelDrifter/pull/110) · [E32 closeout](../../../closed/E32-three-language-behavioral-parity/EPIC.md#audit) · [Parity tests](../../../../tests/behavioral/test_language_parity.py) |
| E33 | Shipped PHP, Ruby and Lua structural support in `v1.3.0`. At `32f5eea`, 260 local regression tests and all 12 pinned corpus cases passed. The regressions included the existing nine-transition fixtures for Python, JavaScript and Go. | [Merged PR #111](https://github.com/MuhammadSban/DocumentationModelDrifter/pull/111) · [E33 closeout](../../../closed/E33-wave-one-structural-parity/EPIC.md#audit) |

The `v1.3.0` rollout includes structural and behavioral modeling for Go and structural modeling for PHP, Ruby and Lua. The three O4 behavioral adapters, TypeScript, Scala and Rust in wave two, Go package nodes and import edges (O3), and the Python engine migration (O5) are outside this release's scope. [Work tracker](../../../state/WORK-ITEMS.md)

Barshan used OpenAI Codex for implementation, tests and documentation during E27–E29, E32 and E33. The release report records earlier Codex use on E08. [Phase 6 evidence history](history.md)

## REQ-02 verification

The deployed Team 15 suite for `v1.3.0` passed T-24 through T-31. Those cases verify drift and ownership findings (AC-02 and AC-11) and aligned outcomes (AC-03). The run recorded 30 passes and the three expected prose-detector skips (T-18 through T-20). [Requirements map](../../../base/requirements-to-tests.md#req-02-verification) · [Release suite result](83b82fe/t15-suite-vs-t15-system.json)

On Windows at `32f5eea`, the local pod suite and contract model goldens passed 33 pytest tests. The pod test checks the 30 individual suite passes and the three expected skips. [Pod suite test](../../../../tests/tester/test_pod_suite_in_process.py) · [Model golden tests](../../../../tests/connector/test_model_golden.py)

## Behavioral coverage on our own code

At `32f5eea` and again at `v1.3.0` (`83b82fe`), the production behavioral generator scanned 33 in-scope files under `Source/` with the default scope and produced five states and three transitions. One transition came from `GitHub_Connector/analysis.py` and two from `Tester/api.py`.

Three files illustrate the limits of the current miner. `course.py` manages session state across several fields and timer callbacks. `fetch.py` branches on a cache helper and filesystem operations. `unit_tests.py` derives outcomes from XML inside a loop. The miner produced zero states and transitions for these files. The scan counts extracted elements. Detection and false-alert rates require a labeled set of expected changes under N1. N2 tracks a future choice between generated and authored models. [Session lifecycle](../../../../Source/GitHub_Connector/course.py#L180) · [Cache path](../../../../Source/GitHub_Connector/fetch.py#L549) · [XML results](../../../../Source/Tester/unit_tests.py#L49) · [Open decisions](../../../decisions/OPEN-DECISIONS.md)
