# Design rationale

## Key decision: the program never saves over the file it imports from

The program always works on its own file (`data/transactions.csv`) and only
reads the sample file, never writes to it. I decided this because saving
writes only the valid transactions: if the program saved into the sample
file, its invalid rows would disappear without any warning, which is exactly
the kind of silent change the brief says to avoid. The program even refuses
to start with `--file data/sample_transactions.csv`. For the same reason, every
change (add, import, undo) is saved immediately and the whole file is
rewritten, so the file on disk always matches what the program shows. This
is also what makes undo safe: undo is not just removing an item from a list
in memory, it is saved to the file, so it still works after the program is
closed and opened again.

## How the files work together

Each file has one job. Only `cli.py` talks to the user and only `storage.py`
touches the disk. The dashed arrow to the sample file is the decision above:
the program reads it, but never writes to it.

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "arial", "lineColor": "#1464A5", "primaryTextColor": "#072146"}}}%%
flowchart TD
    U([User]) -->|chooses a menu option| CLI["cli.py<br/>menu, input and print"]
    CLI -->|checks each answer while typing| VAL["validation.py<br/>rules and categories"]
    CLI -->|calls add, list, report, import, undo| SRV["services.py<br/>Budget class"]
    SRV -->|creates| MOD["models.py<br/>Transaction class"]
    MOD -->|validates every field| VAL
    SRV -->|load and save after every change| STO["storage.py<br/>csv reader and writer"]
    STO -->|reads and writes| DATA[("data/transactions.csv")]
    STO -.->|import only reads| SAMPLE[("data/sample_transactions.csv")]
    STO -->|reads and writes| LIM[("data/limits.csv")]
    TEST["tests/test_core.py"] -.->|tests directly, without the menu| SRV
    TEST -.-> STO
    TEST -.-> VAL

    classDef user fill:#2DCCCD,stroke:#072146,color:#072146
    classDef cli fill:#072146,stroke:#072146,color:#FFFFFF
    classDef logic fill:#004481,stroke:#072146,color:#FFFFFF
    classDef storage fill:#1973B8,stroke:#072146,color:#FFFFFF
    classDef data fill:#D4EDFC,stroke:#1464A5,color:#072146
    classDef test fill:#FFFFFF,stroke:#1973B8,color:#072146,stroke-dasharray:4 3
    class U user
    class CLI cli
    class SRV,MOD,VAL logic
    class STO storage
    class DATA,LIM,SAMPLE data
    class TEST test
```

## Example: adding a transaction

Validation happens twice: once while the user types, so they can fix the
answer right away, and again when the Transaction is created, so nothing
(not even an import or a test) can create an invalid one. The last step
shows the file being rewritten after every change.

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontFamily": "arial", "actorBkg": "#004481", "actorBorder": "#072146", "actorTextColor": "#FFFFFF", "actorLineColor": "#5BBEFF", "signalColor": "#1464A5", "signalTextColor": "#072146", "sequenceNumberColor": "#FFFFFF"}}}%%
sequenceDiagram
    autonumber
    actor U as User
    participant C as cli.py
    participant V as validation.py
    participant S as services.py
    participant M as models.py
    participant St as storage.py
    participant F as transactions.csv
    U->>C: chooses 1 and types each field
    C->>V: validate_date, validate_kind, ...
    V-->>C: clean value, or an error and the question is asked again
    C->>S: budget.add(...)
    S->>M: Transaction(next_id(), ...)
    M->>V: validates every field again
    M-->>S: valid Transaction
    S->>St: save_transactions(path, all transactions)
    St->>F: rewrites the whole file
    S-->>C: the new transaction
    C-->>U: Saved T007 ...
```

## Other decisions in short

- **Unknown categories are rejected, not mapped to "other".** Mapping would
  hide typos like "fod" and the totals by category would be wrong without
  anyone noticing.
- **Values are cleaned but never corrected.** " Food " becomes "food", but a
  negative amount is rejected instead of being made positive, because only
  the user knows what they meant.
- **Reports are calculated per currency.** Adding euros and dollars together
  would give a number that means nothing.
- **Limits are monthly and compared with one month only.** A budget starts
  again every month, so comparing a monthly limit with all-time spending
  would always look "over". Exactly at the limit counts as within it.
- **Only CSV files, no database.** Transactions and limits are both saved
  as CSV files (`category,limit` for the limits), as the course asked. Both
  are read with the same pattern, so a bad limit is reported with its row
  number, just like a bad transaction.

## Reflection (exit ticket)

- **What did I verify?** The report totals against numbers calculated by
  hand (income 1,525.00, expenses 728.40, balance 796.60), and that undo
  still holds after closing and reopening the program (test
  `test_undo_is_saved_and_survives_restart`).

  Those are the **Practice 1** totals for `data/sample_transactions.csv`.
  Running `uv run budget analyze data/sample_transactions.csv` on the same
  file gives expenses 748.40 and balance 776.60 instead, and that difference
  is expected, not a bug: Practice 2 requires only the six columns and
  ignores `subcategory`, so it accepts two rows that Practice 1 rejects —
  T009 (subcategory `cinema`, which does not belong to `food`) at 12.00 and
  T014 (empty subcategory) at 8.00. 728.40 + 12.00 + 8.00 = 748.40.
- **Which boundary changed my design?** The amount `nan`. Python's
  `float("nan")` is accepted, and `nan <= 0` is `False`, so the first version
  of the check let it through. I changed the rule to `not amount > 0` and
  added a maximum (1,000,000) that also rejects `inf`. Later, adversarial
  testing showed that `float()` also accepts `1e3`, `1_000` and digits of
  other alphabets, so now an amount must first match the pattern of a plain
  number (`re.fullmatch`), and a decimal comma like `18,50` gets its own
  message instead of being guessed.
- **What would I refactor next?** Categories are written in the code, so
  adding one means editing `validation.py`. I would load them from a CSV
  file, like the limits already are, so they can change without touching the
  code. I would also add recurring transactions, such as rent, as a
  `RecurringTransaction` subclass of `Transaction` (inheritance, manual 11.1),
  and limits in other currencies.

## Practice 2: invalid rows are quarantined, never deleted

When the program saves the working file, the invalid rows it found when loading are appended to a separate file next to it (`transactions.rejected.csv`), with their row number and the reason. I chose to append instead of rewriting: a rewrite only knows the rows rejected in the current run, so rows quarantined in an earlier run would be lost. Rows from imported files are not quarantined, because the import file is only read and never changes.

The quarantine file is written before the main file. If the main write fails, the bad rows are still in the main file and are quarantined again on the next run: a possible duplicate, but never a loss.

### Cleaning decision

Spaces around a value and upper or lower case are cleaned, because they have only one possible meaning: ` Food ` and `food`, or `eur` and `EUR`, are the same thing. Anything that could mean two things is rejected with a reason and never fixed: a date like `03/04/2026` (March or April?), an amount like `1,500` (1.5 or 1500?), a negative amount, or an amount written as text.

For duplicate ids, the first valid row stays and every later copy is rejected with "first seen on row N". I rejected `keep=False` as an alternative, because it rejects every copy, so the real transaction would be thrown away together with the repeated one.

### A broken line stops the file, a bad value stops only its row

There are two different kinds of problem, and they deserve different answers.

A bad **value** is a problem with one row: the row is excluded, reported with its reason, and the other rows are analysed normally. A bad **line** — one that does not have as many values as the header has names — is a problem with the file, because nothing in it can be trusted. With one value too many, pandas does not complain: it quietly takes the first value as the row label, so `id` is read as `date`, `date` as `kind`, and so on down the line. The row would then be rejected for a reason that has nothing to do with what is actually wrong, and the person would go and fix the wrong column.

So `load_raw` counts the values of every line with the `csv` module (which understands quoting, so `"Rent, July"` is one value) and refuses the whole file, naming the lines. I rejected `pd.read_csv(index_col=False)` as an alternative: it does stop the crash, but it does it by dropping the extra value without telling anyone, which is the silent correction the brief asks us not to make.

The same pass gives each row its real line number, so a blank line in the middle of a file no longer makes every reported row number after it point one line too high.

### Architectural choice

`loading.py`, `analysis.py` and `exporting.py` never print and never ask for input: they return DataFrames or raise errors, and only `cli.py` talks to the user. This way each function can be tested with one assert, and the same functions serve both the terminal commands and the exports. I rejected printing inside the analysis functions, because then they could not be tested without capturing the screen.

The six columns (`id`, `date`, `kind`, `category`, `amount`, `currency`) are required; `subcategory` is optional and ignored by the analysis, so Practice 1 files still load.
