# Language rollout and REQ-02 follow-up

Recorded 2026-12-12. The Phase 6 report describes the `v1.2.2` release. This follow-up records the later implementation and verification for submission reference. [Phase 6 evidence history](history.md)

## Barshan Bhunia's contributions

The Phase 4 plan assigns Barshan the behavioral generator, schema and goldens. LANG-2 assigns him the shared extraction path (W5-2), the language rollout and the Python migration (W5-3). O4 assigns him Python and JavaScript behavioral work and requires each new language to ship structural support before it inherits the behavioral miner. [Phase 4 plan](../../../base/phase4.md) · [LANG-2](../../../decisions/RULED/LANG-2-research-before-the-tag.md) · [O4](../../../decisions/RULED/O4-behavioral-models-are-inherited.md)

| Work | Result | Evidence |
|---|---|---|
| E08 | Improved Python behavioral extraction and added standalone JavaScript extraction. Follow-ups expanded lifecycle and reducer coverage. | [Initial PR #66](https://github.com/MuhammadSban/DocumentationModelDrifter/pull/66) · [Closed Epic and audit](../../../closed/E08-javascript-extraction/EPIC.md) |
| E27 | Recovered three JavaScript cancellation transitions in pinned `p-cancelable` source and raised the benchmark to 5/9. | [Merged PR #104](https://github.com/MuhammadSban/DocumentationModelDrifter/pull/104) |
| E28 | Recovered four JavaScript connection transitions in pinned `ws` source and raised the same benchmark to 9/9 with zero extra transitions. | [Merged PR #105](https://github.com/MuhammadSban/DocumentationModelDrifter/pull/105) |
| E29 | Added shared parse-once extraction and the Go structural adapter. | [Merged PR #106](https://github.com/MuhammadSban/DocumentationModelDrifter/pull/106) |
| E32 | Verified 9/9 directed transition pairs with zero extras in each of Python, JavaScript and Go on the shared fixtures. | [Merged PR #110](https://github.com/MuhammadSban/DocumentationModelDrifter/pull/110) · [Parity tests](../../../../tests/behavioral/test_language_parity.py) |
| E33 | Added PHP, Ruby and Lua structural support. At `32f5eea`, 260 local regression tests and all 12 pinned corpus cases passed. The branch was local when checked on 2026-12-12. | [E33 verification](../../../epics/E33-wave-one-structural-parity/EPIC.md#local-verification) |

PHP, Ruby and Lua still need their O4 behavioral adapters. TypeScript, Scala and Rust are wave two. Go package nodes and import edges (O3) and the Python engine migration (O5) are separate work. [Work tracker](../../../state/WORK-ITEMS.md)

Barshan used OpenAI Codex for implementation, tests and documentation during E27–E29, E32 and E33. The release report records earlier Codex use on E08. [Phase 6 evidence history](history.md)

## REQ-02 verification

Drifter meets REQ-02 for model-based drift. On the deployed `v1.2.2` release, the Team 15 suite passed T-24 through T-31. Those cases verify drift and ownership findings (AC-02 and AC-11) and aligned outcomes (AC-03). The run recorded 30 passes and the three expected prose-detector skips (T-18 through T-20). [Requirements map](../../../base/requirements-to-tests.md#req-02-verification) · [Release suite result](t15-suite-vs-t15-system.json)

On Windows at `32f5eea`, the local pod suite and contract model goldens passed 33 pytest tests. The pod test checks the 30 individual suite passes and the three expected skips. [Pod suite test](../../../../tests/tester/test_pod_suite_in_process.py) · [Model golden tests](../../../../tests/connector/test_model_golden.py)

## Behavioral coverage on our own code

At `32f5eea`, the production behavioral generator scanned 33 in-scope files under `Source/` with the default scope and produced five states and three transitions. One transition came from `GitHub_Connector/analysis.py` and two from `Tester/api.py`.

Three files illustrate the limits of the current miner. `course.py` manages session state across several fields and timer callbacks. `fetch.py` branches on a cache helper and filesystem operations. `unit_tests.py` derives outcomes from XML inside a loop. The miner produced zero states and transitions for these files. N1 still calls for a broader study of detection and noise. N2 remains open. [Session lifecycle](../../../../Source/GitHub_Connector/course.py#L180) · [Cache path](../../../../Source/GitHub_Connector/fetch.py#L549) · [XML results](../../../../Source/Tester/unit_tests.py#L49) · [Open decisions](../../../decisions/OPEN-DECISIONS.md)
