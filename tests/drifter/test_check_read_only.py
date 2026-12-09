# checks that drifter check only reads the checkout it judges (step 9.3, REQ-03, AC-04, AC-09): refs,
# status, every worktree file and the object count are the same after an aligned and a drifted check

import subprocess
import sys
from pathlib import Path

import pytest

from drifter import cli
from read_only import snapshot

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def fixture(tmp_path_factory):
    # builds the model fixture once; its cases are tagged by label
    work = tmp_path_factory.mktemp("model-fixture") / "model"
    subprocess.run([sys.executable, str(ROOT / "scripts" / "model_fixture.py"), str(work)], check=True)
    return work


@pytest.mark.parametrize(("case", "code"), [("L8", 0), ("L2", 1)])
def test_a_check_leaves_the_checkout_unchanged(fixture, capsys, case, code):
    before = snapshot(fixture)

    assert cli.main(["check", case, "--repo", str(fixture)]) == code
    capsys.readouterr()

    assert snapshot(fixture) == before
    assert not list(fixture.rglob("l8-code-was-run.txt"))
