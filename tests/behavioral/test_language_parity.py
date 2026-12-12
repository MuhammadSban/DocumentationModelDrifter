import json
from pathlib import Path

import jsonschema
import pytest

from models.behavioral_model import generate_behavioral


PYTHON = """
class Loader:
    def request(self):
        if self.loading == False:
            self.loading = True

    def receive(self):
        if self.loading == True:
            self.loading = False


class Operation:
    def resolve(self):
        if self.state == "pending":
            self.state = "resolved"

    def reject(self):
        if self.state == "pending":
            self.state = "rejected"

    def cancel(self):
        if self.state != "pending":
            return
        self.state = "canceled"


class Connection:
    def connect(self):
        if self.state == "CONNECTING":
            self.state = "OPEN"

    def close(self):
        if self.state == "CONNECTING":
            self.state = "CLOSING"
        elif self.state == "OPEN":
            self.state = "CLOSING"

    def finish(self):
        if self.state != "CLOSING":
            return
        self.state = "CLOSED"
"""

JAVASCRIPT = """
class Loader {
  request() { if (this.loading === false) this.loading = true; }
  receive() { if (this.loading === true) this.loading = false; }
}
class Operation {
  resolve() { if (this.state === "pending") this.state = "resolved"; }
  reject() { if (this.state === "pending") this.state = "rejected"; }
  cancel() {
    if (this.state !== "pending") return;
    this.state = "canceled";
  }
}
class Connection {
  connect() { if (this.state === "CONNECTING") this.state = "OPEN"; }
  close() {
    if (this.state === "CONNECTING") this.state = "CLOSING";
    else if (this.state === "OPEN") this.state = "CLOSING";
  }
  finish() {
    if (this.state !== "CLOSING") return;
    this.state = "CLOSED";
  }
}
"""

GO = """
package parity

type Loader struct { loading bool }
type Operation struct { state string }
type Connection struct { state string }

const (
    pending = "pending"
    resolved = "resolved"
    rejected = "rejected"
    canceled = "canceled"
    connecting = "CONNECTING"
    opened = "OPEN"
    closing = "CLOSING"
    closed = `CLOSED`
)

func (l *Loader) request() { if l.loading == false { l.loading = true } }
func (l *Loader) receive() { if l.loading == true { l.loading = false } }
func (o *Operation) resolve() { if o.state == pending { o.state = resolved } }
func (o *Operation) reject() { if o.state == pending { o.state = rejected } }
func (o *Operation) cancel() {
    if o.state != pending { return }
    o.state = canceled
}
func (c *Connection) connect() { if c.state == connecting { c.state = opened } }
func (c *Connection) close() {
    if c.state == connecting { c.state = closing
    } else if c.state == opened { c.state = closing }
}
func (c *Connection) finish() {
    if c.state != closing { return }
    c.state = closed
}
"""

# Shares one directed transition set, grouped by the machine and the writing method.
EXPECTED = {
    ("Loader", "loading", "request", False, True),
    ("Loader", "loading", "receive", True, False),
    ("Operation", "state", "resolve", "pending", "resolved"),
    ("Operation", "state", "reject", "pending", "rejected"),
    ("Operation", "state", "cancel", "pending", "canceled"),
    ("Connection", "state", "connect", "CONNECTING", "OPEN"),
    ("Connection", "state", "close", "CONNECTING", "CLOSING"),
    ("Connection", "state", "close", "OPEN", "CLOSING"),
    ("Connection", "state", "finish", "CLOSING", "CLOSED"),
}

SCHEMA = Path(__file__).resolve().parents[2] / "Source" / "models" / "behavioral.schema.json"


@pytest.mark.parametrize(("path", "module", "source"), [
    ("parity.py", "parity", PYTHON),
    ("parity.js", "./parity.js", JAVASCRIPT),
    ("parity.go", "./parity.go", GO),
], ids=["python", "javascript", "go"])
def test_language_parity_matches_every_expected_transition(path, module, source):
    model = generate_behavioral({path: source})
    jsonschema.validate(model, json.loads(SCHEMA.read_text(encoding="utf-8")))
    states = {state["id"]: state for state in model["states"]}
    expected = {
        (f"{module}:{owner}", f"self.{field}", f"{module}:{owner}.{trigger}", before, after)
        for owner, field, trigger, before, after in EXPECTED
    }
    actual = set()
    for edge in model["transitions"]:
        before, after = states[edge["source"]], states[edge["target"]]
        assert edge["file"] == before["file"] == after["file"] == path
        assert before["machine"] == after["machine"]
        assert before["variable"] == after["variable"]
        assert edge["guard"] == f'{before["variable"]} == {before["value"]!r}'
        actual.add((before["machine"], before["variable"], edge["trigger"], before["value"], after["value"]))
    assert actual == expected
    assert len(model["transitions"]) == len(expected)
    assert model["schema_version"] == 2
    assert {(s["machine"], s["variable"], s["value"]) for s in states.values()} == {
        (owner, field, value)
        for owner, field, _, before, after in expected for value in (before, after)
    }


def test_go_drops_transitions_with_unresolved_state_or_receiver():
    source = """
    package parity
    const pending = "pending"
    const done = "done"
    var globalState = pending
    type Job struct { state string }
    func (j *Job) shadowed(pending string) {
        if j.state == pending { j.state = done }
    }
    func (j *Job) namedResult() (pending string) {
        if j.state == pending { j.state = done }
        return pending
    }
    func (j *Job) opaque() {
        if j.state == pending { work(j); j.state = done }
    }
    func (j *Job) rebound(other *Job) {
        j = other
        if j.state == pending { j.state = done }
    }
    func (j Job) mutateCopy() {
        if j.state == pending { j.state = done }
    }
    func changeGlobal() {
        if globalState == pending { globalState = done }
    }
    """
    assert generate_behavioral({"parity.go": source}) == {
        "schema_version": 1, "states": [], "transitions": [],
    }
