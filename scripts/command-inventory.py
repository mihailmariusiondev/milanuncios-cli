#!/usr/bin/env python3
"""Regenerate the command inventory in README.md from native CLI help."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
START = "<!-- command-inventory:start -->"
END = "<!-- command-inventory:end -->"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if README.md is out of sync")
    args = parser.parse_args()
    env = {**os.environ, "COLUMNS": "100", "LC_ALL": "C", "PYTHON_COLORS": "0"}
    env.pop("CLI_NO_ACTIONS", None)
    help_text = subprocess.check_output(
        [sys.executable, str(ROOT / "milanuncios"), "--help"],
        env=env,
        text=True,
    ).rstrip()
    readme = ROOT / "README.md"
    current = readme.read_text()
    before, tail = current.split(START)
    _, after = tail.split(END)
    updated = "\n".join((before + START, "```text", help_text, "```", END + after))
    if args.check:
        if current != updated:
            parser.exit(1, "README command inventory is stale. Run scripts/command-inventory.py.\n")
    elif current != updated:
        readme.write_text(updated)


if __name__ == "__main__":
    main()
