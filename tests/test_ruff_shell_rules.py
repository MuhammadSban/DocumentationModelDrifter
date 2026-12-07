# checks that the repository's ruff config flags a command run through a shell (Phase 6 build order step 7.3)

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CONFIG = REPO / "pyproject.toml"


def ruff_findings(target: Path) -> list[dict]:
    # runs ruff with the repository's own config, returns its findings as JSON
    result = subprocess.run(
        [sys.executable, "-m", "ruff", "check", "--config", str(CONFIG), "--no-cache",
         "--exit-zero", "--output-format", "json", str(target)],
        capture_output=True, text=True, check=True, cwd=REPO,
    )
    return json.loads(result.stdout)


def test_shell_true_is_flagged(tmp_path: Path) -> None:
    planted = tmp_path / "planted.py"
    planted.write_text("import subprocess\n\ncmd = 'ls'\nsubprocess.run(cmd, shell=True)\n", encoding="utf-8")
    codes = [f["code"] for f in ruff_findings(planted)]
    assert "S602" in codes


def test_repository_has_no_shell_finding() -> None:
    shell = [f for f in ruff_findings(REPO) if (f["code"] or "").startswith("S")]
    assert shell == []
