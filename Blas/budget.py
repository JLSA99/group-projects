"""Launcher: run the budget manager from the project folder.

    python budget.py --help
    python budget.py list

It only tells Python where the code lives (the src folder) and starts it.
"""

import os
import sys

# Add <project>/src to Python's search path, wherever the project is stored.
PROJECT_FOLDER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(PROJECT_FOLDER, "src"))

from budget_manager.cli import main  # noqa: E402  (import after the path fix)

if __name__ == "__main__":
    sys.exit(main())
