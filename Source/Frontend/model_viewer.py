# shows a repository's models on one page, rendered from the loader's data structure
#
#   PYTHONPATH=Source python -m Frontend.model_viewer <models-dir> [-o page.html]
#
# the page is static HTML. Its two scripts are the Mermaid import that draws the diagrams and, on
# a served page only, the few lines that remember the parameters panel's stop in the reader's own
# browser; the panel itself is a GET form and needs neither. Rendered to a file there is no server
# to ask for another level, so the panel is read-only and the page asks the network for Mermaid
# alone.

from __future__ import annotations

import argparse
import sys
from collections import Counter
from html import escape
from pathlib import Path

from Frontend.model_drift import Verdict
from models.ownership_model import WINDOW
from models.common import glob
from models.structural_model import FULL, MEMBERS, OVERVIEW, TYPES
from Frontend.model_loader import (
    BEHAVIORAL_FILE,
    BehavioralModel,
    OWNERSHIP_FILE,
    SCOPE_FILE,
    STRUCTURAL_FILE,
    Models,
    Node,
    OwnershipModel,
    OwnershipRule,
    Scope,
    State,
    StructuralModel,
    Transition,
    load_models,
)

# the categorical palette's eight slots, in the fixed order that validates in both modes
# (dataviz references/palette.md). A ninth contributor and beyond share one neutral slot:
# a hue is never generated or cycled, and colour only reinforces the name in each heading.
OWNER_SLOTS = 8

# caps the state machines drawn, the rest counted: a page of fifty lifecycles answers nothing
MACHINE_SLOTS = 8

# names each verbosity level for the parameters panel, in ladder order: a name, then what that
# level adds to the one below it. Each says what it answers rather than how big it is, so a reader
# picks the question they have and not a size.
LEVEL_NAMES = {
    OVERVIEW: ("Overview", "the packages and the imports between them"),
    TYPES: ("Types", "adds the classes, and what extends what"),
    MEMBERS: ("Members", "adds the functions and methods each one offers"),
    FULL: ("Full", "adds every signature"),
}

# caps the staggered entrance, so a page of forty contributors does not open for two seconds
STAGGER_STEPS = 8

# draws the diagrams in the browser, pinned so the same model always draws the same picture;
# docs/diagrams/render.py pins the same major for the PNGs it makes of the hand-drawn diagrams
MERMAID = "https://cdn.jsdelivr.net/npm/mermaid@11.4.1/dist/mermaid.esm.min.mjs"

# the one stylesheet, beside this module, read at render time and inlined so a saved page needs
# nothing beside it (Source/Frontend/app.css)
STYLE = (Path(__file__).resolve().parent / "app.css").read_text(encoding="utf-8")


def render(
    models: Models,
    verdict: Verdict | None = None,
    *,
    derived: bool = False,
    drawn_level: int = FULL,
    committed_level: int = FULL,
    route: str | None = None,
    repository: str | None = None,
    commit_id: str | None = None,
    panel: bool = True,
    drawn_volatility: int = 1,
    committed_volatility: int = 1,
    errors: dict[str, str] | None = None,
) -> str:
    # renders the standalone page: the shell, the models, and the script that draws them.
    # route is where the parameters panel submits to, which only a served page has: rendered to a
    # file there is no server behind it, so the panel is shown read-only instead of offering a
    # control that would do nothing. panel False leaves the stops out and keeps the note, for the
    # console, which frames this page under a verbosity slider of its own.
    return (
        "<!doctype html>\n"
        '<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '<meta name="color-scheme" content="light dark">\n'
        '<meta name="theme-color" content="#eceef2" media="(prefers-color-scheme: light)">\n'
        '<meta name="theme-color" content="#0f1216" media="(prefers-color-scheme: dark)">\n'
        "<title>Models</title>\n"
        f"<style>{STYLE}</style>\n</head>\n<body>\n<main>\n"
        + fragment(
            models,
            verdict,
            derived=derived,
            drawn_level=drawn_level,
            committed_level=committed_level,
            route=route,
            repository=repository,
            commit_id=commit_id,
            panel=panel,
            errors=errors,
        )
        + "\n</main>\n"
        + _script()
        + _remember(route, panel)
        + _report_level(drawn_level, committed_level, drawn_volatility, committed_volatility)
        + "\n</body>\n</html>\n"
    )


def fragment(
    models: Models,
    verdict: Verdict | None = None,
    *,
    derived: bool = False,
    drawn_level: int = FULL,
    committed_level: int = FULL,
    route: str | None = None,
    repository: str | None = None,
    commit_id: str | None = None,
    panel: bool = True,
    errors: dict[str, str] | None = None,
) -> str:
    # renders the models alone, without a page around them, so the console can put them inside
    # its own shell: the parameters panel, then one panel per model, in the order a reader meets them.
    # A model whose file is in errors is drawn as that error, where the model would be (PAGE-1).
    errors = errors or {}
    sections = [
        _failed("Structural", errors[STRUCTURAL_FILE]) if STRUCTURAL_FILE in errors
        else _structural(models.structural, verdict, drawn_level),
        _failed("Behavioral", errors[BEHAVIORAL_FILE]) if BEHAVIORAL_FILE in errors
        else _behavioral(models.behavioral, verdict),
        _failed("Ownership", errors[OWNERSHIP_FILE]) if OWNERSHIP_FILE in errors
        else _ownership(models.ownership, models.scope, verdict, derived=derived),
    ]
    return (
        f'<div class="top">\n<h1>Models</h1>\n<p class="mono">{escape(models.source)}</p>\n'
        f"{_compared(verdict)}</div>\n"
        + _parameters(drawn_level, committed_level, route, repository, commit_id, panel)
        + "\n".join(sections)
    )


def _compared(verdict: Verdict | None) -> str:
    # says which two commits the drift check compared, or why it reached no answer, so a page
    # without a verdict is never read as a page whose models are in step
    if verdict is None:
        return ""
    if verdict.base is None or verdict.note:
        reason = verdict.note or f"{verdict.head[:7]} has no earlier commit to compare with"
        return f'<p class="note">Not checked for drift — {escape(reason)}</p>\n'
    return (
        f'<p class="note">Drift checked by regenerating each model at '
        f'<code>{escape(verdict.base[:7])}</code> and <code>{escape(verdict.head[:7])}</code> '
        "and comparing them whole.</p>\n"
    )


def _parameters(
    drawn: int, committed: int, route: str | None, repository: str | None, commit_id: str | None,
    panel: bool = True,
) -> str:
    # the model parameters panel: one stop per verbosity level, and what the level means for what
    # the reader is looking at. A GET form, so changing the level needs no script at all: the page
    # is asked for again at the new level and the server regenerates. Without a route there is no
    # server behind the page, so the stops are shown disabled and the panel says how to change it.
    # the console carries its own slider in the Models tab, so a framed page is asked for the note
    # alone: two controls for one value, one of them scrolled out of sight, is worse than one
    if not panel:
        return (
            '<section class="panel params">\n<h2>Parameters</h2>\n'
            f"{_levels_note(drawn, committed, True)}</section>\n"
        )
    served = route is not None and repository is not None and commit_id is not None
    stops = "".join(
        f'<label class="stop{" on" if level == drawn else ""}">'
        f'<input type="radio" name="verbosity" value="{level}"'
        f'{" checked" if level == drawn else ""}{"" if served else " disabled"}>'
        f"<span><b>{escape(name)}</b>"
        f'<span class="of"> {escape(adds)}</span></span></label>'
        for level, (name, adds) in LEVEL_NAMES.items()
    )
    if route is not None and repository is not None and commit_id is not None:
        body = (
            f'<form class="stops" method="get" action="{escape(route)}">'
            f'<input type="hidden" name="repository" value="{escape(repository)}">'
            f'<input type="hidden" name="commit_id" value="{escape(commit_id)}">'
            f"{stops}"
            '<button type="submit">Show</button></form>'
        )
    else:
        body = f'<div class="stops">{stops}</div>'
    return (
        '<section class="panel params">\n<h2>Parameters</h2>\n'
        '<p class="question">How much of the code should these models describe?</p>\n'
        f"{body}\n{_levels_note(drawn, committed, served)}</section>\n"
    )


def _levels_note(drawn: int, committed: int, served: bool) -> str:
    # separates the level being drawn from the level the repository commits. A preview read as the
    # real check is the one way this panel could mislead, so, like _provenance, it never goes
    # unmarked: the chips compare the drawn level with itself, and the check uses the committed one.
    drawn_name = LEVEL_NAMES.get(drawn, (str(drawn), ""))[0]
    committed_name = LEVEL_NAMES.get(committed, (str(committed), ""))[0]
    if not served:
        return (
            f'<p class="note">Showing level {drawn} of {len(LEVEL_NAMES)}, {escape(drawn_name)}, '
            "which is what this folder's models hold. To change it, run "
            f"<code>drifter update --verbosity {drawn}</code> with the level you want, which "
            "rewrites <code>models/scope.json</code> and the models together.</p>\n"
        )
    if drawn == committed:
        return (
            f'<p class="note">Showing level {drawn} of {len(LEVEL_NAMES)}, '
            f"{escape(drawn_name)}, which is the level this repository commits.</p>\n"
        )
    return (
        f'<p class="note">Showing level {drawn} of {len(LEVEL_NAMES)}, {escape(drawn_name)}, as a '
        f"preview. This repository commits level {committed}, {escape(committed_name)}, and that "
        "is the level <code>drifter check</code> uses. The drift chips below compare level "
        f"{drawn} with level {drawn}, so they describe this preview and not the check. Previewing "
        "changes nothing in the repository: to commit this level, run "
        f"<code>drifter update --verbosity {drawn}</code>, which rewrites "
        "<code>models/scope.json</code> and the models together.</p>\n"
    )


def _report_level(drawn: int, committed: int, drawn_vol: int = 1, committed_vol: int = 1) -> str:
    # tells whoever framed this page which levels it drew and which the repository commits, for
    # both parameters, so the console's sliders can start where the repository is and name a
    # preview as one. Four integers and no secret, so the target origin is not narrowed; a page
    # nobody framed posts to itself and nothing listens.
    return (
        "\n<script>\n"
        "try { if (parent !== window) parent.postMessage("
        f'{{ drifter: "level", drawn: {drawn}, committed: {committed},'
        f' drawnVolatility: {drawn_vol}, committedVolatility: {committed_vol} }}, "*"); }}\n'
        "catch (e) { /* a frame that will not take a message is not worth failing the page for */ }\n"
        "</script>"
    )


def _remember(route: str | None, panel: bool = True) -> str:
    # remembers the reader's stop in their own browser, so the panel opens where they left it. The
    # page's one script besides Mermaid, and the only part of the panel that needs one: losing it
    # costs the memory and nothing else. Wrapped in try and catch, since a private window or
    # blocked storage makes every one of these calls throw. With no panel of its own there is no
    # stop to remember and the console holds the level instead, so this script is left out.
    if route is None or not panel:
        return ""
    return (
        "\n<script>\n"
        "(() => {\n"
        '  const form = document.querySelector(".params form");\n'
        "  if (!form) return;\n"
        '  const KEY = "models.verbosity";\n'
        '  const url = new URL(location.href);\n'
        "  try {\n"
        # no level in the URL: the reader arrived without asking, so their remembered stop is
        # offered by reloading once at it. The guard stops that reload looping.
        '    const kept = localStorage.getItem(KEY);\n'
        '    if (!url.searchParams.has("verbosity") && kept) {\n'
        '      url.searchParams.set("verbosity", kept);\n'
        "      location.replace(url);\n"
        "      return;\n"
        "    }\n"
        "  } catch (e) { /* private window or blocked storage: no memory, panel still works */ }\n"
        '  form.addEventListener("submit", () => {\n'
        '    const picked = form.querySelector("input[name=verbosity]:checked");\n'
        "    try {\n"
        "      if (picked) localStorage.setItem(KEY, picked.value);\n"
        "    } catch (e) { /* nothing to do: the form still submits */ }\n"
        "  });\n"
        "})();\n"
        "</script>"
    )


def _provenance(derived: bool) -> str:
    # separates ownership the repository declared from ownership mined for it. A proposal read as
    # a declaration is the one way this panel could mislead, so it never goes unmarked.
    if not derived:
        return ""
    return (
        '<p class="note">Mined from this repository\'s history: it has committed no '
        "<code>models/ownership.json</code>, so these are the authors who last changed each file, "
        f"over their {WINDOW} most recent commits. A proposal to correct by hand, like a first "
        "CODEOWNERS file, and not ownership this repository has declared.</p>\n"
    )


def _chip(model: str, verdict: Verdict | None) -> str:
    # marks one model with the naive check's answer: changed since the commit before, unchanged,
    # or not checked, which is its own state and not a quiet pass
    if verdict is None:
        return ""
    if model not in verdict.changed:
        return '<span class="chip idle">not checked</span>'
    if verdict.changed[model]:
        return '<span class="chip warn">drifted from previous commit</span>'
    return '<span class="chip ok">same as previous commit</span>'


def _structural(
    model: StructuralModel | None, verdict: Verdict | None = None, level: int = FULL
) -> str:
    # shows the code as two models, each answering one question and holding only what that
    # question needs (docs/agents/modeling.md): which parts depend on which, and which types
    # extend which. Everything the question does not need is counted, never drawn, so a diagram
    # carries a shape instead of a grid of facts.
    #
    # The level leads the counts, because the packages diagram is the same at every one of them:
    # it is drawn from module nodes and imports edges, which no level drops. Without the level
    # said plainly, the top of this panel looks identical at Overview and at Full, and a reader
    # concludes the setting does nothing.
    if model is None:
        return _missing("Structural", STRUCTURAL_FILE)
    kinds = Counter(node.kind for node in model.nodes)
    name = LEVEL_NAMES.get(level, (str(level), ""))[0]
    meta = [
        f"verbosity <b>{level} of {len(LEVEL_NAMES)}, {escape(name)}</b>",
        f"schema_version <b>{escape(str(model.schema_version))}</b>",
        *(
            f"<b>{kinds[kind]}</b> {_plural(kinds[kind], kind)}"
            for kind in ("module", "class", "function", "method")
            if kinds[kind]
        ),
        f"<b>{len(model.edges)}</b> {_plural(len(model.edges), 'edge')}",
    ]
    body = _components(model, level) + _classes(model)
    return _panel("Structural", meta, body, _chip("structural", verdict))


def _components(model: StructuralModel, level: int = FULL) -> str:
    # the component model, split so that each picture runs down the page instead of across it:
    # one diagram of the packages and the imports between them, then one small diagram per
    # package of the imports inside it. A layered layout turns fan-out into width, so one
    # diagram of every module is unreadable however large it is drawn; two scales are legible.
    edges = [edge for edge in model.edges if edge.kind == "imports"]
    folder = {
        node.id: _folder(node.file) for node in model.nodes if node.kind == "module"
    }
    pairs = [(folder[e.source], folder[e.target]) for e in edges if e.source in folder and e.target in folder]
    across = Counter(pair for pair in pairs if pair[0] != pair[1])
    inside: dict[str, list[tuple[str, str]]] = {}
    for edge in edges:
        if folder.get(edge.source) and folder.get(edge.source) == folder.get(edge.target):
            inside.setdefault(folder[edge.source], []).append((edge.source, edge.target))
    drawn = {end for pair in across for end in pair} | set(inside)
    if not edges:
        return _figure(
            "Packages",
            "Which parts of this repository depend on which?",
            None,
            f"No module imports another module of this repository, so there is nothing to draw. "
            f"All {len(folder)} {_plural(len(folder), 'module')} stand alone.",
        )
    if level == OVERVIEW:
        # Overview answers which parts depend on which and stops there: one picture of the
        # packages, and a line saying what the levels above add rather than drawing it
        inside_count = len({m for pairs in inside.values() for pair in pairs for m in pair})
        return _packages(across, folder) + _figure(
            "Modules in each package",
            "Inside one package, which module depends on which?",
            None,
            f"Not drawn at Overview. {inside_count} "
            f"{_plural(inside_count, 'module')} import another module of their own folder; "
            "raise verbosity to Types to see them, and the classes with them.",
        )
    return _packages(across, folder) + _insides(inside, folder, drawn)


def _packages(across: Counter, folder: dict[str, str]) -> str:
    # the folders and the imports between them, each arrow carrying how many there are, so the
    # whole repository's shape is one small picture
    if not across:
        return _figure(
            "Packages",
            "Which packages depend on which?",
            None,
            "No package imports another, so every import stays inside its own folder.",
        )
    names = sorted({end for pair in across for end in pair})
    ids = {name: f"p{n}" for n, name in enumerate(names)}
    lines = [
        "flowchart TB",
        "    accTitle: Which packages depend on which",
        "    accDescr: Each box is a folder of this repository. Each arrow runs from the folder "
        "that imports to the folder it imports, labelled with how many of its modules do so.",
    ]
    lines += [f'    {ids[name]}["{name}"]' for name in names]
    lines += [
        f"    {ids[source]} -->|{count}| {ids[target]}"
        for (source, target), count in sorted(across.items())
    ]
    alone = len({f for f in folder.values()}) - len(names)
    return _figure(
        "Packages",
        "Which packages depend on which?",
        "\n".join(lines),
        f"{alone} {_plural(alone, 'package')} left out, importing no other package."
        if alone > 0
        else "",
    )


def _insides(
    inside: dict[str, list[tuple[str, str]]], folder: dict[str, str], drawn: set[str]
) -> str:
    # one diagram per package, holding only the modules that import each other inside it, so
    # each picture is a handful of boxes rather than the whole repository
    if not inside:
        return ""
    figures = []
    for name, pairs in sorted(inside.items()):
        modules = sorted({end for pair in pairs for end in pair})
        ids = {module: f"m{n}" for n, module in enumerate(modules)}
        lines = [
            "flowchart TB",
            f"    accTitle: The imports inside {name}",
            "    accDescr: Each box is a module of this folder. Each arrow runs from the module "
            "that imports to the module it imports.",
        ]
        lines += [f'    {ids[module]}["{_short(module)}"]' for module in modules]
        lines += [f"    {ids[source]} --> {ids[target]}" for source, target in sorted(pairs)]
        figures.append(
            f'<p class="caption mono">{escape(name)}</p>'
            f'<div class="figure"><pre class="mermaid">{escape(chr(10).join(lines))}</pre></div>'
            f'<details class="source"><summary>Mermaid source</summary>'
            f"<pre>{escape(chr(10).join(lines))}</pre></details>"
        )
    skipped = len(folder) - len(
        {module for pairs in inside.values() for pair in pairs for module in pair}
    )
    note = (
        f'<p class="omitted of">{skipped} '
        f"{_plural(skipped, 'module')} left out of these, importing nothing inside their own "
        f"folder.</p>"
        if skipped > 0
        else ""
    )
    return (
        '<section class="diagram"><h3>Modules in each package</h3>'
        '<p class="question">Inside one package, which module depends on which?</p>'
        f'{"".join(figures)}{note}</section>\n'
    )


def _classes(model: StructuralModel) -> str:
    # the class model: only the classes that extend another class of this repository, with their
    # own members, and one arrow per inheritance. A class that extends nothing here is counted
    # instead of drawn: this model answers what extends what, and a lone box answers nothing.
    edges = [edge for edge in model.edges if edge.kind == "inherits"]
    classes = {node.id: node for node in model.nodes if node.kind == "class"}
    joined = {end for edge in edges for end in (edge.source, edge.target)} & set(classes)
    question = "Which types extend which, and what do they carry?"
    if not joined:
        return _figure(
            "Classes",
            question,
            None,
            f"No class extends another class of this repository, so there is nothing to draw. "
            f"A base class from outside, such as Exception or BaseModel, is not an edge "
            f"(structure.md). All {len(classes)} {_plural(len(classes), 'class')} stand alone.",
        )
    names = _class_names(joined)
    members: dict[str, list[Node]] = {}
    for node in model.nodes:
        if node.kind == "method":
            owner = node.id.rpartition(".")[0]
            if owner in joined:
                members.setdefault(owner, []).append(node)
    lines = [
        "classDiagram",
        "    accTitle: Which types extend which",
        "    accDescr: Each box is a class that takes part in an inheritance, with the methods it "
        "defines. Each arrow points from a class to the class it extends.",
    ]
    for class_id in sorted(joined):
        own = sorted(members.get(class_id, ()), key=lambda n: n.id)
        if not own:
            lines.append(f"    class {names[class_id]}")
            continue
        lines.append(f"    class {names[class_id]} {{")
        lines += [f"        +{_mermaid_member(node)}" for node in own]
        lines.append("    }")
    for edge in sorted(edges, key=lambda e: e.id):
        if edge.source in names and edge.target in names:
            lines.append(f"    {names[edge.target]} <|-- {names[edge.source]}")
    alone = len(classes) - len(joined)
    omitted = (
        f"{alone} {_plural(alone, 'class')} left out, extending no class of this repository."
        if alone
        else ""
    )
    return _figure("Classes", question, "\n".join(lines), omitted)


def _class_names(ids: set[str]) -> dict[str, str]:
    # names each drawn class as it reads in the source, falling back to its module where two
    # modules of this repository give a class the same name
    short = Counter(class_id.rpartition(":")[2] for class_id in ids)
    return {
        class_id: _mermaid_name(
            class_id.rpartition(":")[2]
            if short[class_id.rpartition(":")[2]] == 1
            else class_id.replace(":", ".")
        )
        for class_id in ids
    }


def _mermaid_name(name: str) -> str:
    # keeps a class name to what Mermaid accepts as an identifier
    return "".join(c if c.isalnum() or c == "_" else "_" for c in name)


def _mermaid_member(node: Node) -> str:
    # writes one method as Mermaid reads a member: its name and the parameters it takes, with
    # the signature's markers dropped, since Mermaid's parser has its own meaning for them
    params = ", ".join(p.lstrip("*") for p in node.params if p.strip("*"))
    return f"{_mermaid_name(node.id.rpartition('.')[2])}({params})"


def _short(module: str) -> str:
    # labels a box with the module's own name, the folder around it already saying where it sits,
    # so the words in a box stay large enough to read
    return module.rsplit("/", 1)[-1] if "/" in module else module.rpartition(".")[2] or module


def _figure(title: str, question: str, source: str | None, omitted: str) -> str:
    # one diagram: the question it answers, the picture, what was left out of it, and the Mermaid
    # it was drawn from, which is the one copy of it (docs/agents/modeling.md)
    drawn = (
        f'<div class="figure"><pre class="mermaid">{escape(source)}</pre></div>\n'
        f"<details class=\"source\"><summary>Mermaid source</summary>"
        f"<pre>{escape(source)}</pre></details>"
        if source
        else ""
    )
    note = f'<p class="omitted of">{escape(omitted)}</p>' if omitted else ""
    return (
        f'<section class="diagram"><h3>{escape(title)}</h3>'
        f'<p class="question">{escape(question)}</p>{drawn}{note}</section>\n'
    )


def _behavioral(model: BehavioralModel | None, verdict: Verdict | None = None) -> str:
    # shows the code as one state machine per variable: what each may hold, and what moves it.
    # The question is what may happen and in what order (spec 3.2), so the picture is the
    # lifecycle itself and everything the question does not need is counted instead of drawn.
    if model is None:
        return _missing("Behavioral", BEHAVIORAL_FILE)
    machines = _group(model)
    meta = [
        f"schema_version <b>{escape(str(model.schema_version))}</b>",
        f"<b>{len(model.states)}</b> {_plural(len(model.states), 'state')}",
        f"<b>{len(model.transitions)}</b> {_plural(len(model.transitions), 'transition')}",
        f"<b>{len(machines)}</b> {_plural(len(machines), 'machine')}",
    ]
    return _panel("Behavioral", meta, _lifecycles(model, machines), _chip("behavioral", verdict))


def _group(model: BehavioralModel) -> dict[tuple[str, str], list[Transition]]:
    # one machine is one variable's lifecycle, keyed by the machine and the variable both: for a
    # self attribute the machine is the whole class, so one class holding two such variables runs
    # two machines, which are two pictures and never one.
    states = {state.id: state for state in model.states}
    machines: dict[tuple[str, str], list[Transition]] = {}
    for transition in model.transitions:
        state = states.get(transition.source)
        if state is not None:
            machines.setdefault((state.machine, state.variable), []).append(transition)
    return machines


def _lifecycles(model: BehavioralModel, machines: dict[tuple[str, str], list[Transition]]) -> str:
    # draws the busiest machines, one small diagram each, stacked down the page
    question = "What may each variable hold, and what moves it?"
    if not machines:
        return _figure(
            "Lifecycles",
            question,
            None,
            f"No transition joins two states, so there is no lifecycle to draw. "
            f"All {len(model.states)} {_plural(len(model.states), 'state')} stand alone.",
        )
    states = {state.id: state for state in model.states}
    busiest = sorted(machines, key=lambda key: (-len(machines[key]), key))[:MACHINE_SLOTS]
    figures = []
    for key in busiest:
        figures.append(
            f'<p class="caption mono">{escape(key[0])} &middot; {escape(key[1])}</p>'
            + _drawn(_diagram(key, machines[key], states))
        )
    left = len(machines) - len(busiest)
    note = " ".join(
        part
        for part in (
            f"{left} smaller {_plural(left, 'machine')} left out of these." if left else "",
            "Lifecycles cover supported string and enum transitions. State changes hidden "
            "inside arbitrary calls or loops can be missing.",
        )
        if part
    )
    return (
        '<section class="diagram"><h3>Lifecycles</h3>'
        f'<p class="question">{escape(question)}</p>'
        f'{"".join(figures)}<p class="omitted of">{escape(note)}</p></section>\n'
    )


def _diagram(key: tuple[str, str], transitions: list[Transition], states: dict[str, State]) -> str:
    # draws one machine, with the trigger and any additional condition on each arrow
    names: dict[str, str] = {}
    for transition in sorted(transitions, key=lambda t: t.id):
        for end in (transition.source, transition.target):
            if end in states and end not in names:
                names[end] = f"s{len(names)}"
    lines = [
        "stateDiagram-v2",
        f"    accTitle: Lifecycle of {key[1]} in {key[0]}",
        "    accDescr: Each node is a value the variable holds. Each arrow points from the value "
        "it is changed from to the value it is changed to, labelled with the function that "
        "changes it and any additional condition.",
    ]
    for state_id, name in names.items():
        value = states[state_id].value
        label = str(value).lower() if isinstance(value, bool) else value
        lines.append(f'    state "{_mermaid_text(label)}" as {name}')
    for transition in sorted(transitions, key=lambda t: t.id):
        if transition.source not in names or transition.target not in names:
            continue
        source = states[transition.source]
        label = _trigger(transition.trigger)
        if transition.guard and transition.guard != f"{source.variable} == {source.value!r}":
            label += f" [{transition.guard}]"
        lines.append(f"    {names[transition.source]} --> {names[transition.target]}: {_mermaid_text(label)}")
    return "\n".join(lines)


def _trigger(trigger: str) -> str:
    # names the function an arrow belongs to, dropping the module and the class around it: one
    # machine is one class, so the bare name is unambiguous inside its own picture
    return trigger.rpartition(":")[2].rpartition(".")[2] or trigger


def _mermaid_text(text: str) -> str:
    # keeps one label to what Mermaid reads as text: no quotes to close the string early, and no
    # line break to end the statement
    return text.replace('"', "'").replace("\n", " ").replace("\r", " ")


def _drawn(source: str) -> str:
    # one picture and the Mermaid it was drawn from, which is the one copy of it
    return (
        f'<div class="figure"><pre class="mermaid">{escape(source)}</pre></div>'
        f'<details class="source"><summary>Mermaid source</summary>'
        f"<pre>{escape(source)}</pre></details>"
    )


def _ownership(model: OwnershipModel | None, scope: Scope | None, verdict: Verdict | None = None,
               *, derived: bool = False) -> str:
    # shows ownership as one section per contributor: how much of the code they own, the folders
    # they own it in, and who they share it with. Every section carries the same map, so two
    # territories are compared by scanning down the page. A path no rule matches appears in no
    # section at all, being open to anyone (spec 3.2).
    if model is None:
        return _missing("Ownership", OWNERSHIP_FILE)
    rules = tuple(rule for rule in model.rules if _is_code(rule.pattern, scope))
    hidden = len(model.rules) - len(rules)
    owned = _by_owner(rules)
    slots = {email: index for index, email in enumerate(owned)}
    folders = Counter(_folder(rule.pattern) for rule in rules)
    meta = [
        f"schema_version <b>{escape(str(model.schema_version))}</b>",
        f"<b>{len(rules)}</b> {_plural(len(rules), 'path')}",
        f"<b>{len(owned)}</b> {_plural(len(owned), 'contributor')}",
        *(
            [f"<b>{hidden}</b> outside {escape(SCOPE_FILE)}, not shown"]
            if hidden
            else []
        ),
    ]
    sections = "\n".join(
        _contributor(email, owned_rules, len(rules), folders, slots)
        for email, owned_rules in owned.items()
    )
    body = (
        f'<div class="owners">\n{sections}\n</div>'
        if sections
        else '<p class="none">no rules over code, so every path is open to anyone</p>'
    )
    return _panel("Ownership", meta, _provenance(derived) + body, _chip("ownership", verdict))


def _is_code(pattern: str, scope: Scope | None) -> bool:
    # keeps the paths scope.json calls code, which is what the models describe, and keeps any
    # pattern that is not one path, since a folder rule can still reach code. Without a
    # scope.json nothing is trimmed: the viewer never guesses what counts as code.
    if scope is None or "*" in pattern:
        return True
    return any(glob(p).match(pattern) for p in scope.include) and not any(
        glob(p).match(pattern) for p in scope.exclude
    )


def _by_owner(rules: tuple[OwnershipRule, ...]) -> dict[str, list[OwnershipRule]]:
    # groups the rules by contributor, the widest owner first, so the page reads top down
    owned: dict[str, list[OwnershipRule]] = {}
    for rule in rules:
        for owner in rule.owners:
            owned.setdefault(owner, []).append(rule)
    return dict(sorted(owned.items(), key=lambda item: (-len(item[1]), item[0])))


def _folder(pattern: str) -> str:
    # names the folder a pattern sits in, the repository root being a group of its own
    return pattern.rpartition("/")[0] or "(root)"


def _contributor(
    email: str,
    rules: list[OwnershipRule],
    total: int,
    folders: Counter,
    slots: dict[str, int],
) -> str:
    # one contributor's section: their share of the repository, a mark per path in each folder
    # they own in, the people they share paths with, and the paths themselves
    index = slots[email]
    mine = Counter(_folder(rule.pattern) for rule in rules)
    sole = sum(1 for rule in rules if len(rule.owners) == 1)
    others = Counter(other for rule in rules for other in rule.owners if other != email)
    rows = "".join(
        _folder_row(folder, count, folders[folder])
        for folder, count in sorted(mine.items(), key=lambda item: (-item[1], item[0]))
    )
    share = f"{100 * len(rules) / total:.0f}" if total else "0"
    return (
        f'<section class="owner" id="{_anchor(index)}"'
        f' style="--c: {_slot(index)}; --i: {min(index, STAGGER_STEPS)}">\n'
        f'<header class="owner-head"><span class="swatch" aria-hidden="true"></span>'
        f'<h3 class="who">{escape(email)}</h3>'
        f'<span class="tally">{len(rules)}<span class="of"> of {total} {_plural(total, "path")}</span></span></header>\n'
        f'<div class="share" aria-hidden="true"><span style="width: {share}%"></span></div>\n'
        f'<p class="sub">{sole} owned alone <span class="of">&middot;</span> {len(rules) - sole} shared'
        f'<span class="of"> &middot; {share}% of the owned paths</span></p>\n'
        f'<div class="map">{rows}</div>\n'
        f"{_shares_with(others, slots)}"
        f"{_paths(rules)}\n</section>"
    )


def _folder_row(folder: str, mine: int, total: int) -> str:
    # one folder as a mark per path: this contributor's filled, the rest of the folder faint, so
    # the row reads as how much of that folder is theirs
    marks = '<i class="dot on"></i>' * mine + '<i class="dot"></i>' * (total - mine)
    return (
        '<div class="row">'
        f'<span class="where">{escape(folder)}</span>'
        f'<span class="dots" aria-hidden="true">{marks}</span>'
        f'<span class="count">{mine}<span class="of"> of {total}</span></span>'
        "</div>"
    )


def _shares_with(others: Counter, slots: dict[str, int]) -> str:
    # names the co-owners, each linking to their own section, so a shared path is followed both ways
    if not others:
        return '<p class="with of">owns every one of these paths alone</p>\n'
    links = "".join(
        f'<a href="#{_anchor(slots[email])}" style="--c: {_slot(slots[email])}">'
        f'<span class="swatch" aria-hidden="true"></span>{escape(email)}'
        f'<span class="of">{count}</span></a>'
        for email, count in sorted(others.items(), key=lambda item: (-item[1], item[0]))
    )
    return f'<p class="with"><span class="of">shares with</span> {links}</p>\n'


def _paths(rules: list[OwnershipRule]) -> str:
    # lists the patterns themselves: the reading of this section that needs no colour or marks
    items = "".join(f"<li>{escape(rule.pattern)}</li>" for rule in rules)
    return (
        f'<details><summary>{len(rules)} {_plural(len(rules), "path")}</summary>'
        f"<ul>{items}</ul></details>"
    )


def _plural(count: int, word: str) -> str:
    # keeps a count and its noun in step, so a section never reads "1 paths" or "2 classs"
    if count == 1:
        return word
    return word + ("es" if word.endswith("s") else "s")


def _anchor(index: int) -> str:
    # names one contributor's section, so a co-owner link can reach it
    return f"owner-{index}"


def _slot(index: int) -> str:
    # gives one contributor their categorical slot, everyone past the eighth sharing the neutral
    return f"var(--s{min(index + 1, OWNER_SLOTS + 1)})"


def _script() -> str:
    # draws the Mermaid blocks, in the theme the page is being read in. The page needs the network
    # only for this: every diagram's source is in the page, so a blocked CDN loses the pictures
    # and nothing else.
    return (
        '<script type="module">\n'
        f'import mermaid from "{MERMAID}";\n'
        'const dark = matchMedia("(prefers-color-scheme: dark)").matches;\n'
        'mermaid.initialize({ startOnLoad: true, securityLevel: "strict",\n'
        '  theme: dark ? "dark" : "neutral",\n'
        # useMaxWidth off: Mermaid otherwise fits the picture to the page and the words shrink
        # with it, so the picture is drawn at its own size and the figure scrolls
        '  flowchart: { curve: "basis", nodeSpacing: 26, rankSpacing: 40 },\n'
        '  class: { useMaxWidth: true },\n'
        '  themeVariables: { fontSize: "15px" },\n'
        '  fontFamily: "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" });\n'
        "</script>"
    )


def _panel(title: str, meta: list[str], body: str, chip: str = "") -> str:
    # wraps one model in a panel: its title, the drift chip beside it, its counts, then its tables
    return (
        f'<section class="panel">\n<h2>{escape(title)}{chip}</h2>\n'
        f'<div class="meta">{"".join(f"<span>{item}</span>" for item in meta)}</div>\n'
        f"{body}\n</section>"
    )


def _failed(title: str, error: str) -> str:
    # says a model is present but was not drawn, naming the file and why (PAGE-1)
    return (
        f'<section class="panel">\n<h2>{escape(title)}</h2>\n'
        f'<p class="note">Error: {escape(error)}</p>\n</section>'
    )


def _missing(title: str, filename: str) -> str:
    # says a model is absent, which is not the same as a model that is empty
    return (
        f'<section class="panel">\n<h2>{escape(title)}</h2>\n'
        f'<p>No <code>{escape(filename)}</code> in this folder.</p>\n</section>'
    )


def main(argv: list[str] | None = None) -> int:
    # renders one models folder to a file, or to stdout where no -o is given
    parser = argparse.ArgumentParser(description="render a repository's models as one HTML page")
    parser.add_argument("models_dir", help="the folder holding structural.json and ownership.json")
    parser.add_argument("-o", "--out", help="write the page here instead of stdout")
    args = parser.parse_args(argv)

    models = load_models(args.models_dir)
    # the level this folder declares, so the panel names what is actually drawn: rendered to a file
    # there is no route to ask for another, and a page claiming Full over a level-1 model would be
    # the one thing this panel must never do
    level = models.scope.verbosity if models.scope else FULL
    page = render(models, drawn_level=level, committed_level=level)
    if args.out:
        Path(args.out).write_text(page, encoding="utf-8")
        print(f"wrote {args.out}", file=sys.stderr)
    else:
        sys.stdout.write(page)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
