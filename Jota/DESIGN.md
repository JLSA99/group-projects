# Design decisions

## Cleaning decision
Invalid rows are never silently corrected or deleted from the original file.  
`load_and_validate_csv` returns two separate DataFrames: one with only valid rows and one with the invalid rows plus a `reason` column. The original CSV stays untouched.

## Architectural choice
Validation rules stay in `validation.py` (the same function used in Practice 1).  
The pandas analysis module only calls that function; it does not re-implement the rules. This keeps one single source of truth for what makes a transaction valid.