# AI disclosure

## Release 1 (Practice 1)

Tool: Claude (Anthropic), used through Claude Code.

Claude (Anthropic), including Claude Code, wrote or fixed the code, the tests
and the documentation in this project (README.md and this file included).
Claude Code also applied the latest fixes (amount and date edge cases, the
missing-value check, and refusing add/undo on a file with invalid rows),
ran the tests and made the git commit.

What I used it for:
- A step-by-step guide for this practice, following the professor's brief.
- Code for models.py, validation.py, services.py, storage.py and cli.py,
  the sample data and the tests. I typed or pasted each file myself,
  ran every command and checked the output against what I expected.

Why: to see how a layered, tested project is put together, which I had not
built before.

What I checked and can explain:
- All the rules are in one file (`validation.py`). Typed commands and rows
  from the CSV file both go through it, so they follow the same rules.
- Bad input is refused with a clear message, like "Row 5: amount must be > 0".
  I don't fix anything silently.
- Undo saves the file right away. That way the file is always correct, even if
  the program crashes after an undo.
- The code is split into cli, services and storage. This way I can test the
  logic without typing anything or using files.
- I ran the tests and the sample data, and everything worked.

## Release 2 (Practice 2)

### 1. Tool, and what it generated or changed
Claude (Anthropic), through Claude Code. It wrote:
- `src/budget_manager/analysis.py` (load, check, overview, monthly summary, ranking, filter, export)
- the new commands in `cli.py` (`check`, `analyse`, `filter`, `export`)
- the id rule `check_id` in `validation.py`, the extra currencies in `models.py`,
  and the currency guard in `services.summarize`
- `tests/test_analysis.py` and one new test in `tests/test_budget.py`
- the two Release 2 sample files, the exported reports, and the Release 2 parts of
  README.md and DESIGN.md

### 2. Why, and what I decided
I used it to work fast on a deadline and to see how pandas fits into the layers I
already had from Release 1. I decided to keep Release 1's validation as the single set
of rules, to report bad rows instead of fixing them, to treat every copy of a duplicate
id as invalid, and to split every total by currency. I ran every command and test.

### 3. Two AI outputs I checked
1. **Monthly expenses.** Input: `uv run budget --file data/release2_valid.csv analyse`.
   Expected: EUR expenses for October, added up by hand from the file
   (720 + 42.30 + 13.50 + 27.80 + 31.99 + 55.10 + 40 + 19.90 + 24) = 974.59.
   Actual: 974.59. No correction needed.
2. **Ids.** Input: a row with an empty id. Expected: the row is rejected, because the
   brief asks to validate ids. Actual: it was accepted, because Release 1 never checked
   ids. Correction: added `check_id` (an id must look like T001) and the test
   `test_bad_id_is_reported`.

Another one: with USD rows added, Release 1's `summary` would have added EUR and USD
together. Correction: `summarize` now refuses a file with several currencies and
points to `analyse`.

### 4. In my own words
- **Monthly grouping:** every date gets a month like 2026-10. Then the script groups by
  currency and month and adds up the income and expenses separately, the balance is
  calculated by subtracting expenses from the income, in a month with no income it gives
  0 and not an empty cell.
- **Category percentage:** the script adds up what I spent in each category and divides it
  by everything I spent in the same currency, multiplied by 100. If I had no spending it
  shows N/A to avoid an error from dividing by zero.
- **Invalid rows:** the script reads the file as text so pandas doesn't change anything, and
  every row goes through the same make_transaction as the first assignment. If a row breaks
  a rule, the script keeps its row number and the reason, e.g. "Row 7: amount must be > 0".
  Duplicate ids are checked first and both copies are marked invalid, because there's no way
  to know which of the two is the right one without some fancy algorithm we haven't covered.
  The bad rows are left out of the totals but never deleted from the file.
