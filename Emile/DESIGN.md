# How it works

The budget-manager is split into layers, and each layer has a certain job. models.py says what a transaction is, validation.py keeps all the rules, services.py takes care of the Release 1 budget logic, analysis.py does the Release 2 analysis with pandas, storage.py reads and writes the CSV file, and cli.py talks to the user. Dependencies point toward the business logic: cli uses services, analysis and storage, but services and analysis never ask for input or print, so the summaries and the rules can be tested without typing anything into the terminal.

## Architectural choice: one loader, pandas after validation

Release 1 and Release 2 read a file the same way: storage.load checks every row with the rules in validation.py (all of them go through make_transaction) and returns the valid transactions, a "Row N: reason" message for every row it leaves out, and those rows exactly as they were. Only the valid transactions become a pandas DataFrame (analysis.to_frame), with one derived column, the month (YYYY-MM).

I chose this instead of validating a second time with pandas because:
- there is one set of rules, so a row is never valid in one command and invalid in another;
- the row numbers in the messages are the real lines of the file, empty lines included;
- the pandas code only ever sees clean data, so the analysis (groupby, pivot_table, filters) stays short and needs no checks for broken values.

The analysis functions return DataFrames and never print; cli.py prints them and export_reports writes them. Every total is grouped by currency first, so amounts in different currencies are never added together.

## Cleaning decision: duplicate ids, and never changing the data

Duplicate ids follow one rule. An exact copy of a row (all six values the same, so 4.0 and 4.00 count as the same amount) is counted once, and the copy is reported. Rows that share an id but have different values are all left out and reported, because there is no way to tell which one is right; keeping the first or the last would be a silent guess.

The program never corrects or deletes a record. Invalid rows are only left out of the calculations. When add or undo saves the file, the left-out rows are written back unchanged after the valid ones (Practice I feedback), and a new transaction never gets the id of a left-out row. analyse never writes, and export refuses to write over the transaction file.

Undo saves the file straight away. The file on disk is therefore always the source of truth, even if the program crashes right after an undo.
