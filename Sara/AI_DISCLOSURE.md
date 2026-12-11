# AI Disclosure

I used generative AI in this practice. This file says which tool, on which
files, why, what I did myself, and two concrete examples of AI output that I
checked against an expected result.

## 1. Tool used, and what it touched

**Tool:** Claude (Anthropic), used through Claude Code in the terminal.

The history of this repository is marked with git tags, so anyone can check
out each stage and see exactly what changed between them:

| Tag | Commit | What it marks |
|---|---|---|
| `practice-1-baseline` | `79017d6` | Practice 1 as I submitted it, before any of this |
| `feedback-and-setup` | `8988756` | after the Practice 1 feedback, with pandas and pytest added |
| `my-own-work-assisted-by-ai` | `2bee493` | the end of my own work on Practice 2 |
| `ai-adversarial-review` | four commits later | the final review, which is AI work, not mine |

To see what the AI changed at the end, and nothing else:

```bash
git log  my-own-work-assisted-by-ai..ai-adversarial-review --oneline --no-merges
git diff my-own-work-assisted-by-ai..ai-adversarial-review
```

There are two points where I used AI, and the tags are where they fall.

### First use — planning, and the exercise notebook

This is the AI help that is inside `my-own-work-assisted-by-ai`: the tag is
named that way because the work up to it is mine, with the AI used to plan it
and to turn the plan into exercises.

I asked the AI to split everything that needed to be built in this practice
into pull requests and commits, and then to turn that plan into a notebook
where each small commit works like an exercise, so I could build the practice
step by step. That notebook is in the repository as
**`Practice_2_exercises.ipynb`**.

Files the AI wrote in this first use: `Practice_2_exercises.ipynb`.

### Building — my own work, up to `my-own-work-assisted-by-ai`

The AI gave me the git commands to use. I solved each exercise myself, put my
results into Practice 2, and ran the commits and pull requests myself. That is
everything from `feedback-and-setup` to `my-own-work-assisted-by-ai`: the code
in those commits is my own work, which is what the tag's name records.

### Second use — the final adversarial check, `ai-adversarial-review`

At the end I asked the AI for an adversarial and evaluation check against the
brief: to attack my program the way an examiner would. It found seven badly
handled inputs, wrote the fixes and the tests for them, and corrected and
completed the documentation.

This part is **not my own work**, and it has its own tag so that it can be
separated from everything before it. Every change in it is listed commit by
commit in section 4, and the two examples in section 3 come from it.

### Small pieces marked in the code itself

A few standard library calls came from asking "is there a standard tool for
this?" while building Practice 1. Each is marked with a comment where it is
used:

- `date.fromisoformat` in `validation.py` (checking that a date really exists).
- `.parent`, `.stem`, `os.replace`, `os.fsync`, `path.with_name`, `.unlink`
  in `storage.py` (the atomic write, so a crash halfway never damages a file).
- `.is_file()` in `services.py` and `.center()` in `cli.py`.

These are not covered by the course manual. I looked each one up in the
Python documentation before using it.

## 2. Why I used it, and what I did myself

I used AI for two things: to break a large practice into commits small enough
that I could do one at a time and actually understand each one, and at the end
to attack my own work harder than I could attack it myself.

Working through the notebook was not copying: for each exercise I read what it
asked and wrote the code myself. What is mine:

- **The code in `src/budget_manager/`**, both the Practice 1 files that
  Practice 2 is built on (the validation rules and their messages, the
  `Transaction` model, the `Budget` class, the CSV storage layer) and the new
  Practice 2 files, apart from the fixes listed in section 4.
- **The expected values in `tests/EXPECTED.md`**, calculated by hand from the
  sample rows and not with the program they are used to test. This is what
  makes the tests worth anything: if I had taken the expected numbers from my
  own output, every test would pass even if the program were wrong.
- **The sample files**, chosen so that each one tests something: the boundary
  rows T009 (2026-09-30) and T010 (2026-10-01) for the month split, USD with
  income only so the shares have to be N/A without dividing by zero, and one
  invalid row per kind of problem in `sample_invalid.csv`.
- **`DESIGN.md`, `INTERPRETATION.md` and the body of `README.md`**, including
  the two findings and the explanations in section 3 of the README.
- **Running and checking everything**: the numbers in `INTERPRETATION.md` are
  read from the exported reports, and the command outputs shown in the README
  are real output, not written by hand.

I understand the code I submitted, including the parts that came through the
notebook, and section 3 of the README explains the three hardest parts
(monthly grouping, the category percentage, invalid-row handling) in my own
words.

## 3. Two concrete examples of AI output that I checked

### Example 1 — a crash the review found, and the fix I accepted

**Input.** A CSV line with one value too many for its header:

```
id,date,kind,category,amount,currency
T001,2026-09-01,expense,food,10.00,EUR,extra
```

run as `uv run budget analyze that_file.csv`.

**Expected result.** One line starting with `error:`, naming the bad line.
My README already promised "never a Python traceback", so anything else is a
broken promise as well as a bad message.

**Actual result, before the fix.** A raw traceback ending in
`TypeError: can only concatenate str (not "int") to str`, from
`df["row_number"] = df.index + 2` in `load_raw`. The cause was not obvious:
when a line has more values than the header has names, pandas quietly uses
the first value (`T001`) as the row *label* instead of as the `id`, so the
index becomes text and `df.index + 2` fails. Every other value on that line
also lands one column to the left, so the id would have been read as the
date.

**Correction I made.** I did not accept the AI's first suggestion, which was
to pass `index_col=False` to `pd.read_csv`. I checked what it does and it
makes pandas *drop* the extra value silently — exactly the silent correction
the brief forbids. Instead the file is now refused: `scan_lines` in
`loading.py` reads the file with the `csv` module, which can count the real
values on each line, and `load_raw` raises `BudgetDataError` naming the line
and how many values it has. Tests:
`test_line_with_too_many_values_is_refused` and
`test_line_with_too_few_values_is_refused`.

Checking `scan_lines` against pandas found a second, smaller thing I had not
asked about: `csv.reader` returns blank lines but `pd.read_csv` skips them,
so the two disagree about line numbers. A blank line in the middle of a file
made every reported row number after it one too low. `scan_lines` now skips
blank lines, and `test_blank_line_does_not_shift_row_numbers` pins it.

### Example 2 — an AI-written test that passed once and then failed

**Input.** `uv run pytest` run twice in a row, on the first draft of
`test_nested_out_folder_is_created`. That draft put its output folder
*inside* the folder another test already used:

```python
NESTED_FOLDER = Path("tests/tmp_test_new_folder/2026/reports")
```

**Expected result.** Both runs pass. A test suite that only passes on a
clean checkout is not telling the truth about the code.

**Actual result.** Run 1: `8 passed`. Run 2:

```
FAILED tests/test_exporting.py::test_out_folder_is_created
OSError: [Errno 66] Directory not empty: 'tests/tmp_test_new_folder'
```

The test above it, `test_out_folder_is_created`, starts by deleting its
folder with `.rmdir()`, which only works on an empty folder. The new test
had left a `2026/` folder inside it, so the second run could not clean up.
The failure was in a test nobody had touched, which is the kind of thing
that is painful to debug later.

**Correction I made.** The nested test got its own top-level folder,
`tests/tmp_test_nested/`, with a comment saying why it cannot live inside
the other one. I then ran the suite twice to confirm: `89 passed`, twice.
I now re-run the suite twice whenever a test writes to disk.

The general lesson I took from this one: a test passing is not evidence
that it is a good test. This one would have been committed green.

## 4. Commit log of `ai-adversarial-review`

Every commit of the final review, and what the AI changed in it. These are the
commits between `my-own-work-assisted-by-ai` and `ai-adversarial-review`:

```bash
git log my-own-work-assisted-by-ai..ai-adversarial-review --oneline --no-merges
```

lists exactly the four subject lines below and nothing else. (`--no-merges`
hides the merge commit that brought the branch into `main`; without it that
merge appears too.)

| Commit subject | What the AI changed, and why |
|---|---|
| `fix(loading): make every bad file say what is wrong, and pin the rules` | `load_raw` crashed with a raw traceback on four inputs: a line with the wrong number of values, a folder given instead of a file, a file that is not UTF-8, and a file pandas cannot parse. It also accepted three headers silently: a name written twice (pandas renames the second to `amount.1` and drops a value), and a column called `row_number` or `reason`, which the program overwrites with its own. All seven now raise `BudgetDataError` with a message that says what to fix. Added `scan_lines`, which also gives `row_number` the real line number, so a blank line no longer shifts it. The same file gained 45 parametrised tests checking that the rules in `validation.py` and the rules in `loading.py` give the same verdict on the same value, because the two copies could have drifted apart unnoticed. `tests/test_loading.py`: 13 tests → 65. |
| `fix(exporting): create nested output folders and refuse a file as --out-dir` | `export_reports` used `mkdir(exist_ok=True)`, so `--out-dir reports/2026` crashed with `FileNotFoundError` and `--out-dir README.md` with `FileExistsError`. Added `prepare_out_dir`, which creates parent folders and raises `ValueError` when the path is a file, before anything is written. Four tests added, two of them in `tests/test_cli.py`, including one that runs every broken command and asserts that none of them prints a traceback. |
| `test: keep all three currencies apart, and record the new expected values` | `GBP` was accepted by `validation.py` but never appeared in a sample file or a test, so a third currency was never actually exercised. Added `test_all_three_currencies_stay_separate`, and put the expected values for it and for every other new assertion into `tests/EXPECTED.md`. |
| `docs: explain the three key parts, correct the claims, finish this file` | The brief asks AI-assisted work to explain, in my own words, how monthly grouping, the category percentage and invalid-row handling work; `README.md` had only the percentage. It also contained two claims that were not true: that every command exits 0 or 1 (`argparse` usage errors exit 2) and, in `DESIGN.md`, totals for `sample_transactions.csv` that are the Practice 1 numbers, while Practice 2 prints different ones for the same file because it ignores `subcategory`. Both are now corrected and explained. The notebook's closing cell still listed this file and `examples/exports/` as unfinished, which was no longer true, so it was replaced. Test counts and badge 79 → 136, the `XXXXXXX` commit placeholder removed, and this disclosure rewritten to the structure section 6 of the brief asks for. |

## Responsibility

I have read and understood every change in this repository, including the
ones the AI wrote, and I take full responsibility for all of it.

