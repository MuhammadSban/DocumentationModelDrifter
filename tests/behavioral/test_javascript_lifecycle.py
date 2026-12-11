import pytest

from models.behavioral_model import generate_behavioral


SOURCE = """
const labels = ['waiting', 'running', 'stopping', 'finished'];

class Link {
  constructor(bus) {
    this._phase = Link.WAIT;
    begin(this, bus);
  }

  get phase() { return this._phase; }

  activate() { this._phase = Link.RUN; }

  finish() {
    if (!this.bus) {
      this._phase = Link.DONE;
      this.emit('finished');
      return;
    }
    this._phase = Link.DONE;
  }

  close(bus) {
    if (this.phase === Link.DONE) return;
    if (this.phase === Link.WAIT) {
      abort(this, bus);
      return;
    }
    if (this.phase === Link.STOP) return;
    this._phase = Link.STOP;
  }
}

Object.defineProperty(Link, 'WAIT', { value: labels.indexOf('waiting') });
Object.defineProperty(Link, 'RUN', { value: labels.indexOf('running') });
Object.defineProperty(Link, 'STOP', { value: labels.indexOf('stopping') });
Object.defineProperty(Link, 'DONE', { value: labels.indexOf('finished') });

function begin(link, bus) {
  bus.on('ready', () => {
    if (link.phase !== Link.WAIT) return;
    if (invalid()) {
      abort(link, bus);
      return;
    }
    link.activate();
  });
}

function abort(link, bus) {
  link._phase = Link.STOP;
  bus.once('warning', link.emit.bind(link, 'warning'));
  bus.once('finished', link.finish.bind(link));
}
"""


def observed(source):
    model = generate_behavioral({"link.js": source})
    state_values = {state["id"]: state["value"] for state in model["states"]}
    return model, {
        (state_values[edge["source"]], state_values[edge["target"]], edge["trigger"])
        for edge in model["transitions"]
    }


def test_connection_lifecycle_through_local_calls_and_callbacks():
    model, transitions = observed(SOURCE)
    assert model["schema_version"] == 1
    assert {state["machine"] for state in model["states"]} == {"./link.js:Link"}
    assert {state["variable"] for state in model["states"]} == {"self._phase"}
    assert transitions == {
        ("waiting", "running", "./link.js:Link.activate"),
        ("waiting", "stopping", "./link.js:abort"),
        ("running", "stopping", "./link.js:Link.close"),
        ("stopping", "finished", "./link.js:Link.finish"),
    }


@pytest.mark.parametrize(("source", "target", "missing"), [
    ("link.activate();", "unknown(link); link.activate();", ("waiting", "running", "./link.js:Link.activate")),
    ("link.activate();", "other.activate();", ("waiting", "running", "./link.js:Link.activate")),
    ("link.finish.bind(link)", "link.finish.bind(other)", ("stopping", "finished", "./link.js:Link.finish")),
    ("() => {", "(link) => {", ("waiting", "running", "./link.js:Link.activate")),
    ("link.activate();", "link = other; link.activate();", ("waiting", "running", "./link.js:Link.activate")),
    ("link.activate();", "if (false) link.activate();", ("waiting", "running", "./link.js:Link.activate")),
    ("abort(this, bus);", "const abort = unrelated; abort(this, bus);",
     ("waiting", "stopping", "./link.js:abort")),
])
def test_connection_lifecycle_requires_a_known_instance_and_state(source, target, missing):
    _, transitions = observed(SOURCE.replace(source, target))
    assert missing not in transitions


@pytest.mark.parametrize("mutation", ["labels.reverse();", "labels[0] = 'other';", "consume(labels);"])
def test_connection_lifecycle_skips_mutable_or_escaping_state_tables(mutation):
    _, transitions = observed(SOURCE.replace("class Link", f"{mutation}\nclass Link"))
    assert not transitions


def test_state_exclusions_keep_an_unknown_value_when_the_field_can_take_one():
    source = SOURCE.replace("  close(bus) {", "  override(value) { this['_phase'] = value; }\n\n  close(bus) {")
    _, transitions = observed(source)
    assert ("running", "stopping", "./link.js:Link.close") not in transitions
    assert ("waiting", "stopping", "./link.js:abort") in transitions
