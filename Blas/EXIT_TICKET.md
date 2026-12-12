# Exit ticket

**What did you verify?**
That `add -5`, `add 0`, `add abc` and `add 18.505` are all rejected with exit
code 2 and that the data file is not even created
(`test_boundary_amount_zero_is_rejected_and_smallest_is_accepted` and
`test_boundary_negative_and_text_amounts_are_rejected`). Also that the sample
file gives exactly 3 valid rows and 9 messages, and that the valid sample gives
income 2650.00, expenses 1143.10 and balance 1506.90.

**Which boundary changed your design?**
A file with a bad row. My first idea was to skip bad rows and continue, but
the next `add` or `undo` would save the file again and the skipped rows would
disappear for ever. So now a file with any bad row is refused completely
(exit code 1), and `validate` lists all of them.
Another one: `0.1 + 0.2` is `0.30000000000000004`, so sums are rounded to
2 decimals every time (`test_summary_cents_are_exact`).

**What would you refactor next?**
`storage.load_transactions`: it mixes reading the CSV with checking the
rows and the duplicate ids. In Release 2 I would separate "read rows" from
"check rows", and store money as whole cents instead of `float`.
