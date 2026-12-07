# checks the comparison of the template's edges with generate_structural's: it passes at the pinned commit, and it can fail

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
PINNED = "3d27a4f17aa867dae859441370b41714c67d7496"


def compare(*arguments: str) -> subprocess.CompletedProcess:
    # runs the edge comparison as a user does, from the prototype's folder
    return subprocess.run(
        [sys.executable, "compare_python_edges.py", *arguments], cwd=HERE, capture_output=True, text=True
    )


class EdgeComparison(unittest.TestCase):
    def test_the_edge_comparison_passes_at_the_pinned_commit(self):
        result = compare()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        last = result.stdout.strip().splitlines()[-2:]
        self.assertEqual(last[0], f"commit: {PINNED}")
        self.assertRegex(last[1], r"^(\d+) of \1 edges identical$")
        self.assertIn("baseline edges: 154 (152 imports, 2 inherits)", result.stdout)

    def test_a_broken_python_scm_is_reported_as_an_unmatched_edge(self):
        query = (HERE / "queries" / "python.scm").read_text(encoding="utf-8")
        self.assertIn("[(identifier) (attribute)] @inherits", query)
        with tempfile.TemporaryDirectory() as folder:
            broken = Path(folder) / "python.scm"
            broken.write_text(query.replace("[(identifier) (attribute)] @inherits", "[(identifier) (attribute)]"), encoding="utf-8")
            result = compare("--query", str(broken))
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("bindings: missing inherits:", result.stdout)
        self.assertNotRegex(result.stdout, r"(\d+) of \1 edges identical")
