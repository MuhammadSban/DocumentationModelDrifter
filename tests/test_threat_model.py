# checks that every real entry point has a row in the threat model's entry-point table

from __future__ import annotations

import ast
from pathlib import Path

from GitHub_Connector.api import app

REPO = Path(__file__).resolve().parents[1]
THREAT_MODEL = REPO / "docs" / "diagrams" / "threat-model.md"
HEADING = "### Entry points"
COLUMN = "In the code"


def real_routes() -> list[str]:
    # lists every route the one app serves, the course and tester routers included, as "METHOD path"
    return sorted(_walk(app.routes, ""))


def _walk(routes: list, prefix: str):
    # yields each route under its full path; FastAPI keeps an included router as one wrapper entry
    for route in routes:
        included = getattr(route, "original_router", None)
        if included is not None:
            yield from _walk(included.routes, prefix + route.include_context.prefix)
            continue
        # skips HEAD, which Starlette adds beside GET on its own routes
        for method in getattr(route, "methods", None) or ():
            if method != "HEAD":
                yield f"{method} {prefix}{route.path}"


def real_subcommands() -> list[str]:
    # reads the add_parser calls of drifter/cli.py, whose parser is built inside main()
    tree = ast.parse((REPO / "Source" / "drifter" / "cli.py").read_text(encoding="utf-8"))
    return sorted(
        node.args[0].value
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "add_parser"
    )


def real_workflows() -> list[str]:
    # lists the workflow files GitHub runs
    return sorted(path.name for path in (REPO / ".github" / "workflows").glob("*.y*ml"))


def table_names() -> set[str]:
    # reads the "In the code" column of the table under "### Entry points", without the backticks
    lines = THREAT_MODEL.read_text(encoding="utf-8").split(HEADING, 1)[1].splitlines()
    rows = []
    for line in lines[1:]:
        if line.startswith("|"):
            rows.append([cell.strip() for cell in line.strip().strip("|").split("|")])
        elif rows:
            break
    column = rows[0].index(COLUMN)
    return {row[column].strip("`") for row in rows[2:]}


def without_a_row(routes: list[str], subcommands: list[str], workflows: list[str]) -> list[str]:
    # names each entry point the table lacks: a route as "METHOD path", a subcommand as
    # "drifter NAME", a workflow as ".github/workflows/FILE"
    names = (
        routes
        + [f"drifter {name}" for name in subcommands]
        + [f".github/workflows/{name}" for name in workflows]
    )
    listed = table_names()
    return [name for name in names if name not in listed]


def test_every_real_entry_point_has_a_row() -> None:
    assert real_routes() and real_subcommands() and real_workflows()
    assert without_a_row(real_routes(), real_subcommands(), real_workflows()) == []


def test_a_new_route_without_a_row_is_reported() -> None:
    fake = "POST /system/not-in-the-threat-model"
    assert without_a_row(real_routes() + [fake], real_subcommands(), real_workflows()) == [fake]
