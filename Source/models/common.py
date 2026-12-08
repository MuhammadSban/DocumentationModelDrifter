# shares what every model generator needs: parsing the in-scope files and writing a model file

from __future__ import annotations

import ast
import json
import re
import warnings
from functools import lru_cache

JAVASCRIPT_EXTENSIONS = (".js", ".mjs", ".cjs", ".jsx")


class ParseFailed(Exception):
    # reports invalid in-scope source, the spec's PARSE_FAILED (3.2, 5.2)
    code = "PARSE_FAILED"

    def __init__(self, path: str, line: int | None, reason: str):
        self.path = path
        self.line = line
        self.reason = reason
        where = f"{path}, line {line}" if line else path
        super().__init__(f"{where}: {reason}")


def parse_files(files: dict[str, str]) -> dict[str, ast.Module]:
    # parses every file (repo-relative path -> text) before any model is built, so one bad file
    # fails the whole check; returns the trees by path, in path order
    trees = {}
    javascript = False
    for path in sorted(files):
        try:
            if path.endswith(JAVASCRIPT_EXTENSIONS):
                from models.javascript_model import parse_javascript

                trees[path] = parse_javascript(path, files[path])
                javascript = True
                continue
            # silences SyntaxWarning, a warning is not a parse failure
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                trees[path] = ast.parse(files[path], filename=path)
        except SyntaxError as exc:
            raise ParseFailed(path, exc.lineno, exc.msg) from None
        except ValueError as exc:
            # catches source ast cannot read at all, such as a null byte
            raise ParseFailed(path, None, str(exc)) from None
    if javascript:
        from models.javascript_model import lower_javascript

        trees.update(lower_javascript(trees))
    return trees


def write_model(model: dict) -> str:
    # renders a model in the spec's layout (3.2): sorted keys, 2-space indent, non-ASCII as is,
    # LF line endings and one trailing newline
    return json.dumps(model, sort_keys=True, indent=2, ensure_ascii=False) + "\n"


def literal(path: str) -> str:
    # escapes a path for glob, so a pattern made from it matches that path only
    return "".join("\\" + c if c in "\\*?" else c for c in path)


# names the five kinds of token a pattern is cut into
_LITERAL, _ONE, _STAR, _ANY, _FOLDERS = range(5)


class Glob:
    # matches one pattern without a regex, so a hostile pattern cannot backtrack (threat T31). It
    # fills a table of "can the tokens from here on match the path from here on?", one row per
    # token from the last back, each row one integer: bit i stands for path position len(path) - i,
    # so bit 0 is the end of the path. Time is at most len(pattern) x (len(path) + 1) cells.

    def __init__(self, pattern: str):
        # cuts the pattern into tokens in the old glob's order of precedence
        tokens, i = [], 0
        while i < len(pattern):
            if pattern[i] == "\\" and i + 1 < len(pattern):
                tokens.append((_LITERAL, pattern[i + 1]))
                i += 2
            elif pattern.startswith("**/", i):
                tokens.append((_FOLDERS, ""))
                i += 3
            elif pattern.startswith("**", i):
                tokens.append((_ANY, ""))
                i += 2
            elif pattern[i] == "*":
                tokens.append((_STAR, ""))
                i += 1
            elif pattern[i] == "?":
                tokens.append((_ONE, ""))
                i += 1
            else:
                tokens.append((_LITERAL, pattern[i]))
                i += 1
        self._tokens = tokens
        # keeps the unescaped text of a pattern with no wildcard, which matches by string equality
        literal = all(kind == _LITERAL for kind, _ in tokens)
        self._literal = "".join(c for _, c in tokens) if literal else None

    def match(self, path: str) -> bool | None:
        # answers True or None, never False, as re's match did, since in_scope tests "is not None"
        if self._literal is not None:
            return True if path == self._literal else None
        n = len(path)
        # sets bits 0 to n, every position a row can hold
        full = (1 << (n + 1)) - 1
        at: dict[str, int] = {}
        for j, c in enumerate(path):
            # marks bit n - j in c's mask, the position where c stands
            at[c] = at.get(c, 0) | (1 << (n - j))
        slash = at.get("/", 0)
        # keeps the bits of every character that is not "/", the end of the path excluded
        other = full & ~slash & ~1
        # starts from the row below the last token: only the end of the path matches no tokens
        row = 1
        for kind, c in reversed(self._tokens):
            if kind == _LITERAL:
                # shifts the row one place and keeps the positions where c stands, a literal consumes c
                row = (row << 1) & at.get(c, 0)
            elif kind == _ONE:
                # shifts the row one place and keeps the positions of a non-"/" character
                row = (row << 1) & other
            elif kind == _ANY:
                # sets every bit from the row's lowest set bit up, "**" takes any text before a match
                row = full & ~((row & -row) - 1) if row else 0
            elif kind == _STAR:
                # moves each set bit one place up onto a non-"/" character, the seeds "*" grows from
                seeds = (row << 1) & other
                # carries each seed up through its run of non-"/" bits; the XOR keeps the bits the
                # carry passed, the OR restores a second seed the carry cleared, the AND drops the "/"
                row = row | ((((other + seeds) ^ other) | seeds) & other)
            else:
                # moves each set bit one place up and keeps it where a "/" stands, the end of a folder
                ends = (row << 1) & slash
                if ends:
                    # sets every bit from the lowest folder end up, "**/" takes any folders before it
                    row = row | (full & ~((ends & -ends) - 1))
            if not row:
                return None
        # reads bit n, position 0, so the match is anchored at both ends
        return True if (row >> n) & 1 else None


@lru_cache(maxsize=256)
def glob(pattern: str) -> re.Pattern:
    # turns a POSIX glob into a regex: "**/" is zero or more folders, "**" anything, "*" one
    # segment's text, "?" one character, a backslash makes the next character literal. The one matcher
    # scope.json, ownership rules and mapping-v1.1.yaml share, so a pattern means the same thing
    # in all three (phase4.md Q3)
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
