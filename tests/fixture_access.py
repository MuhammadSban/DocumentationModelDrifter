# decides what a test does when a fixture repository on GitHub cannot be reached: fails in CI, skips offline (ruling D9.4)

import os
import subprocess

import pytest


def in_ci() -> bool:
    # tells whether CI is set, as GitHub Actions sets CI=true on every step
    return os.environ.get("CI", "").strip().lower() not in ("", "0", "false")


def reachable(repository: str) -> bool:
    # tells whether github.com/<owner/name> answers git ls-remote within 30 s
    url = f"https://github.com/{repository}.git"
    try:
        return subprocess.run(["git", "ls-remote", url], capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def skip_offline(repository: str) -> pytest.MarkDecorator:
    # skips only off CI when the repository is unreachable; in CI the test runs and fails on its own
    offline = not in_ci() and not reachable(repository)
    return pytest.mark.skipif(offline, reason=f"{repository} on GitHub cannot be reached, and CI is not set")
