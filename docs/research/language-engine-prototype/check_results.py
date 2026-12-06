# runs each measurement command again and checks that RESULTS.md holds its output word for word, so the
# numbers the decision brief quotes are the numbers the scripts print; --blocks prints the outputs instead

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

# names the measurement commands; bench.py is left out, its timings differ on every run
COMMANDS = (
    ("m1.py",),
    ("duplicates.py",),
    ("duplicates.py", "--typescript"),
    ("go_imports.py",),
    ("compare_python_edges.py",),
    ("compare_python.py",),
)


def run(command: tuple[str, ...]) -> str:
    # runs one command in the prototype's folder and returns what it prints, with plain line ends
    result = subprocess.run(
        [sys.executable, *command], cwd=HERE, capture_output=True, encoding="utf-8",
        env={**os.environ, "PYTHONUTF8": "1"}, check=True,
    )  # fmt: skip
    return "\n".join(line.rstrip() for line in result.stdout.strip().splitlines())


def main() -> int:
    if sys.argv[1:] == ["--blocks"]:
        for command in COMMANDS:
            print(f"`python {' '.join(command)}`\n\n```\n{run(command)}\n```\n")
        return 0
    path = HERE / "RESULTS.md"
    results = path.read_text(encoding="utf-8").replace("\r\n", "\n") if path.exists() else ""
    missing = 0
    for command in COMMANDS:
        held = f"```\n{run(command)}\n```" in results
        missing += not held
        print(f"python {' '.join(command)}: {'held' if held else 'NOT in RESULTS.md'}", flush=True)
    if missing:
        print(f"RESULTS.md lacks the output of {missing} of {len(COMMANDS)} commands")
        return 1
    print(f"RESULTS.md holds the output of {len(COMMANDS)} commands")
    return 0


if __name__ == "__main__":
    sys.exit(main())
