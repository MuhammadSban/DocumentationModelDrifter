import textwrap
from pathlib import Path

import pytest

from models.behavioral_model import generate_behavioral


def mine(body, method=False, asynchronous=False):
    # reads snippets without executing their state changes, calls or context managers
    signature = ("async " if asynchronous else "") + "def step("
    signature += ("self, " if method else "") + "state, session, guard, logger):\n"
    source = signature + textwrap.indent(body, "    ")
    if method:
        source = "class Order:\n" + textwrap.indent(source, "    ")
    return generate_behavioral({"flow.py": source})


@pytest.mark.parametrize("variable,method", [
    ("session['state']", False),
    ('session["state"]', False),
    ("session['meta']['state']", False),
    ("self.data['state']", True),
    ("self['state']", True),
])
def test_literal_dictionary_states_keep_their_machine(variable, method):
    model = mine(f"if {variable} == 'open':\n    {variable} = 'paid'\n", method=method)
    assert len(model["transitions"]) == 1
    normalized = variable.replace('"', "'")
    assert {state["variable"] for state in model["states"]} == {normalized}
    assert {state["machine"] for state in model["states"]} == {"flow:Order" if method else "flow:step"}
    assert {state["value"] for state in model["states"]} == {"open", "paid"}


@pytest.mark.parametrize("body", [
    "if state != 'open':\n    return\nstate = 'paid'\n",
    "if 'open' != state:\n    return\nstate = 'paid'\n",
    "if not (state == 'open'):\n    return\nstate = 'paid'\n",
    "if state != 'open':\n    raise ValueError()\nstate = 'paid'\n",
    "if state != 'open':\n    with guard:\n        return\nstate = 'paid'\n",
    "if state != 'open':\n    if guard:\n        return\n    else:\n        raise ValueError()\nstate = 'paid'\n",
])
def test_exit_guards_supply_the_fallthrough_state(body):
    model = mine(body)
    assert len(model["transitions"]) == 1
    assert model["transitions"][0]["guard"] == "state == 'open'"
    assert {state["value"] for state in model["states"]} == {"open", "paid"}


@pytest.mark.parametrize("statement", [
    "print(state)",
    "log('moving')",
    "logger.info('moving', extra={'state': state})",
    "logging.warning('moving')",
    "print(f'moving {state}')",
    "note = 1",
])
def test_observational_statements_allow_a_transition(statement):
    model = mine(f"if state == 'open':\n    {statement}\n    state = 'paid'\n")
    assert len(model["transitions"]) == 1


@pytest.mark.parametrize("body,asynchronous", [
    ("with guard:\n    if state == 'open':\n        state = 'paid'\n", False),
    ("if state == 'open':\n    with guard:\n        state = 'paid'\n", False),
    ("async with guard:\n    if state == 'open':\n        state = 'paid'\n", True),
])
def test_context_blocks_expose_supported_state_changes(body, asynchronous):
    assert len(mine(body, asynchronous=asynchronous)["transitions"]) == 1


@pytest.mark.parametrize("statement", [
    "mutate()",
    "print(mutate())",
    "logger.info('moving', extra=mutate())",
    "print((state := 'cancelled'))",
    "print(await mutate())",
    "state = lookup()",
    "state = 10",
    "if guard:\n    mutate()",
    "return",
])
def test_effects_and_unknown_destinations_stop_the_transition(statement):
    body = "if state == 'open':\n" + textwrap.indent(statement, "    ") + "\n    state = 'paid'\n"
    assert mine(body, asynchronous=True)["transitions"] == []


@pytest.mark.parametrize("prefix", [
    "return\n",
    "raise ValueError()\n",
    "if guard:\n    return\nelse:\n    return\n",
])
def test_obviously_unreachable_state_changes_are_ignored(prefix):
    assert mine(prefix + "if state == 'open':\n    state = 'paid'\n")["transitions"] == []


def test_context_manager_may_suppress_an_exception():
    body = "if state != 'open':\n    with guard:\n        raise ValueError()\nstate = 'paid'\n"
    assert mine(body)["transitions"] == []


def test_rebinding_the_dictionary_invalidates_its_guard():
    body = "if session['state'] == 'open':\n    session = None\n    session['state'] = 'paid'\n"
    assert mine(body)["transitions"] == []


def test_rebinding_self_invalidates_its_guard():
    body = "if self.status == 'open':\n    self = None\n    self.status = 'paid'\n"
    assert mine(body, method=True)["transitions"] == []


def state_changes(model):
    values = {state["id"]: state["value"] for state in model["states"]}
    return [(values[edge["source"]], values[edge["target"]]) for edge in model["transitions"]]


@pytest.mark.parametrize("path,source", [
    pytest.param("refund.py", textwrap.dedent("""\
        def refund(session, authorized):
            if session['state'] == 'paid' and CONDITION:
                BEFORE_WRITE
                session['state'] = 'refunded'
        """), id="python"),
    pytest.param("refund.js", textwrap.dedent("""\
        function refund(session, authorized) {
            if (CONDITION && 'paid' === session.state) {
                BEFORE_WRITE;
                session.state = 'refunded';
            }
        }
        """), id="javascript"),
])
@pytest.mark.parametrize("condition,before_write,expected_guards", [
    pytest.param("authorized", "", ["session['state'] == 'paid' and authorized"], id="named-condition"),
    pytest.param("can_refund(session)", "", [], id="call-in-condition"),
    pytest.param("authorized", "mutate(session)", [], id="call-before-write"),
])
def test_compound_guard_has_python_javascript_parity(path, source, condition, before_write, expected_guards):
    source = source.replace("CONDITION", condition).replace("BEFORE_WRITE", before_write)
    model = generate_behavioral({path: source})
    assert state_changes(model) == ([("paid", "refunded")] if expected_guards else [])
    assert {state["value"] for state in model["states"]} == ({"paid", "refunded"} if expected_guards else set())
    assert [edge["guard"] for edge in model["transitions"]] == expected_guards


@pytest.mark.parametrize("other_guard,expected", [
    ("state == 'paid' and override", "state == 'paid' and (authorized or override)"),
    ("state == 'paid'", "state == 'paid'"),
])
def test_same_transition_keeps_both_compound_guard_routes(other_guard, expected):
    model = generate_behavioral({"refund.py": textwrap.dedent(f"""\
        def refund(state, authorized, override):
            if state == 'paid' and authorized:
                state = 'refunded'
            elif {other_guard}:
                state = 'refunded'
        """)})
    assert state_changes(model) == [("paid", "refunded")]
    assert model["transitions"][0]["guard"] == expected


def test_model_includes_both_steps_of_the_tester_session():
    path = "Source/Tester/api.py"
    source = (Path(__file__).resolve().parents[2] / path).read_text(encoding="utf-8")
    model = generate_behavioral({path: source})
    assert set(state_changes(model)) == {("ready", "running"), ("running", "done")}
    assert len(model["transitions"]) == 2
    assert {state["value"] for state in model["states"]} == {"ready", "running", "done"}


@pytest.mark.parametrize("path,trigger,source", [
    pytest.param("session.py", "session:run_session", textwrap.dedent("""\
        def run_session(session):
            if session['state'] != 'ready':
                return
            session['state'] = 'running'
            try:
                work(WORK_ARGUMENT)
            except Exception:
                session['state'] = 'CAUGHT_STATE'
                return
            session['state'] = 'done'
        """), id="python"),
    pytest.param("session.js", "./session.js:run_session", textwrap.dedent("""\
        function run_session(session) {
            if (session['state'] !== 'ready') return;
            session['state'] = 'running';
            try {
                work(WORK_ARGUMENT);
            } catch (error) {
                session['state'] = 'CAUGHT_STATE';
                return;
            }
            session['state'] = 'done';
        }
        """), id="javascript"),
])
@pytest.mark.parametrize("work_argument,caught_state,expected", [
    pytest.param(
        "session['target_url']", "done", [("ready", "running"), ("running", "done")],
        id="shared-completion",
    ),
    pytest.param(
        "session['target_url']", "failed", [("ready", "running"), ("running", "done"), ("running", "failed")],
        id="distinct-exception-state",
    ),
    pytest.param("session", "done", [("ready", "running")], id="whole-session-exposed"),
])
def test_session_lifecycle_has_python_javascript_parity(path, trigger, source, work_argument, caught_state, expected):
    source = source.replace("WORK_ARGUMENT", work_argument).replace("CAUGHT_STATE", caught_state)
    model = generate_behavioral({path: source})
    changes = state_changes(model)
    assert sorted(changes) == expected
    expected_states = {value for edge in expected for value in edge}
    assert sorted(state["value"] for state in model["states"]) == sorted(expected_states)
    assert {state["machine"] for state in model["states"]} == {trigger}
    assert {state["variable"] for state in model["states"]} == {"session['state']"}
    for (before, _), edge in zip(changes, model["transitions"], strict=True):
        assert edge["file"] == path
        assert edge["trigger"] == trigger
        assert edge["guard"] == f"session['state'] == {before!r}"


@pytest.mark.parametrize("call,expected", [
    ("work(session['items'])", {("running", "failed"), ("running", "done")}),
    ("work(session)", set()),
])
def test_try_paths_keep_a_state_only_when_its_slot_is_unexposed(call, expected):
    model = mine(
        "if session['state'] != 'ready':\n"
        "    return\n"
        "session['state'] = 'running'\n"
        "try:\n"
        f"    result = {call}\n"
        "except ValueError:\n"
        "    session['state'] = 'failed'\n"
        "    return\n"
        "session.update(result=result, state='done')\n"
    )
    assert set(state_changes(model)) == {("ready", "running")} | expected


def test_hosted_analysis_enum_transition_keeps_the_limit_guard():
    root = Path(__file__).resolve().parents[2]
    paths = ("Source/GitHub_Connector/analysis.py", "Source/GitHub_Connector/schemas.py")
    model = generate_behavioral({path: (root / path).read_text(encoding="utf-8") for path in paths})
    assert state_changes(model) == [("SUCCESS", "ERROR")]
    assert {state["variable"] for state in model["states"]} == {"status"}
    edge, = model["transitions"]
    assert edge["trigger"] == "Source.GitHub_Connector.analysis:_analyze"
    assert edge["guard"] == "len(changes) > limit"


ENUMS = """\
from enum import Enum as Base

class Status(str, Base):
    READY = "ready"
    DONE = "done"
    COMPUTED = make()

class Other(str, Base):
    DONE = "done"
"""


@pytest.mark.parametrize("imports, enum_ref", [
    ("from .enums import Status as Phase", "Phase"),
    ("from . import enums as kinds", "kinds.Status"),
    ("import pkg.enums", "pkg.enums.Status"),
])
def test_enum_initializers_resolve_imported_names(imports, enum_ref):
    source = (
        f"{imports}\n"
        "def run(flag):\n"
        f"    status: str = {enum_ref}.READY\n"
        "    if flag:\n"
        f"        status = {enum_ref}.DONE\n"
    )
    model = generate_behavioral({"src/pkg/enums.py": ENUMS, "src/pkg/flow.py": source})
    assert state_changes(model) == [("ready", "done")]


@pytest.mark.parametrize("parameters, between, guard, destination", [
    ("flag", "", "flag", "Status.COMPUTED"),
    ("flag", "", "flag", "Other.DONE"),
    ("flag, Status", "", "flag", "Status.DONE"),
    ("flag", "    status = fetch()\n", "flag", "Status.DONE"),
    ("flag", "", "False", "Status.DONE"),
])
def test_enum_branch_rejects_uncertain_source_or_destination(parameters, between, guard, destination):
    source = (
        f"def run({parameters}):\n"
        "    status = Status.READY\n"
        f"{between}"
        f"    if {guard}:\n"
        f"        status = {destination}\n"
    )
    model = generate_behavioral({"flow.py": ENUMS + source})
    assert model["states"] == model["transitions"] == []
