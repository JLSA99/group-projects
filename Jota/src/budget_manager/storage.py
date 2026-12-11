# storage.py
# This will load transactions from a file and re-validate every record.

import json
from pathlib import Path

from budget_manager.validation import validate_transaction


def load_from_json(path):
    """Load a JSON file of transactions and re-validate each one.

    Returns a list of clean dictionaries.
    Raises a clear error if the file is missing or any record is invalid.
    """
    path = Path(path)

    # Handle a missing file with a clear message.
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    # Read the JSON.
    try:
        raw_list = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"{path} is not valid JSON: {error}")

    if not isinstance(raw_list, list):
        raise ValueError(f"{path} must contain a JSON list of transactions.")

    # Re-validate every record (resolving the feedback from prof.).
    clean_records = []
    for index, raw in enumerate(raw_list, start=1):
        # validate_transaction returns a cleaned dict or raises ValueError.
        clean = validate_transaction(raw, row=index)
        clean_records.append(clean)

    return clean_records