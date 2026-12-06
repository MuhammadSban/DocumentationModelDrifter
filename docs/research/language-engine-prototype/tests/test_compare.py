# checks the comparison of the template with generate_structural: it passes at the pinned commit, and it can fail

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
PINNED = "3d27a4f17aa867dae859441370b41714c67d7496"


def compare(*arguments: str) -> subprocess.CompletedProcess:
    # runs the comparison as a user does, from the prototype's folder
    return subprocess.run(
        [sys.executable, "compare_python.py", *arguments], cwd=HERE, capture_output=True, text=True
    )


class Comparison(unittest.TestCase):
    def test_the_comparison_passes_at_the_pinned_commit(self):
        result = compare()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        last = result.stdout.strip().splitlines()[-2:]
        self.assertEqual(last[0], f"commit: {PINNED}")
        self.assertRegex(last[1], r"^(\d+) of \1 elements identical$")

    def test_a_broken_python_scm_is_reported_as_a_mismatch(self):
        query = (HERE / "queries" / "python.scm").read_text(encoding="utf-8")
        self.assertIn(' "async"? @async', query)
        with tempfile.TemporaryDirectory() as folder:
            broken = Path(folder) / "python.scm"
            broken.write_text(query.replace(' "async"? @async', ""), encoding="utf-8")
            result = compare("--query", str(broken))
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("mismatch: ", result.stdout)
        self.assertNotRegex(result.stdout, r"(\d+) of \1 elements identical")
