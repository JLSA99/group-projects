# Design rationale

## Release 1
The program is split into layers that each have one job: `models` says what a
transaction is, `validation` holds every rule, `services` does the budget logic,
`storage` reads and writes the CSV file, and `cli` only talks to the user.
All validation goes through one function, `make_transaction`, so a typed
command and a row loaded from the file follow exactly the same rules.

## Release 2: one architectural choice
The pandas code is a new layer, `analysis.py`, next to `services.py`. Its functions
take a DataFrame and return a DataFrame: they never print, never ask for input and
never write the transaction file. The CLI calls them and decides how to show the
result. This is why every summary can be tested with a small file and an exact
expected number. `analysis.py` still checks each row with Release 1's
`make_transaction`, so the two releases can never disagree about what a valid
transaction is.

## Release 2: one cleaning decision
Bad rows are reported, never fixed. The file is read with every column as text
(`dtype=str`), so pandas doesn't guess types or turn empty cells into NaN behind
our back. Each bad row is listed with its row number and the reason, and it's left
out of the analysis, but it stays in the file. For a duplicated id I report every
copy as invalid instead of keeping the first one: two rows with the same id but
different amounts are ambiguous, and picking one would be a silent guess.
