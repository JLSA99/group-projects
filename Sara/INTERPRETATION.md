# Interpretation of the results

The numbers below come from the two reports in `examples/exports/`, written by
`uv run budget export data/sample_valid.csv --out-dir examples/exports`.
Each number names the file it was read from.

## Finding 1: rent is most of the EUR spending

In EUR, the home category (the rent) is 1300.00 of expenses, a share of
68.63% (`category_ranking.csv`). All the other EUR categories together are
594.29, a share of 31.37% (adding the other rows of `category_ranking.csv`).
So home alone is more than double everything else together: cutting small
expenses like transport (2.93%) or health (2.34%) would change the total much
less than any change in the rent.

## Finding 2: October ended better than September, even with more spending

The EUR balance went from 886.10 in September 2026 to 939.61 in October 2026,
which is 53.51 more (`monthly_summary.csv`). Expenses also went up, from 913.90
to 980.39, which is 66.49 more. The balance still grew because income went up
by more: from 1800.00 to 1920.00, which is 120.00 more, thanks to an extra
income in October (`monthly_summary.csv`).

## Limitations

- The data is 22 synthetic rows (`data/sample_valid.csv`) over only two
  months, September and October 2026 (`monthly_summary.csv`). These numbers
  show that the program works; they are not real spending patterns, and two
  months are not enough to call anything a trend.
- Currencies are never converted, so EUR and USD shares cannot be compared.
  USD has no expenses at all, so its shares are N/A (`category_ranking.csv`).
