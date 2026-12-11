# Design rationale

## Structure
- `models.py`: what a transaction is, and the allowed values.
- `validation.py`: all the rules (for example, the amount must be above 0).
- `services.py`: add, undo and the plain-Python summary.
- `storage.py`: reads and saves the CSV file, and reports bad rows.
- `analysis.py`: the pandas analysis (overview, monthly summary, ranking).
- `cli.py`: only talks to the user.

## Architectural choice: analysis.py is pure pandas
`analysis.py` receives only a list of valid transactions and returns
DataFrames. It never reads a file, never prints and never asks the user for
anything. The CLI prints the DataFrames and `storage.write_report` saves them.
Because of this, I can test the numbers with small hand-made data, without
files or the terminal. It also means pandas is used for the analysis and not
for the validation: every row goes through the same `make_transaction`
function that Release 1 already used, so a typed command and a file row follow
exactly the same rules.

## Cleaning decision: a row with too many fields makes the file unreadable
When I tested a row with 7 fields in a file with a 6-column header, pandas
did not complain. It silently shifted the columns, so the word "extra" ended up
in the currency column. In another case the extra value was dropped. A budget
tool must not change data without telling the user, so `storage.py` first
reads the file with Python's csv module and stops with a clear message if any
row has more fields than the header. Rows with too few fields are different:
they are reported one by one as incomplete ("missing value for: ...") and the
other rows are still analysed.

## Other decisions
- Duplicate ids: the first row is kept, later rows are reported as invalid.
  Nothing is deleted from the file, because the user must decide which row is right.
- Each currency is analysed separately. Adding EUR and USD would give a number
  that means nothing.
- Category percentage = category total / total expenses of the same currency
  x 100. If that total were 0, the percentage is N/A (there is no division by zero).
  A currency with no expenses simply has no rows in the ranking.
- Exports go to a separate folder and never overwrite the transaction file.
- Undo saves the file straight away, so the file always shows the real data.