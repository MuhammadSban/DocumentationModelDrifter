# times glob in a child process, so a matcher that backtracks fails at the 5 s limit instead of
# hanging CI: re holds the interpreter lock, so no timer in this process could stop it (Epic E19)

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[2] / "Source"
LIMIT = 5

# keeps threat T31's exact inputs here and nowhere else (ruling E19-c)
WORST_PATTERN = "**a**a**a**a**a*b"
WORST_PATH = "a" * 200

WORST_CASES = f"""
import json, time
from models.common import glob
cases = {{
    "T31": ({WORST_PATTERN!r}, {WORST_PATH!r}),
    "limit *a": ("*a" * 2048, "a" * 4096),
    "limit */": ("*/" * 2048, "a/" * 2048),
    "limit ?*/": ("?*/" * 1365 + "*", "ab/" * 1365 + "a"),
    "limit **/": ("**/" * 1365 + "*", "a/" * 2048),
}}
times = {{}}
for name, (pattern, path) in cases.items():
    start = time.process_time()
    matched = glob(pattern).match(path)
    times[name] = [time.process_time() - start, matched is not None, len(pattern), len(path)]
print(json.dumps(times))
"""

ORDINARY_CHECK = """
import json, random, time
from drifter.check import default_scope
from models.common import glob, literal
rnd = random.Random(2026)
letters = "abcdefghijklmnopqrstuvwxyz0123456789_-"
def name():
    return "".join(rnd.choice(letters) for _ in range(rnd.randint(1, 37))) + rnd.choice(["", ".py", ".js"])
paths = ["/".join(name() for _ in range(rnd.randint(1, 8))) for _ in range(5000)]
scope = default_scope(["a.js"])
patterns = scope["include"] + scope["exclude"] + [literal(p) for p in rnd.sample(paths, 200)]
start = time.process_time()
hits = sum(1 for path in paths for pattern in patterns if glob(pattern).match(path))
print(json.dumps({"E19-d": [time.process_time() - start, hits, len(patterns), len(paths)]}))
"""


def run_child(code: str) -> dict:
    # runs code in a child that imports this checkout's Source/, killed at LIMIT seconds. The code
    # goes in on stdin, so no traceback or CI log shows the inputs on a command line, and pytest
    # hides this frame, so its failure report does not print the code argument either
    __tracebackhide__ = True
    env ={**os.environ, "PYTHONPATH": str(SOURCE)}
    try:
        done = subprocess.run([sys.executable, "-"], input=code, capture_output=True, text=True, timeout=LIMIT, env=env)
    except subprocess.TimeoutExpired:
        done = None
    if done is None:
        pytest.fail(f"the child did not finish within the {LIMIT} s limit: glob backtracks or is too slow")
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_the_worst_cases_answer_in_under_a_second():
    times = run_child(WORST_CASES)
    slow = {name: t for name, t in times.items() if t[0] >= 1}
    assert not slow, f"over 1 s of CPU: {slow}"
    limit = {name: t for name, t in times.items() if name.startswith("limit")}
    assert all(matched and pattern == path == 4096 for _, matched, pattern, path in limit.values()), limit


def test_an_ordinary_check_answers_in_under_a_second():
    seconds, hits, patterns, paths = run_child(ORDINARY_CHECK)["E19-d"]
    assert paths == 5000 and patterns > 200 and hits > 0
    assert seconds < 1, f"E19-d took {seconds * 1000:.0f} ms of CPU for {patterns} patterns against {paths} paths"
