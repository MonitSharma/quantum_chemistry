#!/usr/bin/env python3
"""Build a quantum-independent target manifold from an independent SCI state."""
from __future__ import annotations

import json
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np
from pyscf import ao2mo
from pyscf.fci import selected_ci
from pyscf.tools import fcidump

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples

FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
HIST = ROOT / "results/budget_sqd_2fe2s"
OUT = ROOT / "results/qat_phase_b4_2fe2s/target_manifold.json"
NELEC = (15, 15)
NORB = 20
TARGET_SIZE = 1000
JOB_PATHS = {
    "H2_v2_25": HIST / "physical_h2/v2/discovery/primary_25/samples.npz",
    "H2_v2_50": HIST / "physical_h2/v2/discovery/primary_50/samples.npz",
    "H2_v3_confirm_01": HIST / "physical_h2/v3/jobs/h2_v3_r5_confirm_01/samples.npz",
    "H2_v3_confirm_02": HIST / "physical_h2/v3/jobs/h2_v3_r5_confirm_02/samples.npz",
    "H2_v3_confirm_03": HIST / "physical_h2/v3/jobs/h2_v3_r5_confirm_03/samples.npz",
}


def main() -> int:
    started = time.perf_counter()
    data = fcidump.read(str(FCIDUMP), verbose=False)
    eri = ao2mo.restore(1, data["H2"], NORB)
    energy, ci_vector = selected_ci.kernel(
        data["H1"], eri, NORB, NELEC,
        select_cutoff=2e-3,
        ci_coeff_cutoff=2e-3,
        tol=1e-8,
        max_cycle=30,
        ecore=data["ECORE"],
    )
    alpha, beta = ci_vector._strs
    coefficients = np.asarray(ci_vector, dtype=float).reshape(-1)
    entries = []
    for index, (a, b) in enumerate((int(a), int(b)) for a in alpha for b in beta):
        entries.append({
            "alpha": a,
            "beta": b,
            "coefficient": float(coefficients[index]),
            "absolute_coefficient": abs(float(coefficients[index])),
            "excitation_rank_from_hf": Determinant(a, b).excitation_rank(get_hf_determinant(*NELEC)),
        })
    entries.sort(key=lambda row: (-row["absolute_coefficient"], row["alpha"], row["beta"]))
    hf = get_hf_determinant(*NELEC)
    target = [row for row in entries if (row["alpha"], row["beta"]) != (hf.alpha, hf.beta)][:TARGET_SIZE]
    target_ids = {(row["alpha"], row["beta"]) for row in target}
    stream_rows = []
    for label, path in JOB_PATHS.items():
        with np.load(path, allow_pickle=False) as data_stream:
            samples = np.asarray(data_stream[data_stream.files[0]], dtype=np.uint8)
        ordering, meta = rank_quantum_samples(samples, nelec=NELEC)
        hits = [det for det in ordering if (det.alpha, det.beta) in target_ids]
        frequencies = Counter()
        for det in hits:
            frequencies[f"{det.alpha}:{det.beta}"] = meta["frequency"][f"{det.alpha}:{det.beta}"]
        stream_rows.append({
            "label": label,
            "shots": int(samples.shape[0]),
            "valid_shots": meta["valid_shots"],
            "unique_valid_determinants": len(ordering),
            "target_size": TARGET_SIZE,
            "unique_target_hits": len(hits),
            "target_hit_rate_over_unique_valid": len(hits) / len(ordering) if ordering else 0.0,
            "target_hit_rate_over_valid_shots": sum(frequencies.values()) / meta["valid_shots"] if meta["valid_shots"] else 0.0,
            "target_hit_frequency": dict(frequencies),
        })
    payload = {
        "schema_version": 1,
        "status": "TARGET_MANIFOLD_DEFINED_FROM_INDEPENDENT_CLASSICAL_REFERENCE",
        "definition": "Top 1000 non-HF absolute-coefficient determinants from an independent PySCF selected-CI variational state at select_cutoff=ci_coeff_cutoff=2e-3 on the canonical Tracker FCIDUMP. Quantum streams were not used to define the set; HF is excluded because repeated HF recovery is not correlated determinant support.",
        "canonical_fcidump": str(FCIDUMP.relative_to(ROOT)),
        "canonical_fcidump_sha256": "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7",
        "reference_backend": "PySCF fci.selected_ci",
        "reference_energy_Eh": float(energy),
        "selected_ci_determinant_count": int(coefficients.size),
        "target_size": TARGET_SIZE,
        "hf_excluded": {"alpha": int(hf.alpha), "beta": int(hf.beta)},
        "target_determinants": target,
        "historical_physical_streams": stream_rows,
        "wall_time_s": time.perf_counter() - started,
        "new_hqc": 0,
        "new_physical_jobs": 0,
        "provider_calls": 0,
    }
    OUT.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"reference_energy_Eh": energy, "selected_determinants": len(entries), "target_size": TARGET_SIZE, "streams": stream_rows}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
