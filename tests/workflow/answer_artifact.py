# checks the answer artifacts of ci.yml's self-test of drifter.yml, downloaded into one folder: exactly
# one folder per case and one file in each (only the answer is uploaded, T37), the four fields and
# within_tolerance (AC-06, REQ-04), the golden drift (INV-1) and no token in the bytes (AC-09, REQ-06).
# Run as python tests/workflow/answer_artifact.py FOLDER; it exits 1 and names each problem.

from __future__ import annotations

import json
import sys
from pathlib import Path

GOLDEN = Path(__file__).resolve().parents[2] / "docs" / "contract" / "model-golden-outputs.json"
CASES = ("L0", "L2")
KEYS = {"aligned", "structural", "behavioral", "ownership", "within_tolerance"}
TOKENS = ("ghs_", "ghp_", "gho_", "ghu_", "ghr_", "github_pat_", "x-access-token")


def problems(folder: Path) -> list[str]:
    # names each way the downloaded artifacts differ from what the self-test expects; empty means they pass
    golden = {case["case"]: case for case in json.loads(GOLDEN.read_text(encoding="utf-8"))["cases"]}
    names = {f"drifter-answer-{golden[case]['request']['commit_id']}": case for case in CASES}
    found = sorted(path.name for path in folder.iterdir() if path.is_dir()) if folder.is_dir() else []
    issues = [f"an unexpected artifact {name}" for name in found if name not in names]
    for name, case in names.items():
        if name not in found:
            issues.append(f"{case}: the artifact {name} is missing")
            continue
        files = [path for path in (folder / name).rglob("*") if path.is_file()]
        if len(files) != 1:
            issues.append(f"{case}: the artifact holds {len(files)} files, not one file")
            continue
        raw = files[0].read_bytes()
        issues += [f"{case}: the answer holds a token prefix {token}" for token in TOKENS if token.encode() in raw]
        try:
            answer = json.loads(raw)
        except ValueError:
            issues.append(f"{case}: the answer is not JSON")
            continue
        if not isinstance(answer, dict) or set(answer) != KEYS:
            issues.append(f"{case}: the answer's keys are {sorted(answer) if isinstance(answer, dict) else answer!r}")
            continue
        drift = {key: value for key, value in answer.items() if key != "within_tolerance"}
        if drift != golden[case]["expected"]["drift"]:
            issues.append(f"{case}: the answer differs from the golden drift")
    return issues


def main(argv: list[str]) -> int:
    # prints each problem and exits 1, or prints that both artifacts pass and exits 0
    issues = problems(Path(argv[0]))
    for issue in issues:
        print(f"::error::{issue}")
    if not issues:
        print(f"the answer artifacts of {', '.join(CASES)} hold the golden drift and no token")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
