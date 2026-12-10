import json
from pathlib import Path

import jsonschema
import pytest

from models.behavioral_model import generate_behavioral
from models.common import write_model


REDUCER = """
const feed = (snapshot = { loading: false, items: [] }, event) => {
  switch (event.type) {
    case INVALIDATE:
      return { ...snapshot, stale: true }
    case LOAD:
      return { ...snapshot, loading: true }
    case LOADED:
      return { ...snapshot, loading: false, items: event.items }
    default:
      return snapshot
  }
}
"""


def edges(model):
    values = {state["id"]: state["value"] for state in model["states"]}
    return {(values[edge["source"]], values[edge["target"]], edge["guard"]) for edge in model["transitions"]}


def test_reducer_boolean_edges_follow_action_branches():
    model = json.loads(write_model(generate_behavioral({"feed.js": REDUCER})))
    assert model["schema_version"] == 2
    assert edges(model) == {
        (False, True, "event.type === LOAD"), (True, False, "event.type === LOADED"),
    }
    assert all(type(state["value"]) is bool for state in model["states"])
    assert {state["variable"] for state in model["states"]} == {"snapshot['loading']"}
    assert {edge["trigger"] for edge in model["transitions"]} == {"./feed.js:feed"}
    schema = Path(__file__).resolve().parents[2] / "Source/models/behavioral.schema.json"
    validator = jsonschema.Draft202012Validator(json.loads(schema.read_text(encoding="utf-8")))
    validator.validate(model)
    assert not validator.is_valid({**model, "schema_version": 1})


def test_reducer_boolean_edges_keep_string_state_ids():
    string_source = """function change(state) { if (state === 'true') state = 'false'; }"""
    files = {"string.js": string_source}
    strings = generate_behavioral(files)
    mixed = generate_behavioral({**files, "feed.js": REDUCER})
    assert strings["schema_version"] == 1
    assert mixed["schema_version"] == 2
    assert [state for state in mixed["states"] if state["file"] == "string.js"] == strings["states"]
    assert {json.loads(state["id"].split(":", 1)[1])[-1] for state in mixed["states"]} == {
        True, False, "true", "false",
    }


def test_reducer_boolean_edges_keep_all_actions_for_one_edge():
    source = REDUCER.replace("case LOAD:", "case RETRY:\n      return { ...snapshot, loading: true }\n    case LOAD:")
    assert edges(generate_behavioral({"feed.js": source})) == {
        (False, True, "event.type === LOAD || event.type === RETRY"),
        (True, False, "event.type === LOADED"),
    }


@pytest.mark.parametrize("old,new", [
    ("loading: false, items: []", 'loading: "false", items: []'),
    ("loading: false, items: []", "loading: false, items: event.items"),
    ("loading: true", 'loading: "true"'),
    ("loading: true", "loading: 1"),
    ("loading: true", "loading: true, ...extra"),
    ("loading: true", "loading: true, [otherKey]: false"),
    ("loading: true", "loading: true, items: mutate(snapshot)"),
    ("case LOADED:", "case LOAD:"),
    ("case LOADED:", "case snapshot:"),
    ("return snapshot", "return replacement"),
])
def test_reducer_boolean_edges_skip_unresolved_updates(old, new):
    model = generate_behavioral({"feed.js": REDUCER.replace(old, new)})
    assert model == {"schema_version": 1, "states": [], "transitions": []}


def test_reducer_boolean_edges_need_a_reachable_value_change():
    source = REDUCER.replace("loading: true", "loading: false")
    assert edges(generate_behavioral({"feed.js": source})) == set()


def test_reducer_boolean_edges_follow_initial_state_and_literal_destinations():
    source = REDUCER.replace("loading: false, items: event.items", "items: event.items")
    assert edges(generate_behavioral({"feed.js": source})) == {(False, True, "event.type === LOAD")}
