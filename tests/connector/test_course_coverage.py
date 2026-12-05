# checks what the course report counts as code: statements a request can run, never import-time lines

from GitHub_Connector import course

SOURCE = '''import os

LIMIT = 3


class Reply:
    status: int = 200

    def text(self):
        return str(self.status)


def answer(value=LIMIT):
    doubled = value * 2
    return doubled
'''


def test_the_total_counts_only_statements_inside_functions(tmp_path):
    (tmp_path / "module.py").write_text(SOURCE, "utf-8")
    statements = course.Statements(tmp_path)

    # counts lines 10, 14 and 15: the import, the constant, the class body and both def lines run at import
    assert statements.count({}) == (0, 3)


def test_an_import_time_line_is_never_covered(tmp_path):
    path = tmp_path / "module.py"
    path.write_text(SOURCE, "utf-8")
    statements = course.Statements(tmp_path)

    # ignores lines 1, 3 and 13, counts line 14
    assert statements.count({str(path): {1, 3, 13, 14}}) == (1, 3)


def test_the_basis_says_import_time_lines_are_left_out():
    assert "inside functions" in course.BASIS
    assert "import-time lines" in course.BASIS
    assert "line coverage" in course.BASIS
