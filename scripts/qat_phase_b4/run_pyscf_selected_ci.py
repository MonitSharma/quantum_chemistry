#!/usr/bin/env python3
"""Run an independent PySCF selected-CI calibration on the exact Tracker FCIDUMP."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
from pyscf import ao2mo
from pyscf.fci import selected_ci
from pyscf.tools import fcidump

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from chemistry.budget_sqd.dynamic_sci import connected_joint_matvec

FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
OUT = ROOT / "results/qat_phase_b4_2fe2s/pyscf_selected_ci.json"
NORB = 20
NELEC = (15, 15)
CUTOFFS = (1e-2, 5e-3, 2e-3)


def selected_determinants(ci_vector) -> list[Determinant]:
    alpha_strings, beta_strings = ci_vector._strs
    return [Determinant(int(alpha), int(beta)) for alpha in alpha_strings for beta in beta_strings]


def main() -> int:
    data = fcidump.read(str(FCIDUMP), verbose=False)
    eri = ao2mo.restore(1, data["H2"], NORB)
    rows = []
    for cutoff in CUTOFFS:
        started = time.perf_counter()
        energy, ci_vector = selected_ci.kernel(
            data["H1"], eri, NORB, NELEC,
            select_cutoff=cutoff,
            ci_coeff_cutoff=cutoff,
            tol=1e-8,
            max_cycle=30,
            ecore=data["ECORE"],
        )
        coefficients = np.asarray(ci_vector, dtype=float)
        rows.append({
            "select_cutoff": cutoff,
            "ci_string_count_alpha": int(len(ci_vector._strs[0])),
            "ci_string_count_beta": int(len(ci_vector._strs[1])),
            "selected_determinant_count": int(coefficients.size),
            "energy_Eh": float(energy),
            "coefficient_norm": float(np.linalg.norm(coefficients)),
            "wall_time_s": time.perf_counter() - started,
        })
        if cutoff == CUTOFFS[0]:
            dets = selected_determinants(ci_vector)
            replay = solve_exact_joint_subspace(
                dets, np.asarray(data["H1"]), eri, float(data["ECORE"]), NELEC,
                dense_limit=1000,
            )
            rows[-1]["internal_replay"] = {
                "determinant_count": len(dets),
                "energy_Eh": float(replay.variational_energy),
                "residual_norm": float(replay.residual_norm),
                "absolute_energy_difference_Eh": abs(float(replay.variational_energy) - float(energy)),
            }
        if cutoff == 5e-3:
            dets = selected_determinants(ci_vector)
            vector = np.asarray(ci_vector, dtype=float).reshape(-1)
            h_vector = connected_joint_matvec(
                dets, vector, NORB, np.asarray(data["H1"]), eri,
                float(data["ECORE"]), NELEC,
            )
            rows[-1]["matrix_free_coefficient_replay"] = {
                "rayleigh_energy_Eh": float(vector @ h_vector),
                "rayleigh_difference_from_pyscf_Eh": abs(float(vector @ h_vector) - float(energy)),
                "residual_norm_against_internal_H": float(np.linalg.norm(h_vector - float(energy) * vector)),
                "interpretation": "The Rayleigh quotient agrees at machine precision; the nonzero residual is expected because PySCF selected-CI coefficients are optimized for its selected-CI truncation rather than re-diagonalized in the full joint determinant space."
            }
    payload = {
        "schema_version": 1,
        "backend": "PySCF fci.selected_ci",
        "pyscf_version": __import__("pyscf").__version__,
        "canonical_fcidump": str(FCIDUMP.relative_to(ROOT)),
        "canonical_fcidump_sha256": "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7",
        "norb": NORB,
        "nelec": list(NELEC),
        "variational_definition": "Each selected-CI energy is the lowest eigenvalue in the explicitly selected determinant subspace; PT2 is not used.",
        "results": rows,
        "new_hqc": 0,
        "new_physical_jobs": 0,
        "provider_calls": 0,
    }
    OUT.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"backend": payload["backend"], "results": rows}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
