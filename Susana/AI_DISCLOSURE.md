# AI disclosure

I used Claude to help with this assignment.

What Claude did:

- It gave me a step-by-step guide on what is needed for this part 2 of the assignment.
- It checked the code to make sure it ran successfully for the files inside src / budget_manager folder as well as the tests folder.

What I did:

- I created every file myself and wrote code into it.
- I ran all the commands, the two sample files and the tests (all 27 pass), and compared the results with the numbers in the README.
- I ran two examples explained below.

**Example 1: a row with too many fields**
- Input: header `id,date,kind,category,amount,currency` and the row `T001,2026-09-01,expense,food,5.00,EUR,extra` (7 fields).
- Expected: an error that says which row is wrong.
- Actual (pandas alone): no error, and the word `extra` ended up in the currency column.
- Correction: `check_row_lengths` reads the file with the csv module first. Now the program prints `error: data/too_long.csv cannot be read safely. Row 2 has 7 fields but the header has 6. Fix these rows first.`

**Example 2: a date without dashes**
- Input: `uv run budget add 5 --category food --date 20260901`
- Expected: an error, because the rule is YYYY-MM-DD.
- Actual (only `date.fromisoformat`): Python accepts `20260901`.
- Correction: `check_date` also checks the pattern `\d{4}-\d{2}-\d{2}`. Now the program prints `error: date must be a real day written as YYYY-MM-DD, got '20260901'`



What I can explain

- Monthly grouping: Each transaction gets a month label from its date, like 2026-09. The program puts together all the transactions with the same currency and month, adds up the income and the expenses, and the balance is income minus expenses.
- Category percentage: For each category, I add up the expenses and divide by the total expenses of the same currency and then multiply by 100. If the total is 0, it shows N/A instead of dividing by zero.
- Invalid rows: The program reads the file but never changes it. A bad row is reported with its row number and the reason, and it is left out of the analysis. It is neither fixed nor deleted.