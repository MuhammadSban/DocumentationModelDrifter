# checks drifter report through the CLI: a saved answer becomes escaped GitHub annotations on
# stdout, a job summary in the file GITHUB_STEP_SUMMARY names, and an exit code (Epic E13). Every
# expected string is written out from the Epic's DESIGN.md, section 3

import importlib.metadata
import json
import subprocess

import pytest
from test_cli import CODE, _commit, _edit, _git, _merge, _owned, _repo, _rules, _run, _sha

from drifter import cli


@pytest.fixture(autouse=True)
def _version(monkeypatch):
    # fixes the version the package metadata gives, so no test names a real number
    monkeypatch.setattr(importlib.metadata, "version", lambda name: "9.9.9")


def _report(tmp_path, monkeypatch, capsysbinary, answer, *flags, summary_file=True):
    # saves the answer, runs drifter report on it and returns the exit code, stdout and the summary
    # file's text, None when no file was written; bytes are saved as they are, None saves no file
    path = tmp_path / "answer.json"
    if answer is not None:
        path.write_bytes(answer if isinstance(answer, bytes) else json.dumps(answer).encode())
    target = tmp_path / "summary.md"
    if summary_file:
        monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(target))
    else:
        monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    code = cli.main(["report", str(path), *flags])
    out = capsysbinary.readouterr().out.decode()
    return code, out, target.read_bytes().decode() if target.exists() else None


def test_a_drifted_checkout_reports_its_changed_elements_as_errors_and_exits_1(tmp_path, monkeypatch, capsysbinary):
    repo = _repo(tmp_path / "repo", CODE)
    (repo / "src" / "app.py").write_text(CODE["src/app.py"] + "\n\ndef refund(amount):\n    return -amount\n")
    _commit(repo, "add refund")
    _, answer = _run(repo, monkeypatch, capsysbinary, "check")

    code, out, summary = _report(tmp_path, monkeypatch, capsysbinary, answer)

    assert code == 1
    assert out == "::error file=src/app.py::function app:refund is in the code but not in the models\n"
    assert summary.startswith("## ❌ Drift\n\n0 violations, 1 difference (1 structural, 0 behavioral)\n")
    assert "| ➕ ADDED | function | app:refund | src/app.py |\n" in summary


ADDED = {"change": "ADDED", "file": "src/app.py", "id": "app:refund", "kind": "function"}
REMOVED = {"change": "REMOVED", "file": "src/old.py", "id": "old:Legacy", "kind": "class"}
MODIFIED = {"change": "MODIFIED", "file": "src/order.py", "id": "Order.open", "kind": "state"}


def _answer(aligned, structural=(), behavioral=(), ownership=(), within_tolerance=None):
    # builds the answer drifter check prints: the contract's four fields and within_tolerance, which
    # is the value given for aligned unless one is given for it
    return {
        "aligned": aligned,
        "behavioral": list(behavioral),
        "ownership": list(ownership),
        "structural": list(structural),
        "within_tolerance": aligned if within_tolerance is None else within_tolerance,
    }


@pytest.mark.parametrize(("flags", "level", "code"), [((), "error", 1), (("--advisory",), "warning", 0)])
def test_added_removed_and_modified_give_the_three_agreed_sentences(
    tmp_path, monkeypatch, capsysbinary, flags, level, code
):
    answer = _answer(False, structural=[ADDED, REMOVED], behavioral=[MODIFIED])

    got, out, _ = _report(tmp_path, monkeypatch, capsysbinary, answer, *flags)

    assert got == code
    assert out == (
        f"::{level} file=src/app.py::function app:refund is in the code but not in the models\n"
        f"::{level}::class old:Legacy is in the models but no longer in the code\n"
        f"::{level} file=src/order.py::state Order.open differs between the code and the models\n"
    )


NO_VERDICT = "## ⛔ No verdict\n\n"
NOT_AN_ANSWER = "the answer file is missing, empty or not a drifter answer. See the log of the check step."


def test_a_change_outside_the_contracts_enum_is_no_verdict(tmp_path, monkeypatch, capsysbinary):
    answer = _answer(False, structural=[{**ADDED, "change": "CHANGED"}])

    code, out, summary = _report(tmp_path, monkeypatch, capsysbinary, answer)

    assert code == 2
    assert out == f"::error::No verdict: {NOT_AN_ANSWER}\n"
    assert summary == f"{NO_VERDICT}The answer file is missing, empty or not a drifter answer. See the log of the check step.\n\ndrifter 9.9.9\n"


TOLERATED = (
    "::notice::3 differences tolerated by scope.json's volatility. "
    "Run drifter update and commit /models to clear them. See the job summary.\n"
)


def test_three_tolerated_differences_give_one_notice_without_a_file_and_exit_0(tmp_path, monkeypatch, capsysbinary):
    answer = _answer(False, structural=[ADDED, REMOVED], behavioral=[MODIFIED], within_tolerance=True)

    code, out, summary = _report(tmp_path, monkeypatch, capsysbinary, answer)

    assert code == 0
    assert out == TOLERATED
    assert summary.startswith(
        "## ✅ Within tolerance\n\n0 violations, 3 differences (2 structural, 1 behavioral), tolerated by scope.json's volatility\n"
    )
    for row in (
        "| ➕ ADDED | function | app:refund | src/app.py |\n",
        "| ➖ REMOVED | class | old:Legacy | src/old.py |\n",
        "| ✏️ MODIFIED | state | Order.open | src/order.py |\n",
    ):
        assert row in summary


def test_one_tolerated_difference_is_worded_in_the_singular(tmp_path, monkeypatch, capsysbinary):
    code, out, _ = _report(
        tmp_path, monkeypatch, capsysbinary, _answer(False, structural=[ADDED], within_tolerance=True)
    )

    assert code == 0
    assert out == (
        "::notice::1 difference tolerated by scope.json's volatility. "
        "Run drifter update and commit /models to clear it. See the job summary.\n"
    )


def test_an_aligned_answer_with_nothing_found_has_no_annotation(tmp_path, monkeypatch, capsysbinary):
    code, out, summary = _report(tmp_path, monkeypatch, capsysbinary, _answer(True))

    assert code == 0
    assert out == ""
    assert summary == "## ✅ Aligned\n\n0 violations, 0 differences\n\ndrifter 9.9.9\n"


MODELS_NOT_FOUND = {"drift": None, "drift_error": {"code": "MODELS_NOT_FOUND", "message": "models/scope.json is missing"}}


def test_a_no_verdict_answer_prints_no_verdict_with_its_code_and_exits_2(tmp_path, monkeypatch, capsysbinary):
    code, out, summary = _report(tmp_path, monkeypatch, capsysbinary, MODELS_NOT_FOUND)

    assert code == 2
    assert out == "::error::No verdict: MODELS_NOT_FOUND: models/scope.json is missing\n"
    assert summary == f"{NO_VERDICT}MODELS_NOT_FOUND: models/scope.json is missing\n\ndrifter 9.9.9\n"


VIOLATION = {
    "author": "zed@x.com",
    "change": "VIOLATION",
    "commit": "abc1234def" * 4,
    "owners": ["bea@x.com", "cal@x.com"],
    "path": "docs/a.md",
}

# holds a file that is not an answer, such as a traceback saved in it by mistake: no JSON
TRACEBACK = b"Traceback (most recent call last):\n  File \"cli.py\", line 1\nCalledProcessError\n"


@pytest.mark.parametrize(
    "answer",
    [
        None,
        b"",
        TRACEBACK,
        b"\xff\xfe{}",
        [],
        {},
        {"drift": None, "drift_error": {"code": "SOMETHING_ELSE", "message": "x"}},
        {"drift": None, "drift_error": {"code": "PARSE_FAILED"}},
        {**_answer(True), "extra": 1},
        _answer("yes"),
        _answer(False, structural=[{**ADDED, "file": 7}]),
        _answer(False, ownership=[{**VIOLATION, "owners": "bea@x.com"}]),
        _answer(True, ownership=[VIOLATION]),
        _answer(False),
        {key: value for key, value in _answer(True).items() if key != "within_tolerance"},
        _answer(True, structural=[ADDED]),
        _answer(False, ownership=[VIOLATION], within_tolerance=True),
        _answer(True, within_tolerance=False),
        _answer(False, within_tolerance=True),
    ],
    ids=[
        "no file", "empty", "traceback", "not UTF-8", "a list", "no keys", "unknown code", "no message",
        "an extra key", "aligned not a boolean", "file not a string", "owners not a list",
        "aligned beside a violation", "not aligned and nothing listed",
        "the four contract fields alone", "aligned beside a difference", "within tolerance beside a violation",
        "aligned and not within tolerance", "within tolerance, not aligned, nothing listed",
    ],
)
def test_a_missing_empty_or_broken_answer_file_is_no_verdict(tmp_path, monkeypatch, capsysbinary, answer):
    code, out, summary = _report(tmp_path, monkeypatch, capsysbinary, answer)

    assert code == 2
    assert out == f"::error::No verdict: {NOT_AN_ANSWER}\n"
    assert summary == f"{NO_VERDICT}The answer file is missing, empty or not a drifter answer. See the log of the check step.\n\ndrifter 9.9.9\n"


VIOLATION_MESSAGE = "commit abc1234 by zed@x.com changed docs/a.md; owners: bea@x.com, cal@x.com"
VIOLATION_ROW = "| ⛔ VIOLATION | abc1234 | zed@x.com | docs/a.md | bea@x.com, cal@x.com |\n"


def test_differences_beside_a_violation_are_warnings_that_may_be_within_volatility(tmp_path, monkeypatch, capsysbinary):
    answer = _answer(False, structural=[ADDED], ownership=[VIOLATION])

    code, out, summary = _report(tmp_path, monkeypatch, capsysbinary, answer)

    assert code == 1
    assert out == (
        f"::error file=docs/a.md::{VIOLATION_MESSAGE}\n"
        "::warning file=src/app.py::function app:refund is in the code but not in the models"
        " (may be within scope.json's volatility)\n"
    )
    assert summary.startswith("## ❌ Drift\n\n1 violation, 1 difference (1 structural, 0 behavioral)\n")
    assert VIOLATION_ROW in summary


def test_a_violation_with_no_owners_says_none(tmp_path, monkeypatch, capsysbinary):
    answer = _answer(False, ownership=[{**VIOLATION, "owners": []}])

    _, out, summary = _report(tmp_path, monkeypatch, capsysbinary, answer)

    assert out == "::error file=docs/a.md::commit abc1234 by zed@x.com changed docs/a.md; owners: none\n"
    assert "| ⛔ VIOLATION | abc1234 | zed@x.com | docs/a.md |  |\n" in summary


def test_advisory_exits_0_on_drift_and_2_on_no_verdict(tmp_path, monkeypatch, capsysbinary):
    drifted = _answer(False, structural=[ADDED], ownership=[VIOLATION])

    code, out, summary = _report(tmp_path, monkeypatch, capsysbinary, drifted, "--advisory")

    assert code == 0
    assert out == (
        f"::warning file=docs/a.md::{VIOLATION_MESSAGE}\n"
        "::warning file=src/app.py::function app:refund is in the code but not in the models"
        " (may be within scope.json's volatility)\n"
    )
    assert summary.startswith("## ⚠️ Drift (advisory: not blocking)\n\n")
    for answer in (MODELS_NOT_FOUND, b""):
        code, out, _ = _report(tmp_path, monkeypatch, capsysbinary, answer, "--advisory")
        assert code == 2
        assert out.startswith("::error::No verdict: ")


@pytest.mark.parametrize("through_a_merge", [False, True], ids=["an ordinary commit", "a merge commit"])
def test_a_rule_change_violation_is_an_error_on_ownership_json_and_a_table_row(
    tmp_path, monkeypatch, capsysbinary, through_a_merge
):
    # takes the answer from a real check: zed adds himself to bea's rule, in a commit or inside a merge
    repo = _owned(tmp_path / "repo", ("docs/**", ["bea@x.com"]))
    base = _sha(repo)
    if through_a_merge:
        subprocess.run([*_git(repo, "zed@x.com"), "checkout", "-q", "-b", "side"], check=True)
        _edit(repo, "notes/zed.md", "zed@x.com")
        subprocess.run([*_git(repo, "zed@x.com"), "checkout", "-q", "main"], check=True)
        _edit(repo, "notes/ana.md", "ana@x.com")
        subprocess.run([*_git(repo, "zed@x.com"), "checkout", "-q", "side"], check=True)
        _merge(repo, "zed@x.com", "main")
    _rules(repo, ("docs/**", ["bea@x.com", "zed@x.com"]))
    _commit(repo, "grant", "zed@x.com")
    sha = _sha(repo)[:7]
    _, answer = _run(repo, monkeypatch, capsysbinary, "check", "--base", base)

    code, out, summary = _report(tmp_path, monkeypatch, capsysbinary, answer)

    assert code == 1
    assert out == (
        f"::error file=models/ownership.json::commit {sha} by zed@x.com changed models/ownership.json; owners: bea@x.com\n"
    )
    assert f"| ⛔ VIOLATION | {sha} | zed@x.com | models/ownership.json | bea@x.com |\n" in summary


def test_without_a_step_summary_file_the_summary_goes_to_stdout_and_no_file_is_written(
    tmp_path, monkeypatch, capsysbinary
):
    before = sorted(tmp_path.iterdir())

    code, out, summary = _report(tmp_path, monkeypatch, capsysbinary, _answer(False, structural=[ADDED]), summary_file=False)

    assert code == 1
    assert out == (
        "::error file=src/app.py::function app:refund is in the code but not in the models\n"
        "## ❌ Drift\n\n0 violations, 1 difference (1 structural, 0 behavioral)\n\n"
        "### Structural differences\n\n| change | kind | id | file |\n|---|---|---|---|\n"
        "| ➕ ADDED | function | app:refund | src/app.py |\n\ndrifter 9.9.9\n"
    )
    assert summary is None
    assert sorted(tmp_path.iterdir()) == [*before, tmp_path / "answer.json"]


def test_with_a_step_summary_file_the_summary_is_appended_and_stdout_holds_only_annotations(
    tmp_path, monkeypatch, capsysbinary
):
    (tmp_path / "summary.md").write_bytes(b"an earlier step\n")

    _, out, summary = _report(tmp_path, monkeypatch, capsysbinary, _answer(True))

    assert out == ""
    assert summary == "an earlier step\n## ✅ Aligned\n\n0 violations, 0 differences\n\ndrifter 9.9.9\n"


def test_the_summary_ends_with_the_version_from_the_package_metadata(tmp_path, monkeypatch, capsysbinary):
    asked = []
    monkeypatch.setattr(importlib.metadata, "version", lambda name: asked.append(name) or "4.5.6")

    _, _, summary = _report(tmp_path, monkeypatch, capsysbinary, _answer(True))

    assert asked == ["drifter"]
    assert summary.endswith("\n\ndrifter 4.5.6\n")


def test_without_an_installed_package_the_version_line_says_so(tmp_path, monkeypatch, capsysbinary):
    def missing(name):
        raise importlib.metadata.PackageNotFoundError(name)

    monkeypatch.setattr(importlib.metadata, "version", missing)

    code, _, summary = _report(tmp_path, monkeypatch, capsysbinary, _answer(True))

    assert code == 0
    assert summary.endswith("\n\ndrifter (not installed)\n")


TABLES = (
    "### Structural differences\n\n"
    "| change | kind | id | file |\n|---|---|---|---|\n"
    "| ➕ ADDED | function | app:refund | src/app.py |\n"
    "| ➖ REMOVED | class | old:Legacy | src/old.py |\n\n"
    "### Behavioral differences\n\n"
    "| change | kind | id | file |\n|---|---|---|---|\n"
    "| ✏️ MODIFIED | state | Order.open | src/order.py |\n\n"
    "drifter 9.9.9\n"
)
VIOLATIONS_TABLE = (
    "### Ownership violations\n\n"
    "| change | commit | author | path | owners |\n|---|---|---|---|---|\n"
    "| ⛔ VIOLATION | abc1234 | zed@x.com | docs/a.md | bea@x.com, cal@x.com |\n\n"
)
D = _answer(False, structural=[REMOVED, ADDED], behavioral=[MODIFIED], ownership=[VIOLATION])
T = _answer(False, structural=[REMOVED, ADDED], behavioral=[MODIFIED], within_tolerance=True)
GOLDEN = {
    "blocking drift": (D, (), "## ❌ Drift\n\n1 violation, 3 differences (2 structural, 1 behavioral)\n\n" + VIOLATIONS_TABLE + TABLES),
    "advisory drift": (
        D,
        ("--advisory",),
        "## ⚠️ Drift (advisory: not blocking)\n\n1 violation, 3 differences (2 structural, 1 behavioral)\n\n"
        + VIOLATIONS_TABLE
        + TABLES,
    ),
    "within tolerance": (
        T,
        (),
        "## ✅ Within tolerance\n\n0 violations, 3 differences (2 structural, 1 behavioral), tolerated by scope.json's volatility\n\n"
        + TABLES,
    ),
    "no verdict": (MODELS_NOT_FOUND, (), "## ⛔ No verdict\n\nMODELS_NOT_FOUND: models/scope.json is missing\n\ndrifter 9.9.9\n"),
}


@pytest.mark.parametrize("case", sorted(GOLDEN))
def test_the_golden_summary_matches_byte_for_byte(tmp_path, monkeypatch, capsysbinary, case):
    answer, flags, golden = GOLDEN[case]

    _report(tmp_path, monkeypatch, capsysbinary, answer, *flags)

    assert (tmp_path / "summary.md").read_bytes() == golden.encode("utf-8")


@pytest.mark.parametrize("flags", [(), ("--advisory",)])
def test_the_same_answer_twice_gives_identical_bytes(tmp_path, monkeypatch, capsysbinary, flags):
    runs = []
    for name in ("first", "second"):
        (tmp_path / name).mkdir()
        runs.append(_report(tmp_path / name, monkeypatch, capsysbinary, D, *flags))

    assert runs[0] == runs[1]
    assert runs[0][1] and runs[0][2]


# ------------------------------------------------------------------------------ the two escapes


def test_a_path_holding_a_forged_command_gives_exactly_the_escaped_annotations(tmp_path, monkeypatch, capsysbinary):
    forged = "src/a.py\n::error::pwned"
    answer = _answer(
        False,
        structural=[{"change": "ADDED", "file": forged, "id": f"a:f{forged}", "kind": "function"}],
        ownership=[{**VIOLATION, "author": "100%\r@x.com", "path": "docs/a,b:c.md"}],
    )

    _, out, _ = _report(tmp_path, monkeypatch, capsysbinary, answer)

    assert out == (
        "::error file=docs/a%2Cb%3Ac.md::commit abc1234 by 100%25%0D@x.com changed docs/a,b:c.md; "
        "owners: bea@x.com, cal@x.com\n"
        "::warning file=src/a.py%0A%3A%3Aerror%3A%3Apwned::function a:fsrc/a.py%0A::error::pwned is in the code "
        "but not in the models (may be within scope.json's volatility)\n"
    )
    assert [line[:9] for line in out.splitlines()] == ["::error f", "::warning"]


def test_a_file_name_with_a_pipe_and_a_link_is_plain_text_in_the_summary(tmp_path, monkeypatch, capsysbinary):
    name = "a|b [click](https://example.com).py"
    answer = _answer(False, structural=[{"change": "ADDED", "file": name, "id": "a:f", "kind": "function"}])

    _, _, summary = _report(tmp_path, monkeypatch, capsysbinary, answer)

    assert r"| ➕ ADDED | function | a:f | a\|b \[click\](https://example.com).py |" + "\n" in summary
    # holds no link's closing bracket and no cell boundary without a backslash before it
    row = summary.splitlines()[8]
    assert row.startswith("| ➕ ADDED")
    assert "](" not in row.replace("\\]", "")
    assert row.replace("\\|", "").count("|") == 5


def test_html_and_a_line_feed_in_a_value_stay_inside_one_row(tmp_path, monkeypatch, capsysbinary):
    difference = {"change": "ADDED", "file": r"a\b.py", "id": "<img src=x> & *bold*\r\n| x |", "kind": "`k`_"}

    _, _, summary = _report(tmp_path, monkeypatch, capsysbinary, _answer(False, structural=[difference]))

    assert summary.splitlines()[7:9] == [
        "|---|---|---|---|",
        r"| ➕ ADDED | \`k\`\_ | &lt;img src=x&gt; &amp; \*bold\*\\r\\n\| x \| | a\\b.py |",
    ]
    assert summary.count("\n") == 11


def test_a_no_verdict_message_is_escaped_and_its_code_is_not(tmp_path, monkeypatch, capsysbinary):
    answer = {"drift": None, "drift_error": {"code": "MODELS_NOT_FOUND", "message": "models/a_b|c.json\n::error::pwned"}}

    code, out, summary = _report(tmp_path, monkeypatch, capsysbinary, answer)

    assert code == 2
    assert out == "::error::No verdict: MODELS_NOT_FOUND: models/a_b|c.json%0A::error::pwned\n"
    line = r"MODELS_NOT_FOUND: models/a\_b\|c.json\\n::error::pwned"
    assert summary == f"{NO_VERDICT}{line}\n\ndrifter 9.9.9\n"


def test_a_name_that_is_not_utf_8_is_written_with_backslashes(tmp_path, monkeypatch, capsysbinary):
    # gives the name as JSON's escape for a lone surrogate, which is what git's surrogateescape leaves
    answer = b'{"aligned": false, "behavioral": [], "ownership": [], "structural": ' \
        b'[{"change": "ADDED", "file": "src/caf\\udce9.py", "id": "a:f", "kind": "function"}], "within_tolerance": false}'
    path = tmp_path / "answer.json"
    path.write_bytes(answer)

    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "summary.md"))
    code = cli.main(["report", str(path)])

    assert code == 1
    assert capsysbinary.readouterr().out == (
        rb"::error file=src/caf\udce9.py::function a:f is in the code but not in the models" + b"\n"
    )
    assert rb"| a:f | src/caf\udce9.py |" in (tmp_path / "summary.md").read_bytes()


# -------------------------------------------------------------------------------------- the caps


def _added(file):
    # builds one ADDED difference in a file of its own
    return {"change": "ADDED", "file": file, "id": f"{file}:f", "kind": "function"}


def _line(level, file):
    # writes the annotation of one _added difference listed beside a violation
    return (
        f"::{level} file={file}::function {file}:f is in the code but not in the models"
        " (may be within scope.json's volatility)\n"
    )


def test_over_the_cap_a_level_shows_nine_findings_and_an_and_n_more_line(tmp_path, monkeypatch, capsysbinary):
    # lists the differences out of order, so the kept ones show the agreed order: structural
    # before behavioral, each by file
    structural = [_added(f"s{n:02}.py") for n in (8, 7, 6, 5, 4, 3, 2, 1)]
    behavioral = [_added(f"b{n:02}.py") for n in (4, 3, 2, 1)]
    answer = _answer(False, structural=structural, behavioral=behavioral, ownership=[VIOLATION])
    eight = "".join(_line("warning", f"s{n:02}.py") for n in range(1, 9))

    code, out, _ = _report(tmp_path, monkeypatch, capsysbinary, answer)

    assert code == 1
    assert out == (
        f"::error file=docs/a.md::{VIOLATION_MESSAGE}\n"
        + eight
        + _line("warning", "b01.py")
        + "::warning::… and 3 more, see the job summary\n"
    )

    code, out, _ = _report(tmp_path, monkeypatch, capsysbinary, answer, "--advisory")

    assert code == 0
    assert out == (
        f"::warning file=docs/a.md::{VIOLATION_MESSAGE}\n" + eight + "::warning::… and 4 more, see the job summary\n"
    )


def test_a_table_of_250_rows_shows_200_and_and_50_more(tmp_path, monkeypatch, capsysbinary):
    answer = _answer(False, structural=[_added(f"s{n:03}.py") for n in range(250)], behavioral=[MODIFIED])

    _, _, summary = _report(tmp_path, monkeypatch, capsysbinary, answer)

    rows = [line for line in summary.splitlines() if line.startswith("| ➕ ADDED")]
    assert rows == [f"| ➕ ADDED | function | s{n:03}.py:f | s{n:03}.py |" for n in range(200)]
    assert (
        "| ➕ ADDED | function | s199.py:f | s199.py |\n\n… and 50 more, see answer.json\n\n### Behavioral differences\n\n"
    ) in summary
    assert summary.count("more, see answer.json") == 1


def test_the_count_line_gives_the_full_counts_when_rows_are_cut(tmp_path, monkeypatch, capsysbinary):
    answer = _answer(False, structural=[_added(f"s{n:03}.py") for n in range(250)])

    _, _, summary = _report(tmp_path, monkeypatch, capsysbinary, answer)

    assert summary.split("\n\n")[1] == "0 violations, 250 differences (250 structural, 0 behavioral)"


CAP = 512 * 1024


def test_one_over_long_row_leaves_the_summary_under_the_byte_cap(tmp_path, monkeypatch, capsysbinary):
    # escapes to four bytes a character, so the one row alone is far over the cap
    long = {"change": "ADDED", "file": "s2.py", "id": "&" * 600_000, "kind": "function"}
    answer = _answer(False, structural=[_added("s1.py"), long, _added("s3.py")], behavioral=[_added("b1.py"), _added("b2.py")])

    _, _, summary = _report(tmp_path, monkeypatch, capsysbinary, answer)

    assert len(summary.encode("utf-8")) <= CAP
    assert summary == (
        "## ❌ Drift\n\n0 violations, 5 differences (3 structural, 2 behavioral)\n\n"
        "### Structural differences\n\n| change | kind | id | file |\n|---|---|---|---|\n"
        "| ➕ ADDED | function | s1.py:f | s1.py |\n| ➕ ADDED | function | s3.py:f | s3.py |\n\n"
        "… and 1 more, see answer.json\n\n"
        "### Behavioral differences\n\n| change | kind | id | file |\n|---|---|---|---|\n"
        "| ➕ ADDED | function | b1.py:f | b1.py |\n| ➕ ADDED | function | b2.py:f | b2.py |\n\n"
        "drifter 9.9.9\n"
    )


def test_many_long_rows_together_stay_under_the_byte_cap(tmp_path, monkeypatch, capsysbinary):
    # holds 300 rows of about 3 KiB each: no row is over-long, the 200 kept would be about 600 KiB
    answer = _answer(False, structural=[_added(f"s{n:03}{'x' * 1500}.py") for n in range(300)])

    _, _, summary = _report(tmp_path, monkeypatch, capsysbinary, answer)

    kept = sum(line.startswith("| ➕ ADDED") for line in summary.splitlines())
    assert CAP - 8192 < len(summary.encode("utf-8")) <= CAP
    assert 0 < kept < 200
    assert f"\n\n… and {300 - kept} more, see answer.json\n\ndrifter 9.9.9\n" in summary


def test_an_over_long_no_verdict_message_is_cut_under_the_byte_cap(tmp_path, monkeypatch, capsysbinary):
    answer = {"drift": None, "drift_error": {"code": "PARSE_FAILED", "message": "é" * 600_000}}

    code, _, summary = _report(tmp_path, monkeypatch, capsysbinary, answer)

    assert code == 2
    assert CAP - 8192 < len(summary.encode("utf-8")) <= CAP
    assert summary.startswith(f"{NO_VERDICT}PARSE_FAILED: ééé")
    assert summary.endswith("é…\n\ndrifter 9.9.9\n")
