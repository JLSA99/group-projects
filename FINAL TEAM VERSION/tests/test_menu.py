"""The interactive menu runs the same code as the commands. Run: uv run pytest -v"""

from pathlib import Path

from budget_manager import cli, storage

DATA = Path(__file__).parent.parent / "data"


def answers(*typed: str):
    """Stands in for input(): gives the typed answers one by one."""
    queue = iter(typed)
    return lambda prompt: next(queue)


def test_menu_rejects_a_bad_amount_and_keeps_going(tmp_path, capsys):
    path = tmp_path / "t.csv"
    cli.run_menu(
        path,
        read=answers(
            "1", "0", "", "food", "2026-10-02", "",  # amount 0: refused
            "1", "18.50", "", "food", "2026-10-02", "",  # accepted, kind/currency defaults
            "7",
        ),
    )
    out = capsys.readouterr().out
    assert "error: amount must be > 0, got 0" in out
    assert "Added T001" in out
    good, errors, _ = storage.load(path)  # saved straight away, read back from the file
    assert [(t.id, t.kind, t.amount, t.currency) for t in good] == [
        ("T001", "expense", 18.5, "EUR")
    ]
    assert errors == []


def test_menu_analyse_with_filter_matches_the_command(tmp_path, capsys):
    source = str(DATA / "sample_valid.csv")
    cli.main(["--file", source, "analyse", "--month", "2026-10", "--category", "food"])
    from_command = capsys.readouterr().out
    cli.run_menu(Path(source), read=answers("5", "2026-10", "food", "7"))
    from_menu = capsys.readouterr().out
    assert "EUR             3    0.00     97.55   -97.55" in from_menu
    assert from_command in from_menu  # exactly the same tables as the command


def test_menu_export_writes_both_reports(tmp_path, capsys):
    out_dir = tmp_path / "reports"
    cli.run_menu(DATA / "sample_valid.csv", read=answers("6", "", "", str(out_dir), "7"))
    assert sorted(p.name for p in out_dir.iterdir()) == [
        "category_ranking.csv",
        "monthly_summary.csv",
    ]


def test_menu_unknown_choice_and_end_of_input(tmp_path, capsys):
    typed = iter(["9"])

    def read(prompt):
        try:
            return next(typed)
        except StopIteration:  # after "9" the input ends, like Ctrl-D
            raise EOFError from None

    cli.run_menu(tmp_path / "t.csv", read=read)
    out = capsys.readouterr().out
    assert "Please choose a number from 1 to 7." in out
    assert out.rstrip().endswith("Goodbye.")
    assert not (tmp_path / "t.csv").exists()  # nothing was written
