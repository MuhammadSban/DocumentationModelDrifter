# v1.3.1 local verification

These results were saved on Windows on 2026-12-13 for the v1.3.1 release commit `7701526`. The merge to `main` (`bd1c74f`, PR #116) has the same Git tree.

| Check | Result |
| --- | --- |
| Initial pytest run | 1,057 passed, 4 failed, 10 skipped |
| Focused pytest rerun | 7 passed, including the four cases that failed in the initial run |
| `pip-audit` | 66 dependencies checked, zero vulnerabilities reported in the scanned set |

The initial pytest run recorded these failures. Each case passed in the focused rerun.

- `tests/connector/test_golden_in_ci.py::test_an_unreachable_fixture_fails_in_ci`
- `tests/test_ruff_shell_rules.py::test_shell_true_is_flagged`
- `tests/test_ruff_shell_rules.py::test_repository_has_no_shell_finding`
- `tests/tester/test_unit_tests.py::test_group_reports_each_test`

[Saved dependency audit](pip-audit.json)
