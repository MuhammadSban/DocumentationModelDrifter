# checks that the linear-time Glob gives the old regex glob's answer on every generated pair (Epic E19)

import random
import re
from functools import lru_cache

from models.common import Glob, glob

# holds every special token, a newline and two letters, so each meaning of a pattern is exercised
ALPHABET = "ab/.\n*?\\"


@lru_cache(maxsize=256)
def old_glob(pattern: str) -> re.Pattern:
    # copies, verbatim, the regex glob that Source/models/common.py had before E19, as the oracle
    out, i = [], 0
    while i < len(pattern):
        if pattern[i] == "\\" and i + 1 < len(pattern):
            out.append(re.escape(pattern[i + 1]))
            i += 2
        elif pattern.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pattern.startswith("**", i):
            out.append(".*")
            i += 2
        elif pattern[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pattern[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pattern[i]))
            i += 1
    # compiles with DOTALL, so ".*" crosses a newline, which git allows in a file name
    return re.compile("".join(out) + r"\Z", re.DOTALL)


def pairs(seed: int, count: int, longest_pattern: int, longest_path: int) -> list[tuple[str, str]]:
    # generates one deterministic batch of pattern and path pairs over ALPHABET
    rnd = random.Random(seed)
    word = lambda most: "".join(rnd.choice(ALPHABET) for _ in range(rnd.randint(0, most)))  # noqa: E731
    return [(word(longest_pattern), word(longest_path)) for _ in range(count)]


SHORT = pairs(19, 50_000, 8, 12)
LONG = pairs(1964, 10_000, 64, 256)


def disagreements(batch: list[tuple[str, str]]) -> list[tuple[str, str, bool, object]]:
    # lists each pair where Glob and the oracle answer differently, or Glob answers other than True or None
    found = []
    for pattern, path in batch:
        want = old_glob(pattern).match(path) is not None
        got = Glob(pattern).match(path)
        if got not in (True, None) or (got is True) != want:
            found.append((pattern, path, want, got))
    return found


def test_the_matcher_agrees_on_short_pairs():
    found = disagreements(SHORT)
    assert not found, f"{len(found)} of {len(SHORT)} short pairs disagree, the first: {found[:5]!r}"


def test_the_matcher_agrees_on_long_pairs():
    found = disagreements(LONG)
    assert not found, f"{len(found)} of {len(LONG)} long pairs disagree, the first: {found[:5]!r}"


def test_the_oracle_is_the_live_glob():
    # proves the copy is faithful while the old glob still exists; deleted with it in Step 2
    differ = [p for p, _ in SHORT + LONG if old_glob(p).pattern != glob(p).pattern]
    assert not differ, f"{len(differ)} patterns build a different regex, the first: {differ[:5]!r}"
