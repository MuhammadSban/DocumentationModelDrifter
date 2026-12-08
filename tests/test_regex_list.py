# keeps every use of the re module under Source/ on a reviewed list, so no backtracking regex meets
# outside input (Epic E19, threat T31). Keyed by file and pattern; a line number is a pointer only.

import ast
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "Source"

# names re attributes that only type a value, and so run no regex
TYPE_ONLY = {"Pattern", "Match"}

# lists each reviewed use by file and pattern, with why it is safe
REVIEWED = {
    ("GitHub_Connector/analysis.py", r"^[A-Za-z0-9-]+/[A-Za-z0-9._-]+\Z"):
        "REPOSITORY: a fixed pattern, two character classes split by one slash, no nested quantifier",
    ("GitHub_Connector/analysis.py", r"^[0-9a-fA-F]{7,40}\Z"):
        "SHA: a fixed pattern, one bounded character class",
    ("GitHub_Connector/runs.py", r"^an-[0-9a-f]{32}\Z"):
        "ANALYSIS_ID: a fixed pattern, one character class of fixed length",
    ("Tester/api.py", r"^https?://[^\s?#@]+$"):
        "TARGET_URL: a fixed pattern, one character class repeated once",
    ("drifter/report.py", r"([\\`*_\[\]|])"):
        "re.sub that escapes markdown: a fixed pattern of one character, no quantifier",
}


def uses(path: Path) -> list[tuple[int, str, str | None]]:
    # finds every use of re in one file: a call or attribute on a name bound by "import re" or
    # "import re as x", or a name taken by "from re import ...", with its literal pattern if any
    tree = ast.parse(path.read_text("utf-8"))
    modules, functions = set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules |= {a.asname or a.name for a in node.names if a.name == "re"}
        elif isinstance(node, ast.ImportFrom) and node.module == "re":
            functions |= {a.asname or a.name for a in node.names}
    found, called = [], set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = None
        if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) and func.value.id in modules:
            name = func.attr
        elif isinstance(func, ast.Name) and func.id in functions:
            name = func.id
        if name is None:
            continue
        called.add(id(func))
        first = node.args[0] if node.args else None
        pattern = first.value if isinstance(first, ast.Constant) and isinstance(first.value, str) else None
        found.append((node.lineno, name, pattern))
    for node in ast.walk(tree):
        if id(node) in called:
            continue
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in modules:
            # skips a type and a flag such as DOTALL, which run no regex of their own
            if node.attr not in TYPE_ONLY and not node.attr.isupper():
                found.append((node.lineno, node.attr, None))
        elif isinstance(node, ast.Name) and node.id in functions and isinstance(node.ctx, ast.Load):
            found.append((node.lineno, node.id, None))
    return found


def test_every_use_of_re_in_source_is_reviewed():
    unlisted = []
    for path in sorted(SOURCE.rglob("*.py")):
        rel = path.relative_to(SOURCE).as_posix()
        for line, name, pattern in uses(path):
            if (rel, pattern) not in REVIEWED:
                unlisted.append(f"{rel}:{line} {name}({pattern!r})")
    assert not unlisted, "uses of re not on the reviewed list:\n" + "\n".join(unlisted)
