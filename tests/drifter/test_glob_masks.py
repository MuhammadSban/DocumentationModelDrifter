# checks that Glob.match, which builds masks only for the pattern's own characters, answers as the
# match that built a mask for every path character did, on every generated pair

import random

from models.common import _ANY, _LITERAL, _ONE, _STAR, Glob

# holds every special token, "/", a newline, letters and non-ASCII characters, one outside the BMP
ALPHABET = "ab/.\n*?\\é日\U0001f600"
LIMIT = 4096


class OldGlob(Glob):
    # keeps, verbatim, the match Source/models/common.py had before masks were built per pattern
    # character, as the reference
    def match(self, path: str) -> bool | None:
        if self._literal is not None:
            return True if path == self._literal else None
        n = len(path)
        full = (1 << (n + 1)) - 1
        at: dict[str, int] = {}
        for j, c in enumerate(path):
            at[c] = at.get(c, 0) | (1 << (n - j))
        slash = at.get("/", 0)
        other = full & ~slash & ~1
        row = 1
        for kind, c in reversed(self._tokens):
            if kind == _LITERAL:
                row = (row << 1) & at.get(c, 0)
            elif kind == _ONE:
                row = (row << 1) & other
            elif kind == _ANY:
                row = full & ~((row & -row) - 1) if row else 0
            elif kind == _STAR:
                seeds = (row << 1) & other
                row = row | ((((other + seeds) ^ other) | seeds) & other)
            else:
                ends = (row << 1) & slash
                if ends:
                    row = row | (full & ~((ends & -ends) - 1))
            if not row:
                return None
        return True if (row >> n) & 1 else None


def pairs(seed: int, count: int, longest_pattern: int, longest_path: int) -> list[tuple[str, str]]:
    # generates one deterministic batch of pattern and path pairs over ALPHABET, empty ones included
    rnd = random.Random(seed)
    word = lambda most: "".join(rnd.choice(ALPHABET) for _ in range(rnd.randint(0, most)))  # noqa: E731
    return [(word(longest_pattern), word(longest_path)) for _ in range(count)]


def forms(seed: int, count: int) -> list[tuple[str, str]]:
    # pairs the wildcard forms scopes use with generated paths, some up to the 4096 limit
    rnd = random.Random(seed)
    shapes = ["**/*.py", "**/*.js", "tests/**", "**/node_modules/**", "src/*/a?.py", "**", "*", "?",
              "**/", "a/**/b", "\\*\\?", "é/**/日.py", "*\U0001f600*"]
    names = ["a", "b.py", "tests", "node_modules", "é", "日.py", "x\U0001f600y", "", "a.js"]
    out = []
    for i in range(count):
        depth = rnd.randint(0, 8) if i % 10 else rnd.randint(400, 900)
        path = "/".join(rnd.choice(names) for _ in range(depth))[:LIMIT]
        out.append((rnd.choice(shapes), path))
    return out


SHORT = pairs(7, 50_000, 8, 12)
LONG = pairs(2026, 2_000, 64, 256)
WIDE = pairs(4096, 100, 64, LIMIT)
FORMS = forms(11, 5_000)


def disagreements(batch: list[tuple[str, str]]) -> list[tuple[str, str, object, object]]:
    # lists each pair where the two matches answer differently
    found = []
    for pattern, path in batch:
        want, got = OldGlob(pattern).match(path), Glob(pattern).match(path)
        if got is not want:
            found.append((pattern, path, want, got))
    return found


def test_short_pairs_match_as_before():
    assert disagreements(SHORT) == []


def test_long_pairs_match_as_before():
    assert disagreements(LONG) == []


def test_paths_up_to_the_limit_match_as_before():
    assert max(len(path) for _, path in WIDE) > 3000
    assert disagreements(WIDE) == []


def test_the_wildcard_forms_match_as_before():
    assert any(path == "" for _, path in FORMS) and max(len(path) for _, path in FORMS) > 2000
    assert sum(OldGlob(p).match(q) is True for p, q in FORMS) > 100
    assert disagreements(FORMS) == []
