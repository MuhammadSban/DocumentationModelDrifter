# checks that test_golden.py fails in CI and skips offline when GitHub cannot be reached (ruling D9.4)

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# sends every https://github.com/ URL to a host that cannot resolve, through git's own config, for this child only
UNREACHABLE = {
    "GIT_CONFIG_COUNT": "1",
    "GIT_CONFIG_KEY_0": "url.https://unreachable.invalid/.insteadOf",
    "GIT_CONFIG_VALUE_0": "https://github.com/",
}


def _run_golden(ci: bool) -> subprocess.CompletedProcess:
    # runs tests/connector/test_golden.py in a child pytest with GitHub unreachable, CI set or removed
    env = {k: v for k, v in os.environ.items() if k != "CI"} | UNREACHABLE
    if ci:
        env["CI"] = "true"
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-q", "tests/connector/test_golden.py"],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=600,
    )


def test_an_unreachable_fixture_fails_in_ci():
    result = _run_golden(ci=True)

    assert result.returncode != 0, result.stdout
    assert " failed" in result.stdout, result.stdout


def test_an_unreachable_fixture_skips_off_ci():
    result = _run_golden(ci=False)

    assert result.returncode == 0, result.stdout
    assert " skipped" in result.stdout and " passed" not in result.stdout, result.stdout
