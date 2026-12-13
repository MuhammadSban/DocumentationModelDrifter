# turns a saved answer of drifter check into GitHub annotations on stdout, a job summary and an
# exit code. The summary is appended to the file GITHUB_STEP_SUMMARY names. It reads only the
# file: it imports neither drifter.check nor models.

from __future__ import annotations

import json
import os
import re
import sys
from importlib import metadata
from pathlib import Path
from typing import TypeGuard

# says which side has the element, the bare word is easy to read backwards
SENTENCES = {
    "ADDED": "{kind} {id} is in the code but not in the models",
    "REMOVED": "{kind} {id} is in the models but no longer in the code",
    "MODIFIED": "{kind} {id} differs between the code and the models",
}
SYMBOLS = {"ADDED": "➕", "REMOVED": "➖", "MODIFIED": "✏️"}
VIOLATION = "commit {sha} by {author} changed {path}; owners: {names}"
# caps the annotations of one level, GitHub keeps no more per step
ANNOTATIONS = 10
# caps the rows of one table: enough to see the pattern of a large drift, answer.json has every row
ROWS = 200
# caps the finished summary in UTF-8 bytes: half of GitHub's 1 MiB, which drops a longer one
SUMMARY_BYTES = 512 * 1024
# keeps 4 KiB back for everything that is not a row: the heading, the count line, the titles and
# headers, the lines that count cut rows and the version line stay under 1 KiB together
ROW_BYTES = SUMMARY_BYTES - 4096
LISTS = ("ownership", "structural", "behavioral")
# names the contract's no-verdict codes; any other code is not an answer
CODES = ("MODELS_NOT_FOUND", "INVALID_MODELS", "PARSE_FAILED", "FILE_TOO_LARGE")
TOLERATED = (
    "{count} tolerated by scope.json's volatility. "
    "Run drifter update and commit /models to clear {them}. See the job summary."
)
NOT_AN_ANSWER ="the answer file is missing, empty or not a drifter answer. See the log of the check step."


def report(path: Path, advisory: bool = False) -> int:
    # reads the answer at path, writes its annotations and its summary, and returns the exit code
    answer = _read(path)
    if answer is None:
        lines, blocks, code = _no_verdict(NOT_AN_ANSWER, NOT_AN_ANSWER[0].upper() + NOT_AN_ANSWER[1:])
    elif "drift_error" in answer:
        # leaves the code as it is: _read let through only one of the contract's four names
        error = answer["drift_error"]
        lines, blocks, code = _no_verdict(
            f"{error['code']}: {error['message']}", f"{error['code']}: {_md(error['message'])}"
        )
    else:
        lines, blocks, code = _verdict(answer, advisory)
    try:
        # reads the installed package's version, so a release changes this line with no edit here
        blocks.append(f"drifter {metadata.version('drifter')}")
    except metadata.PackageNotFoundError:
        blocks.append("drifter (not installed)")
    _write(sys.stdout.buffer, "".join(line + "\n" for line in _capped(lines)))
    # GitHub Actions names the file a step's summary is appended to; anywhere else it goes to stdout
    target = os.environ.get("GITHUB_STEP_SUMMARY")
    if target:
        with open(target, "ab") as file:
            _write(file, "\n\n".join(blocks) + "\n")
    else:
        _write(sys.stdout.buffer, "\n\n".join(blocks) + "\n")
    return code


def _read(path: Path) -> dict | None:
    # parses the file and returns it only when it is an answer; None for anything else
    try:
        answer = json.loads(path.read_bytes().decode("utf-8"))
    except (OSError, ValueError):
        return None
    return answer if _is_no_verdict(answer) or _is_verdict(answer) else None


def _has(value: object, strings: tuple[str, ...], others: tuple[str, ...] = ()) -> TypeGuard[dict]:
    # checks an object with exactly these keys, the first group all strings
    return (
        isinstance(value, dict)
        and set(value) == {*strings, *others}
        and all(isinstance(value[key], str) for key in strings)
    )


def _is_no_verdict(answer: object) -> bool:
    # checks the body check prints with no verdict: drift null and one of the contract's four codes
    return (
        _has(answer, (), ("drift", "drift_error"))
        and answer["drift"] is None
        and _has(answer["drift_error"], ("code", "message"))
        and answer["drift_error"]["code"] in CODES
    )


def _is_verdict(answer: object) -> bool:
    # checks the answer drifter check prints, the contract's four fields and within_tolerance, and that
    # it is one check can give: aligned exactly when nothing is listed, never within tolerance beside a
    # violation, and never out of tolerance with nothing listed (VOL-1)
    if not _has(answer, (), ("aligned", "behavioral", "ownership", "structural", "within_tolerance")):
        return False
    if not all(isinstance(answer[name], bool) for name in ("aligned", "within_tolerance")):
        return False
    if not all(isinstance(answer[name], list) for name in LISTS):
        return False
    differences = answer["structural"] + answer["behavioral"]
    return (
        all(_has(d, ("change", "file", "id", "kind")) and d["change"] in SENTENCES for d in differences)
        and all(
            _has(v, ("author", "change", "commit", "path"), ("owners",))
            and v["change"] == "VIOLATION"
            and isinstance(v["owners"], list)
            and all(isinstance(owner, str) for owner in v["owners"])
            for v in answer["ownership"]
        )
        and answer["aligned"] == (not (differences or answer["ownership"]))
        and (not answer["ownership"] if answer["within_tolerance"] else bool(differences or answer["ownership"]))
    )


def _no_verdict(reason: str, line: str) -> tuple[list[tuple], list[str], int]:
    # builds the one error and the summary that must never look like an empty table that passed
    data = line.encode("utf-8", "backslashreplace")
    if len(data) > ROW_BYTES:
        # cuts an over-long line at the byte budget, on a character boundary
        line = data[:ROW_BYTES].decode("utf-8", "ignore") + "…"
    return [("error", f"No verdict: {reason}", None)], ["## ⛔ No verdict", line], 2


def _verdict(answer: dict, advisory: bool) -> tuple[list[tuple], list[str], int]:
    # builds the annotations, the summary's blocks and the exit code of an answer with a verdict
    violations = sorted(answer["ownership"], key=lambda v: (v["commit"], v["path"]))
    lists = {name: sorted(answer[name], key=lambda d: (d["file"], d["id"])) for name in ("structural", "behavioral")}
    found = lists["structural"] + lists["behavioral"]
    counts = _counts(len(violations), len(lists["structural"]), len(lists["behavioral"]))
    if answer["within_tolerance"]:
        # takes green from within_tolerance, never from empty lists: a tolerated difference is still
        # listed, and only an answer with nothing listed is headed aligned
        them = "it" if len(found) == 1 else "them"
        notice = TOLERATED.format(count=_plural(len(found), "difference"), them=them)
        lines = [("notice", notice, None)] if found else []
        heading = "## ✅ Aligned" if answer["aligned"] else "## ✅ Within tolerance"
        blocks = [heading, counts + (", tolerated by scope.json's volatility" if found else "")]
        code = 0
    else:
        level = "warning" if advisory else "error"
        lines = [
            (level, VIOLATION.format(**v, sha=v["commit"][:7], names=", ".join(v["owners"]) or "none"), v["path"])
            for v in violations
        ]
        # lists differences beside a violation as warnings: the answer has one within_tolerance value,
        # which the violation makes false, so the reporter cannot tell whether they are tolerated
        doubt = " (may be within scope.json's volatility)" if violations else ""
        # leaves a REMOVED element without a file, the answer cannot say the file still exists at head
        lines += [
            (
                "warning" if violations else level,
                SENTENCES[d["change"]].format(**d) + doubt,
                None if d["change"] == "REMOVED" else d["file"],
            )
            for d in found
        ]
        blocks = ["## ⚠️ Drift (advisory: not blocking)" if advisory else "## ❌ Drift", counts]
        code = 0 if advisory else 1
    budget = [ROW_BYTES]
    rows = [
        f"| ⛔ VIOLATION | {_md(v['commit'][:7])} | {_md(v['author'])} | {_md(v['path'])} | {_md(', '.join(v['owners']))} |"
        for v in violations
    ]
    blocks += _table("### Ownership violations", "| change | commit | author | path | owners |", rows, budget)
    for name, differences in lists.items():
        rows = [
            f"| {SYMBOLS[d['change']]} {d['change']} | {_md(d['kind'])} | {_md(d['id'])} | {_md(d['file'])} |"
            for d in differences
        ]
        blocks += _table(f"### {name.capitalize()} differences", "| change | kind | id | file |", rows, budget)
    return lines, blocks, code


def _table(title: str, header: str, rows: list[str], budget: list[int]) -> list[str]:
    # builds one table's blocks: none when it is empty, and a line that counts the rows it cut.
    # budget holds the bytes the rows of all tables may still take, and is drawn down here
    if not rows:
        return []
    kept: list[str] = []
    for row in rows:
        # leaves out a row the byte budget cannot take and tries the next, so one over-long row
        # hides only itself
        size = len(row.encode("utf-8", "backslashreplace")) + 1
        if len(kept) < ROWS and size <= budget[0]:
            kept.append(row)
            budget[0] -= size
    blocks =[title, "\n".join([header, "|---" * header.count(" | ") + "|---|", *kept])]
    if len(kept) < len(rows):
        blocks.append(f"… and {len(rows) - len(kept)} more, see answer.json")
    return blocks


def _capped(findings: list[tuple[str, str, str | None]]) -> list[str]:
    # writes the commands level by level; GitHub keeps 10 annotations per level per step, so a
    # level with more shows its first 9 and says how many it left out
    lines = []
    for level in ("error", "warning", "notice"):
        own: list[tuple[str, str, str | None]] = [finding for finding in findings if finding[0] == level]
        if len(own) > ANNOTATIONS:
            more = f"… and {len(own) - ANNOTATIONS + 1} more, see the job summary"
            own = [*own[: ANNOTATIONS - 1], (level, more, None)]
        lines += [_command(*finding) for finding in own]
    return lines


def _command(level: str, message: str, file: str | None = None) -> str:
    # builds one workflow command, file-level when a file is given: GitHub puts it at line 1
    # escapes as the Actions toolkit does, so no string from the answer can end the line and forge
    # a command of its own; a property also loses the two characters that end a property
    data = message.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    if file is None:
        return f"::{level}::{data}"
    name = file.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A").replace(":", "%3A").replace(",", "%2C")
    return f"::{level} file={name}::{data}"


def _md(value: str) -> str:
    # escapes a value from the answer for the summary, so it shows as plain text in one table cell
    value = value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    value = re.sub(r"([\\`*_\[\]|])", r"\\\1", value)
    # shows a line break as \n or \r, so a row stays one row and no value starts a line
    return value.replace("\n", "\\\\n").replace("\r", "\\\\r")


def _counts(violations: int, structural: int, behavioral: int) -> str:
    # builds the count line from the full lists, before anything is cut
    differences = structural + behavioral
    line = f"{_plural(violations, 'violation')}, {_plural(differences, 'difference')}"
    return line + (f" ({structural} structural, {behavioral} behavioral)" if differences else "")


def _plural(count: int, noun: str) -> str:
    # writes a count with its noun, "1 difference" or "3 differences"
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def _write(stream, text: str) -> None:
    # writes UTF-8 bytes, so Windows adds no carriage returns; a name that is not UTF-8 is written
    # with backslashes and never raises
    stream.write(text.encode("utf-8", "backslashreplace"))
    stream.flush()
