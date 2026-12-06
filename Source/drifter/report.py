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

# says which side has the element, the bare word is easy to read backwards
SENTENCES = {
    "ADDED": "{kind} {id} is in the code but not in the models",
    "REMOVED": "{kind} {id} is in the models but no longer in the code",
    "MODIFIED": "{kind} {id} differs between the code and the models",
}
SYMBOLS = {"ADDED": "➕", "REMOVED": "➖", "MODIFIED": "✏️"}
VIOLATION = "commit {sha} by {author} changed {path}; owners: {names}"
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
    _write(sys.stdout.buffer, "".join(line + "\n" for line in lines))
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


def _has(value: object, strings: tuple[str, ...], others: tuple[str, ...] = ()) -> bool:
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
    # checks the contract's four-field answer, and that it is one check's answer function can give:
    # aligned beside a violation, or not aligned with nothing listed, has no true sentence
    if not _has(answer, (), ("aligned", "behavioral", "ownership", "structural")):
        return False
    if not isinstance(answer["aligned"], bool) or not all(isinstance(answer[name], list) for name in LISTS):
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
        and (not answer["ownership"] if answer["aligned"] else bool(differences or answer["ownership"]))
    )


def _no_verdict(reason: str, line: str) -> tuple[list[str], list[str], int]:
    # builds the one error and the summary that must never look like an empty table that passed
    return [_command("error", f"No verdict: {reason}")], ["## ⛔ No verdict", line], 2


def _verdict(answer: dict, advisory: bool) -> tuple[list[str], list[str], int]:
    # builds the annotations, the summary's blocks and the exit code of an answer with a verdict
    violations = sorted(answer["ownership"], key=lambda v: (v["commit"], v["path"]))
    lists = {name: sorted(answer[name], key=lambda d: (d["file"], d["id"])) for name in ("structural", "behavioral")}
    found = lists["structural"] + lists["behavioral"]
    counts = _counts(len(violations), len(lists["structural"]), len(lists["behavioral"]))
    if answer["aligned"]:
        # takes green from aligned, never from empty lists: a tolerated difference is still listed
        them = "it" if len(found) == 1 else "them"
        notice = TOLERATED.format(count=_plural(len(found), "difference"), them=them)
        lines = [_command("notice", notice)] if found else []
        blocks = ["## ✅ Aligned", counts + (", tolerated by scope.json's volatility" if found else "")]
        code = 0
    else:
        level = "warning" if advisory else "error"
        lines = [
            _command(level, VIOLATION.format(**v, sha=v["commit"][:7], names=", ".join(v["owners"]) or "none"), v["path"])
            for v in violations
        ]
        # lists differences beside a violation as warnings: the answer has one aligned value, not
        # one per list, so the reporter cannot tell whether they are tolerated or are drift
        doubt = " (may be within scope.json's volatility)" if violations else ""
        # leaves a REMOVED element without a file, the answer cannot say the file still exists at head
        lines += [
            _command(
                "warning" if violations else level,
                SENTENCES[d["change"]].format(**d) + doubt,
                None if d["change"] == "REMOVED" else d["file"],
            )
            for d in found
        ]
        blocks = ["## ⚠️ Drift (advisory: not blocking)" if advisory else "## ❌ Drift", counts]
        code = 0 if advisory else 1
    if violations:
        table = ["| change | commit | author | path | owners |", "|---|---|---|---|---|"]
        table += [
            f"| ⛔ VIOLATION | {_md(v['commit'][:7])} | {_md(v['author'])} | {_md(v['path'])} | {_md(', '.join(v['owners']))} |"
            for v in violations
        ]
        blocks += ["### Ownership violations", "\n".join(table)]
    for name, rows in lists.items():
        if rows:
            table = ["| change | kind | id | file |", "|---|---|---|---|"]
            table += [f"| {SYMBOLS[d['change']]} {d['change']} | {_md(d['kind'])} | {_md(d['id'])} | {_md(d['file'])} |" for d in rows]
            blocks += [f"### {name.capitalize()} differences", "\n".join(table)]
    return lines, blocks, code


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
