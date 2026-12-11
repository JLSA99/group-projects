"""
test_cli.py - Tests for the Practice 2 commands of budget_manager/cli.py.

Each test calls main([...]) directly with the words that would follow
"uv run budget" in the terminal, checks the exit code it returns (0 ok,
1 error) and reads what it printed. Expected values come from
tests/EXPECTED.md.

capsys is a pytest helper: a test that asks for it as a parameter gets
everything printed during the test. capsys.readouterr() returns it as
.out (normal output) and .err (sys.stderr, where errors go).

How to run (from the project folder):
    uv run pytest -q

Tools used:
- assert with exact expected values (manual 10.8).
- pathlib: .exists(), .unlink() (manual 7.2, same as test_core.py).
- "in" and "not in" to look for text in the output.
- pytest's capsys to read what main printed.
"""

from pathlib import Path

from budget_manager.cli import main

VALID_SAMPLE = "data/sample_valid.csv"
INVALID_SAMPLE = "data/sample_invalid.csv"

# Temporary folder only for these tests. Its name starts with tmp_test_,
# so .gitignore already keeps it out of Git.
EXPORT_DIR = Path("tests/tmp_test_cli_exports")
MONTHLY_REPORT = EXPORT_DIR / "monthly_summary.csv"
RANKING_REPORT = EXPORT_DIR / "category_ranking.csv"


def delete_if_exists(path: Path) -> None:
    """Delete a temporary file, so a leftover file never makes a test pass."""
    if path.exists():
        path.unlink()


def test_analyze_valid_sample(capsys) -> None:
    # From tests/EXPECTED.md: EUR balance, home share, and N/A for USD.
    assert main(["analyze", VALID_SAMPLE]) == 0
    output = capsys.readouterr().out
    assert "1825.71" in output
    assert "68.63" in output
    assert "N/A" in output


def test_analyze_missing_file(capsys) -> None:
    # A clear error line, never a Python traceback.
    assert main(["analyze", "tests/does_not_exist.csv"]) == 1
    captured = capsys.readouterr()
    assert "does_not_exist.csv" in captured.err
    assert "Traceback" not in captured.out + captured.err


def test_analyze_invalid_sample(capsys) -> None:
    # The invalid rows are reported, then the valid ones are analyzed.
    assert main(["analyze", INVALID_SAMPLE]) == 0
    output = capsys.readouterr().out
    assert "7 rows were invalid" in output
    assert "duplicate id T001" in output


def test_filter_month_and_category(capsys) -> None:
    # From tests/EXPECTED.md: T003, T005, T008, T009; T010 is in October.
    exit_code = main(
        ["filter", VALID_SAMPLE, "--month", "2026-09", "--category", "food"]
    )
    assert exit_code == 0
    output = capsys.readouterr().out
    assert "T003" in output
    assert "T009" in output
    assert "T010" not in output


def test_filter_bad_month(capsys) -> None:
    # "2026-5" is not YYYY-MM: exit code 1 and a message with the format.
    assert main(["filter", VALID_SAMPLE, "--month", "2026-5"]) == 1
    assert "YYYY-MM" in capsys.readouterr().err


def test_bad_inputs_never_show_a_traceback(capsys) -> None:
    # The README promises that every error is one line starting with
    # "error:", never a Python traceback. Each of these used to crash.
    bad_commands = [
        # A folder instead of a file.
        ["analyze", "data"],
        # --out-dir pointing at a file that already exists.
        ["export", VALID_SAMPLE, "--out-dir", "README.md"],
        # A month that does not exist.
        ["filter", VALID_SAMPLE, "--month", "2026-13"],
        # A currency that is not accepted.
        ["filter", VALID_SAMPLE, "--currency", "JPY"],
    ]
    for command in bad_commands:
        assert main(command) == 1, command
        captured = capsys.readouterr()
        assert "Traceback" not in captured.out + captured.err, command
        assert captured.err.startswith("error: "), command


def test_export_into_a_nested_folder(capsys) -> None:
    # --out-dir with a folder above it that does not exist yet.
    nested = EXPORT_DIR / "2026" / "october"
    delete_if_exists(nested / "monthly_summary.csv")
    delete_if_exists(nested / "category_ranking.csv")
    assert main(["export", VALID_SAMPLE, "--out-dir", str(nested)]) == 0
    assert (nested / "monthly_summary.csv").exists()
    assert (nested / "category_ranking.csv").exists()


def test_export_writes_both_reports(capsys) -> None:
    # Both reports are written into the folder given with --out-dir.
    delete_if_exists(MONTHLY_REPORT)
    delete_if_exists(RANKING_REPORT)
    assert main(["export", VALID_SAMPLE, "--out-dir", str(EXPORT_DIR)]) == 0
    assert MONTHLY_REPORT.exists()
    assert RANKING_REPORT.exists()
