"""Compare mined transitions with hand-labeled state changes in three JavaScript workflows.

Run from a checkout with Drifter installed. Downloads one pinned source file per workflow and
passes it to the static generator. Each score counts unique source/destination pairs for the
listed state variables, excluding initialization and self-transitions.
Triggers, guards, and other state variables are outside this audit.

At generator commit 95fabcc, Redux scored 0/2 (65 lines), p-cancelable 0/3 (119 lines),
and ws 0/4 (1,388 lines), with zero extra transitions in all three. The cases were selected
to cover different state representations, so these counts describe those three workflows.
With the Boolean reducer and guarded private-method rules, Redux scores 2/2, p-cancelable 3/3,
and ws 0/4, with zero extra transitions.
The connection lifecycle rule raises ws to 4/4, for 9/9 overall with zero extra transitions.
"""

from dataclasses import dataclass
from urllib.request import urlopen

from models.behavioral_model import generate_behavioral


@dataclass(frozen=True)
class Workflow:
    name: str
    repository: str
    commit: str
    path: str
    variables: tuple[str, ...]
    expected: frozenset[tuple[str | bool, str | bool]]


REDUX = Workflow(
    "Redux async posts reducer",
    "reduxjs/redux",
    "f4b3ab9ac5370c5520d08383c5fc88e1e1c64587",
    "examples/async/src/reducers/index.js",
    ("state['isFetching']",),
    # reads REQUEST_POSTS and RECEIVE_POSTS, reducer lines 27 to 39
    frozenset({(False, True), (True, False)}),
)

WORKFLOWS = (
    REDUX,
    Workflow(
        "p-cancelable promise",
        "sindresorhus/p-cancelable",
        "5db52128b57b5d1e11b4df860b5d4257475d4071",
        "index.js",
        ("self.#state",),
        # follows resolve, reject, and cancel through the pending guard in #setState
        frozenset({("pending", "resolved"), ("pending", "rejected"), ("pending", "canceled")}),
    ),
    Workflow(
        "ws connection",
        "websockets/ws",
        "dabbdec92f4c1f1777689733d477344e3c6c2e67",
        "lib/websocket.js",
        ("self._readyState", "websocket['_readyState']"),
        # follows open, abort, close, and emitClose through the library's connection lifecycle
        frozenset({
            ("CONNECTING", "OPEN"),
            ("CONNECTING", "CLOSING"),
            ("OPEN", "CLOSING"),
            ("CLOSING", "CLOSED"),
        }),
    ),
)


def main() -> None:
    found_total = expected_total = extra_total = 0
    for workflow in WORKFLOWS:
        url = f"https://raw.githubusercontent.com/{workflow.repository}/{workflow.commit}/{workflow.path}"
        with urlopen(url, timeout=20) as response:
            source = response.read().decode("utf-8")
        model = generate_behavioral({workflow.path: source})
        values = {
            state["id"]: state["value"]
            for state in model["states"]
            if state["variable"] in workflow.variables
        }
        observed = {
            (values[edge["source"]], values[edge["target"]])
            for edge in model["transitions"]
            if edge["source"] in values and edge["target"] in values
            and values[edge["source"]] != values[edge["target"]]
        }
        found = observed & workflow.expected
        missed = workflow.expected - observed
        extra = observed - workflow.expected
        found_total += len(found)
        expected_total += len(workflow.expected)
        extra_total += len(extra)
        print(f"{workflow.name} ({len(source.splitlines())} lines)")
        print(f"  {len(set(values.values()))} scored states, {len(found)} found, {len(missed)} missed, {len(extra)} extra")
        for label, edges in (("found", found), ("missed", missed), ("extra", extra)):
            if edges:
                labels = sorted(f"{start!r} -> {end!r}" for start, end in edges)
                print(f"  {label}: {', '.join(labels)}")
    print(f"Total: {found_total}/{expected_total} expected transitions found, {extra_total} extra")


if __name__ == "__main__":
    main()
