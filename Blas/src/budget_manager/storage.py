"""storage.py - everything that touches files: load, save, lock, backup.

This module knows about CSV files and folders, but it knows nothing
about the command line and nothing about budget rules.
"""

import csv
import os

from budget_manager.models import FIELDS, make_transaction
from budget_manager.validation import check_transaction


class StorageError(Exception):
    """Raised for file problems the user can fix (lock held, no file...)."""

    pass


def format_amount(amount):
    """18.5 -> '18.50' (money is always written with 2 decimals)."""
    return "%.2f" % amount


def make_folder(folder):
    """Create a folder if it does not exist yet."""
    if folder != "" and not os.path.isdir(folder):
        os.makedirs(folder)


def load_transactions(path):
    """Read the CSV file.

    Returns a pair (transactions, errors).
    - A file that does not exist yet means "no transactions" (no errors).
    - Every invalid row adds a message such as "Row 4: amount must be > 0
      (got '-5')". Row 1 is the header, so the first transaction is row 2.
    - If there is any error, the caller must NOT save (see DESIGN.md).
    """
    transactions = []
    errors = []
    if not os.path.exists(path):
        return transactions, errors

    with open(path, "r", newline="", encoding="utf-8-sig") as csv_file:
        reader = csv.DictReader(csv_file)
        if reader.fieldnames != FIELDS:
            header = ",".join(FIELDS)
            errors.append("Row 1: the header must be exactly: " + header)
            return transactions, errors

        used_ids = {}  # id -> row number where it first appeared
        for row in reader:
            row_number = reader.line_num
            if None in row:
                errors.append("Row " + str(row_number) + ": too many columns")
                continue
            if None in row.values():
                errors.append("Row " + str(row_number) + ": too few columns")
                continue

            problems = check_transaction(row)
            if row["id"] in used_ids:
                problems.append(
                    "id " + row["id"] + " was already used in row "
                    + str(used_ids[row["id"]])
                )
            else:
                used_ids[row["id"]] = row_number

            if problems:
                for problem in problems:
                    errors.append("Row " + str(row_number) + ": " + problem)
                continue

            transactions.append(
                make_transaction(
                    row["id"], row["date"], row["kind"], row["category"],
                    float(row["amount"]), row["currency"],
                )
            )
    return transactions, errors


def save_transactions(path, transactions):
    """Write the whole list to the CSV file, safely.

    We first write a temporary file and only then replace the real one.
    If the program crashes in the middle, the old file is still intact:
    the file on disk is always either the old state or the new state.
    """
    make_folder(os.path.dirname(path))
    temp_path = path + ".tmp"
    with open(temp_path, "w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        for transaction in transactions:
            row = dict(transaction)
            row["amount"] = format_amount(transaction["amount"])
            writer.writerow(row)
        csv_file.flush()
        os.fsync(csv_file.fileno())
    os.replace(temp_path, path)


def acquire_lock(path):
    """Create <file>.lock. Fails if it exists: another run is in progress."""
    make_folder(os.path.dirname(path))
    lock_path = path + ".lock"
    try:
        lock_file = open(lock_path, "x")
    except FileExistsError:
        raise StorageError(
            "another run seems to be in progress (lock file '" + lock_path
            + "' exists). If you are sure no other run is active, delete it."
        )
    lock_file.write(str(os.getpid()))
    lock_file.close()
    return lock_path


def release_lock(lock_path):
    """Remove the lock file (does nothing if it is already gone)."""
    if os.path.exists(lock_path):
        os.remove(lock_path)


def read_bytes(path):
    with open(path, "rb") as file:
        return file.read()


def make_backup(path, folder, stamp, keep):
    """Copy the data file to <folder>/<name>-<stamp>.csv and verify it.

    - Never overwrites an existing backup.
    - Checks that the copy has the same content as the original.
    - Keeps only the newest `keep` backups of this file.
    Returns the path of the new backup.
    """
    if not os.path.exists(path):
        raise StorageError("there is no data file to back up: '" + path + "'")

    make_folder(folder)
    base_name = os.path.splitext(os.path.basename(path))[0]
    backup_path = os.path.join(folder, base_name + "-" + stamp + ".csv")
    if os.path.exists(backup_path):
        raise StorageError("backup already exists, not overwriting: " + backup_path)

    original = read_bytes(path)
    with open(backup_path, "xb") as backup_file:
        backup_file.write(original)

    # Verify: do not assume the write worked.
    if read_bytes(backup_path) != original:
        os.remove(backup_path)
        raise StorageError("backup verification failed (copy differs from original)")

    delete_old_backups(folder, base_name, keep)
    return backup_path


def delete_old_backups(folder, base_name, keep):
    """Keep only the newest `keep` backups. Names sort by their timestamp."""
    names = []
    for name in os.listdir(folder):
        if name.startswith(base_name + "-") and name.endswith(".csv"):
            names.append(name)
    names.sort()
    while len(names) > keep:
        oldest = names.pop(0)
        os.remove(os.path.join(folder, oldest))
