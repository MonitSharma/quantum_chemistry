"""Compare a tractable many-electron spectrum before/after orbital rotation.

The test uses the complete 20-orbital, one-alpha/one-beta sector (400
determinants), so it does not slice orbitals and accidentally compare
different subspaces.  It builds both complete sector Hamiltonians with the
repository Slater--Condon kernel and compares the full spectra.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from pyscf import ao2mo, tools

from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix


def read_fcidump(path: Path):
    data = tools.fcidump.read(str(path), verbose=False)
    norb = int(data["NORB"])
    return (
        np.asarray(data["H1"], dtype=float),
        ao2mo.restore(1, np.asarray(data["H2"]), norb),
        float(data.get("ECORE", data.get("ecore", 0.0))),
        norb,
    )


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tracker", type=Path, required=True)
    parser.add_argument("--rhf", type=Path, required=True)
    parser.add_argument("--rotation", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    h1_t, eri_t, ecore_t, norb_t = read_fcidump(args.tracker)
    h1_r, eri_r, ecore_r, norb_r = read_fcidump(args.rhf)
    c = np.load(args.rotation)
    if norb_t != norb_r or norb_t != 20 or c.shape != (20, 20):
        raise ValueError("unexpected dimensions for invariant check")
    determinants = [
        Determinant(alpha=1 << alpha, beta=1 << beta)
        for alpha in range(20)
        for beta in range(20)
    ]
    h_tracker = build_hamiltonian_matrix(determinants, 20, h1_t, eri_t, ecore_t)
    h_rhf = build_hamiltonian_matrix(determinants, 20, h1_r, eri_r, ecore_r)
    eigen_tracker = np.linalg.eigvalsh(h_tracker)
    eigen_rhf = np.linalg.eigvalsh(h_rhf)
    delta = np.abs(eigen_tracker - eigen_rhf)
    payload = {
        "schema_version": 1,
        "sector": {"norb": 20, "n_alpha": 1, "n_beta": 1, "dimension": len(determinants)},
        "tracker": {"path": str(args.tracker), "sha256": sha256(args.tracker)},
        "rhf": {"path": str(args.rhf), "sha256": sha256(args.rhf)},
        "rotation": {"path": str(args.rotation), "sha256": sha256(args.rotation)},
        "spectral_comparison": {
            "max_abs_eigenvalue_difference_Eh": float(delta.max()),
            "mean_abs_eigenvalue_difference_Eh": float(delta.mean()),
            "lowest_tracker_Eh": float(eigen_tracker[0]),
            "lowest_rhf_Eh": float(eigen_rhf[0]),
            "first_five_tracker_Eh": [float(x) for x in eigen_tracker[:5]],
            "first_five_rhf_Eh": [float(x) for x in eigen_rhf[:5]],
            "passed_1e-10_Eh": bool(delta.max() <= 1e-10),
        },
        "construction": "complete 20-orbital (Nalpha=1,Nbeta=1) sector; no orbital truncation",
        "status": "PASS" if delta.max() <= 1e-10 else "FAIL",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))
    return 0 if payload["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
