# models.py
# JOB: define WHAT a transaction looks like. No logic here, only the vocabulary.

# The columns of every transaction, in the order we save them in the CSV file.
FIELDS = ["id", "date", "kind", "category", "amount", "currency"]

# The only two allowed values for "kind".
KINDS = ["expense", "income"]

# The allowed categories. Anything else will be rejected later.
CATEGORIES = ["food", "transport", "entertainment", "rent", "salary", "other"]

# Release 1 supports one currency only.
CURRENCY = "EUR"