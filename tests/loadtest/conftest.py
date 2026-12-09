# puts tools/loadtest on sys.path, so the tests import the load test's modules by name

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "loadtest"))
