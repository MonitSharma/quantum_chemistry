"""Build small coefficient-ranked compact cores from a certified COO state.

This is an HPC-only scientific utility.  It evaluates each frozen
coefficient-ranked core as an exact projected variational subspace, while
retaining the original full-state Rayleigh value for comparison.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from pyscf.tools import fcidump

from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--label", required=True)
    parser.add_argument("--k-values", nargs="+", type=int, default=[1, 10, 100])
    parser.add_argument("--include-mass-thresholds", action="store_true")
    args = parser.parse_args()
    out = args.output_dir.resolve()
    with np.load(out / "wavefunction.npz", allow_pickle=False) as data:
        alpha = np.asarray(data["alpha_bits"], dtype=np.uint64)
        beta = np.asarray(data["beta_bits"], dtype=np.uint64)
        coeff = np.asarray(data["coefficients"], dtype=float)
    result = json.loads((out / "result.json").read_text(encoding="utf-8"))
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    inp = fcidump.read(str(out / "input.fcidump"), verbose=0)
    h1 = np.load(out / "final_h1.npy")
    eri = np.load(out / "final_eri.npy")
    norb = int(result["wavefunction"]["n_orb"])
    dets = [Determinant(int(a[0]), int(b[0])) for a, b in zip(alpha, beta)]
    sector = (dets[0].alpha.bit_count(), dets[0].beta.bit_count())
    order = np.argsort(-np.abs(coeff) ** 2, kind="stable")
    weights = np.abs(coeff) ** 2
    cumulative = np.cumsum(weights[order])
    requested = sorted(set(max(1, min(int(k), len(dets))) for k in args.k_values))
    if args.include_mass_thresholds:
        for threshold in (0.90, 0.95, 0.99, 0.999):
            requested.append(int(np.searchsorted(cumulative, threshold, side="left") + 1))
    requested = sorted(set(min(k, len(dets)) for k in requested))

    cores = []
    for k in requested:
        indices = order[:k]
        core_dets = [dets[int(i)] for i in indices]
        core_coeff = coeff[indices]
        H = build_hamiltonian_matrix(core_dets, norb, h1, eri, float(inp.get("ECORE", 0.0)), nelec=sector)
        norm = float(np.vdot(core_coeff, core_coeff).real)
        frozen_rayleigh = float(np.vdot(core_coeff, H @ core_coeff).real / norm)
        lowest = float(np.linalg.eigvalsh(H, UPLO="L")[0])
        mass = float(cumulative[k - 1])
        cores.append({
            "k": int(k),
            "coefficient_mass": mass,
            "frozen_coefficient_rayleigh_eh": frozen_rayleigh,
            "projected_ground_energy_eh": lowest,
            "energy_lowering_vs_frozen_eh": frozen_rayleigh - lowest,
            "determinants": [{"alpha": d.alpha, "beta": d.beta} for d in core_dets],
        })

    payload = {
        "status": "PASS",
        "label": args.label,
        "source_case_label": summary["case_label"],
        "fcidump_sha256": summary["fcidump_sha256"],
        "source_basis_size": len(dets),
        "norb": norb,
        "sector": list(sector),
        "full_reported_energy_eh": float(summary["reported_energy_eh"]),
        "full_replay_energy_eh": float(json.loads((out / "INDEPENDENT_REPLAY.json").read_text())["replay_energy_eh"]),
        "cores": cores,
    }
    (out / "COMPACT_CORE.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "PASS", "cores": [{k: c[k] for k in ("k", "coefficient_mass", "projected_ground_energy_eh")} for c in cores]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
