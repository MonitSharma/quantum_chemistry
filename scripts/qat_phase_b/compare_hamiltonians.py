"""Compare two FCIDUMP sources for the Phase-B exact-instance gate.

This deliberately does not infer equivalence from matching headers.  Integral
arrays are compared after parsing with PySCF, and the JSON report records both
byte hashes and numerical differences.  A nonzero difference above the
declared tolerance is a blocker for QAT claims.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from pyscf import ao2mo
from pyscf.tools import fcidump


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def summarize(a: np.ndarray, b: np.ndarray) -> dict[str, float | int]:
    difference = np.abs(np.asarray(a) - np.asarray(b))
    return {
        "max_abs_difference": float(difference.max(initial=0.0)),
        "mean_abs_difference": float(difference.mean()),
        "rms_difference": float(np.sqrt(np.mean(difference * difference))),
        "nonzero_entries": int(np.count_nonzero(difference)),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tracker", type=Path, required=True)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--tolerance", type=float, default=1e-10)
    args = parser.parse_args()

    tracker = fcidump.read(str(args.tracker), verbose=False)
    repository = fcidump.read(str(args.repository), verbose=False)
    tracker_ecore = float(tracker.get("ECORE", tracker.get("ecore", 0.0)))
    repository_ecore = float(repository.get("ECORE", repository.get("ecore", 0.0)))
    identity = {
        "norb_matches": tracker["NORB"] == repository["NORB"],
        "nelec_matches": tracker["NELEC"] == repository["NELEC"],
        "ms2_matches": tracker["MS2"] == repository["MS2"],
        "ecore_matches": tracker_ecore == repository_ecore,
    }
    tracker_eri = ao2mo.restore(1, tracker["H2"], tracker["NORB"])
    repository_eri = ao2mo.restore(1, repository["H2"], repository["NORB"])
    h1 = summarize(tracker["H1"], repository["H1"])
    eri = summarize(tracker_eri, repository_eri)
    report = {
        "schema_version": 1,
        "tracker": {"path": str(args.tracker), "sha256": sha256(args.tracker)},
        "repository": {"path": str(args.repository), "sha256": sha256(args.repository)},
        "headers": {
            "tracker": {"NORB": tracker["NORB"], "NELEC": tracker["NELEC"], "MS2": tracker["MS2"], "ecore": tracker_ecore},
            "repository": {"NORB": repository["NORB"], "NELEC": repository["NELEC"], "MS2": repository["MS2"], "ecore": repository_ecore},
        },
        "identity": identity,
        "one_electron_integrals": h1,
        "two_electron_integrals_restored_chemist": eri,
        "tolerance": args.tolerance,
        "status": "EQUIVALENT_WITHIN_TOLERANCE"
        if all(identity.values())
        and h1["max_abs_difference"] <= args.tolerance
        and eri["max_abs_difference"] <= args.tolerance
        else "MISMATCH",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "EQUIVALENT_WITHIN_TOLERANCE" else 2


if __name__ == "__main__":
    raise SystemExit(main())
