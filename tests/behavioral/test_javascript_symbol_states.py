import pytest

from models.behavioral_model import generate_behavioral


SOURCE = """
const States = Object.freeze({
  waiting: Symbol('waiting'),
  finished: Symbol('finished'),
  failed: Symbol('failed'),
  stopped: Symbol('stopped'),
});

class Job {
  #phase = States.waiting;

  start(register) {
    register(() => {
      this.#advance(States.finished);
      if (check()) this.#advance(States.failed);
    }, function () {
      this.#advance(States.stopped);
    });
  }

  complete() {
    this.#advance(States.finished);
    this.#advance(States.waiting);
  }

  #advance(next) {
    if (this.#phase === States.waiting) {
      this.#phase = next;
    }
  }
}
"""


def test_symbol_states_follow_private_method_calls():
    model = generate_behavioral({"job.js": SOURCE})
    values = {state["id"]: state["value"] for state in model["states"]}
    assert model["schema_version"] == 1
    assert {state["variable"] for state in model["states"]} == {"self.#phase"}
    assert {state["machine"] for state in model["states"]} == {"./job.js:Job"}
    assert len(model["transitions"]) == 2
    assert {
        (values[edge["source"]], values[edge["target"]], edge["trigger"], edge["guard"])
        for edge in model["transitions"]
    } == {
        ("waiting", "finished", "./job.js:Job.#advance", "self.#phase == 'waiting'"),
        ("waiting", "failed", "./job.js:Job.#advance", "self.#phase == 'waiting'"),
    }


@pytest.mark.parametrize(("old", "new"), [
    ("complete()", "complete(States)"),
    ("const States", "let States"),
    ("Symbol('failed')", "Symbol('finished')"),
    ("Object.freeze({", "freeze({"),
    ("=== States.waiting", "== States.waiting"),
    ("this.#phase = next;", "notify(); this.#phase = next;"),
    ("#advance(next)", "*#advance(next)"),
    ("#advance(next)", "set #advance(next)"),
])
def test_symbol_states_skip_unresolved_bindings_and_writes(old, new):
    model = generate_behavioral({"job.js": SOURCE.replace(old, new)})
    assert model["transitions"] == []


def test_symbol_states_skip_optional_and_unknown_arguments():
    source = SOURCE.replace("this.#advance(States.finished)", "this.#advance?.(States.finished)")
    source = source.replace("this.#advance(States.failed)", "this.#advance(unknown)")
    assert generate_behavioral({"job.js": source})["transitions"] == []


def test_symbol_states_keep_distinct_tables_separate():
    other = "const Other = Object.freeze({ finished: Symbol('finished') });\n"
    source = other + SOURCE.replace("this.#advance(States.finished)", "this.#advance(Other.finished)")
    model = generate_behavioral({"job.js": source})
    assert {state["value"] for state in model["states"]} == {"waiting", "failed"}
