"""Runs every check that CI runs, and stops at the first failure."""

import subprocess
import sys

CHECKS = [
    ["ruff", "format", "--check", "."],
    ["ruff", "check", "."],
    ["mypy"],
    ["pytest"],
]


def run_checks() -> int:
    for check in CHECKS:
        print(f"\n> {' '.join(check)}", flush=True)
        exit_code = subprocess.run([sys.executable, "-m", *check], check=False).returncode
        if exit_code != 0:
            return exit_code
    return 0


if __name__ == "__main__":
    sys.exit(run_checks())
