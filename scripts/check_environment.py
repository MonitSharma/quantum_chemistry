#!/usr/bin/env python3
"""Verify that the active environment matches requirements-qtm.txt exactly.

The Guppy/HUGR stack has a broad transitive dependency range, but adjacent HUGR
releases are not necessarily runtime compatible.  An ordinary ``uv pip install``
of another package can therefore leave imports working while breaking HUGR
compilation.  Run this preflight before any Nexus upload.
"""

from __future__ import annotations

import argparse
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
REQUIREMENTS = ROOT / "requirements-qtm.txt"
PIN = re.compile(r"^([A-Za-z0-9_.-]+)==([^\s;]+)$")


def pinned_requirements() -> list[tuple[str, str]]:
    pins = []
    for raw in REQUIREMENTS.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = PIN.match(line)
        if match is None:
            raise SystemExit(f"Unsupported unpinned requirement: {line}")
        pins.append(match.groups())
    return pins


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--compile-smoke",
        action="store_true",
        help="also compile the small generated Guppy program locally",
    )
    args = parser.parse_args()

    mismatches = []
    for package, expected in pinned_requirements():
        try:
            actual = version(package)
        except PackageNotFoundError:
            actual = "not installed"
        if actual != expected:
            mismatches.append((package, expected, actual))

    if mismatches:
        print("Environment does not match requirements-qtm.txt:")
        for package, expected, actual in mismatches:
            print(f"  {package}: expected {expected}, found {actual}")
        print("\nRepair with:")
        print("  uv pip sync --python .venv-qtm/bin/python requirements.txt")
        return 1

    print(f"Environment matches all {len(pinned_requirements())} pinned packages.")

    if args.compile_smoke:
        import sys

        sys.path.insert(0, str(ROOT / "chemistry" / "sqd"))
        from guppy_ansatz import build_hugr

        package, n_parameters, n_qubits = build_hugr(2, (1, 1), depth=1)
        print(
            "Guppy -> HUGR compile passed "
            f"({n_qubits} qubits, {n_parameters} hops, {type(package).__name__})."
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
