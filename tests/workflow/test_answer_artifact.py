# checks the checker that ci.yml's self-test runs on drifter.yml's answer artifacts: one file per case,
# the four fields and within_tolerance (AC-06), the golden drift (INV-1) and no token (AC-09)

import json
import shutil

import answer_artifact
import pytest

GOLDEN = {case["case"]: case for case in json.loads(answer_artifact.GOLDEN.read_text(encoding="utf-8"))["cases"]}


@pytest.fixture
def artifacts(tmp_path):
    # lays out the two artifacts as download-artifact does, each answer equal to its golden drift
    for case in answer_artifact.CASES:
        drift = GOLDEN[case]["expected"]["drift"]
        folder = tmp_path / f"drifter-answer-{GOLDEN[case]['request']['commit_id']}"
        folder.mkdir()
        answer = {**drift, "within_tolerance": drift["aligned"]}
        (folder / "drifter-answer.json").write_text(json.dumps(answer, indent=2), encoding="utf-8")
    return tmp_path


def _file(folder, case):
    # returns the answer file of one case
    return folder / f"drifter-answer-{GOLDEN[case]['request']['commit_id']}" / "drifter-answer.json"


def test_the_golden_answers_pass(artifacts):
    assert answer_artifact.CASES == ("L0", "L2")
    assert answer_artifact.problems(artifacts) == []


def test_a_token_in_the_answer_is_reported(artifacts):
    path = _file(artifacts, "L2")
    path.write_text(path.read_text(encoding="utf-8").replace("src/audit.py", "ghs_" + "a" * 36), encoding="utf-8")
    assert any("token" in problem for problem in answer_artifact.problems(artifacts))


def test_a_second_file_is_reported(artifacts):
    (_file(artifacts, "L0").parent / ".git-credentials").write_text("x", encoding="utf-8")
    assert any("one file" in problem for problem in answer_artifact.problems(artifacts))


def test_a_missing_case_is_reported(artifacts):
    shutil.rmtree(_file(artifacts, "L2").parent)
    assert any("L2" in problem and "missing" in problem for problem in answer_artifact.problems(artifacts))


def test_a_wrong_drift_is_reported(artifacts):
    path = _file(artifacts, "L0")
    answer = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps({**answer, "aligned": False}), encoding="utf-8")
    assert any("golden" in problem for problem in answer_artifact.problems(artifacts))


def test_a_missing_key_is_reported(artifacts):
    path = _file(artifacts, "L2")
    answer = json.loads(path.read_text(encoding="utf-8"))
    del answer["within_tolerance"]
    path.write_text(json.dumps(answer), encoding="utf-8")
    assert any("keys" in problem for problem in answer_artifact.problems(artifacts))
