"""Prepare the classical-first [2Fe-2S] CAS(30e,20o) campaign.

This program does not contact Nexus.  It verifies the canonical tracker
FCIDUMP, establishes local RHF/CCSD and matched determinant-subspace baselines,
and freezes a molecule-specific 40-qubit spanning-LUCJ cost candidate.

The orbital convention is important: the tracker integrals are transformed to
the converged RHF canonical orbitals before CCSD and circuit construction.  The
transformed Hamiltonian is saved beside the circuit so later SQD recovery
cannot accidentally use integrals in the original orbital basis.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from pyscf import ao2mo, cc, fci, tools
from pyscf.fci import cistring
from qiskit import qpy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "chemistry" / "sqd"))

from lucj import build_lucj, spanning_pairs
from lucj_to_guppy import _guppy_lines_from_qiskit, lucj_qiskit_circuit
from sqd_core import qiskit_sqd_energy

CANONICAL_SHA256 = "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7"
TRACKER_HCI_ENERGY = -116.605425


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fcidump", type=Path, required=True)
    parser.add_argument("--tracker-readme", type=Path)
    parser.add_argument("--tracker-submissions", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--ccsd-max-cycle", type=int, default=100)
    parser.add_argument("--ccsd-conv-tol", type=float, default=1e-8)
    parser.add_argument("--factorization-maxiter", type=int, default=50)
    parser.add_argument(
        "--dimensions", type=int, nargs="+", default=[16, 64, 256]
    )
    parser.add_argument("--random-seeds", type=int, nargs="+", default=[1, 2, 3])
    parser.add_argument(
        "--allow-noncanonical-hash",
        action="store_true",
        help="Record, but do not reject, a hash different from the tracker copy",
    )
    return parser.parse_args()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def stable_hash(payload: Any) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def atomic_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    os.replace(temporary, path)


def circuit_fingerprint(circuit: Any) -> str:
    rows = []
    for instruction in circuit.data:
        rows.append(
            (
                instruction.operation.name,
                [circuit.find_bit(qubit).index for qubit in instruction.qubits],
                [float(value) for value in instruction.operation.params],
            )
        )
    return stable_hash(rows)


def factor_shape(target: int, maximum: int) -> tuple[int, int]:
    factors = [
        (left, target // left)
        for left in range(1, min(target, maximum) + 1)
        if target % left == 0 and target // left <= maximum
    ]
    if not factors:
        raise ValueError(f"Cannot factor Cartesian subspace dimension {target}")
    return min(factors, key=lambda item: abs(item[0] - item[1]))


def occupied_orbitals(strings: np.ndarray, norb: int) -> list[np.ndarray]:
    return [
        np.asarray([orb for orb in range(norb) if (int(string) >> orb) & 1])
        for string in strings
    ]


def spin_string_scores(
    strings: np.ndarray,
    h1e: np.ndarray,
    eri: np.ndarray,
    opposite_reference: np.ndarray,
) -> np.ndarray:
    """Mean-field diagonal score for ranking one spin sector.

    This is a deployable, cheap selected-CI heuristic.  It never constructs the
    full 240,374,016-determinant Hamiltonian diagonal.
    """
    scores = np.empty(len(strings), dtype=float)
    for index, occupied in enumerate(occupied_orbitals(strings, h1e.shape[0])):
        one_body = float(np.sum(np.diag(h1e)[occupied]))
        same_spin = 0.0
        for p in occupied:
            for q in occupied:
                same_spin += 0.5 * (eri[p, p, q, q] - eri[p, q, q, p])
        opposite_spin = 0.0
        for p in occupied:
            for q in opposite_reference:
                opposite_spin += eri[p, p, q, q]
        scores[index] = one_body + same_spin + opposite_spin
    return scores


def matched_subspace_baselines(
    h1e: np.ndarray,
    eri: np.ndarray,
    norb: int,
    nelec: tuple[int, int],
    ecore: float,
    dimensions: list[int],
    random_seeds: list[int],
) -> list[dict[str, Any]]:
    all_alpha = np.asarray(
        cistring.make_strings(range(norb), nelec[0]), dtype=np.int64
    )
    all_beta = np.asarray(
        cistring.make_strings(range(norb), nelec[1]), dtype=np.int64
    )
    reference_alpha = np.arange(nelec[0])
    reference_beta = np.arange(nelec[1])
    ranked_alpha = all_alpha[
        np.argsort(spin_string_scores(all_alpha, h1e, eri, reference_beta))
    ]
    ranked_beta = all_beta[
        np.argsort(spin_string_scores(all_beta, h1e, eri, reference_alpha))
    ]

    rows: list[dict[str, Any]] = []
    for target in sorted(set(dimensions)):
        n_alpha, n_beta = factor_shape(target, min(len(all_alpha), len(all_beta)))
        policies: list[tuple[str, int | None, np.ndarray, np.ndarray]] = [
            (
                "mean-field-diagonal-selected-CI",
                None,
                ranked_alpha[:n_alpha],
                ranked_beta[:n_beta],
            )
        ]
        for seed in random_seeds:
            rng_a = np.random.default_rng(2 * seed)
            rng_b = np.random.default_rng(2 * seed + 1)
            policies.append(
                (
                    "uniform-random-valid",
                    seed,
                    rng_a.choice(all_alpha, n_alpha, replace=False),
                    rng_b.choice(all_beta, n_beta, replace=False),
                )
            )
        for method, seed, alpha, beta in policies:
            energy = qiskit_sqd_energy(
                h1e, eri, norb, nelec, alpha, beta, ecore=ecore
            )
            rows.append(
                {
                    "method": method,
                    "seed": seed,
                    "target_cartesian_dimension": target,
                    "n_unique_alpha": int(len(np.unique(alpha))),
                    "n_unique_beta": int(len(np.unique(beta))),
                    "actual_cartesian_dimension": int(
                        len(np.unique(alpha)) * len(np.unique(beta))
                    ),
                    "energy_Eh": float(energy),
                    "error_vs_tracker_HCI_mHa": float(
                        1000.0 * (energy - TRACKER_HCI_ENERGY)
                    ),
                }
            )
    return rows


def tracker_references(path: Path | None) -> list[dict[str, Any]]:
    if path is None or not path.is_file():
        return []
    payload = json.loads(path.read_text(encoding="utf-8"))
    return [
        row for row in payload if row.get("hamiltonian") == "2fe_2s_30e_20o"
    ]


def main() -> None:
    args = parse_args()
    if args.threads < 1:
        raise ValueError("--threads must be positive")
    for variable in ("OMP_NUM_THREADS",):
        os.environ[variable] = str(args.threads)
    for variable in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ.setdefault(variable, "1")

    fcidump_path = args.fcidump.expanduser().resolve()
    output_dir = args.output_dir.expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    digest = sha256_file(fcidump_path)
    if digest != CANONICAL_SHA256 and not args.allow_noncanonical_hash:
        raise RuntimeError(
            f"FCIDUMP hash {digest} does not match canonical {CANONICAL_SHA256}"
        )

    data = tools.fcidump.read(str(fcidump_path))
    norb = int(data["NORB"])
    nelec_total = int(data["NELEC"])
    ms2 = int(data.get("MS2", 0))
    nelec = ((nelec_total + ms2) // 2, (nelec_total - ms2) // 2)
    if (norb, nelec_total, ms2) != (20, 30, 0):
        raise RuntimeError(
            f"Unexpected sector NORB={norb}, NELEC={nelec_total}, MS2={ms2}"
        )
    h1_original = np.asarray(data["H1"])
    eri_original = ao2mo.restore(1, np.asarray(data["H2"]), norb)
    ecore = float(data["ECORE"])

    mean_field = tools.fcidump.to_scf(str(fcidump_path), molpro_orbsym=False)
    mean_field.max_cycle = 200
    mean_field.conv_tol = 1e-10
    newton_mf = mean_field.newton()
    e_rhf = float(newton_mf.kernel())
    if not newton_mf.converged:
        raise RuntimeError("RHF Newton solver did not converge")

    coefficients = np.asarray(newton_mf.mo_coeff)
    h1e = coefficients.T @ h1_original @ coefficients
    eri = ao2mo.restore(
        1, ao2mo.incore.full(eri_original, coefficients, compact=False), norb
    )

    ccsd = cc.CCSD(newton_mf)
    ccsd.max_cycle = int(args.ccsd_max_cycle)
    ccsd.conv_tol = float(args.ccsd_conv_tol)
    e_corr, t1, t2 = ccsd.kernel()
    e_ccsd = float(e_rhf + e_corr)

    pairs = spanning_pairs(t1, t2, norb)
    operator, pairs = build_lucj(
        t1,
        t2,
        norb,
        n_reps=1,
        interaction_pairs=pairs,
        optimize=True,
        optimize_options={"maxiter": int(args.factorization_maxiter)},
    )
    circuit = lucj_qiskit_circuit(operator, norb, nelec)
    circuit_hash = circuit_fingerprint(circuit)
    two_qubit_gates = sum(
        instruction.operation.num_qubits == 2 for instruction in circuit.data
    )
    guppy_source, emitted_qubits = _guppy_lines_from_qiskit(circuit)
    if emitted_qubits != 40:
        raise RuntimeError(f"Expected 40 emitted qubits, got {emitted_qubits}")

    system_path = output_dir / "fe2s2_40q_rhf_basis.npz"
    np.savez_compressed(
        system_path,
        h1e=h1e,
        eri=eri,
        ecore=np.asarray(ecore),
        norb=np.asarray(norb),
        nelec=np.asarray(nelec),
        e_rhf=np.asarray(e_rhf),
        e_tracker_hci=np.asarray(TRACKER_HCI_ENERGY),
        mo_coeff=coefficients,
    )
    amplitude_path = output_dir / "fe2s2_ccsd_seed.npz"
    np.savez_compressed(
        amplitude_path,
        t1=t1,
        t2=t2,
        e_rhf=np.asarray(e_rhf),
        e_ccsd=np.asarray(e_ccsd),
        ccsd_converged=np.asarray(bool(ccsd.converged)),
    )
    operator_path = output_dir / "fe2s2_spanning_r1_operator.npz"
    np.savez_compressed(
        operator_path,
        parameters=np.asarray(operator.to_parameters()),
        same_spin_pairs=np.asarray(pairs[0], dtype=np.int64),
        opposite_spin_pairs=np.asarray(pairs[1], dtype=np.int64),
        n_reps=np.asarray(1),
        norb=np.asarray(norb),
        nelec=np.asarray(nelec),
    )
    circuit_path = output_dir / "fe2s2_spanning_r1.qpy"
    with circuit_path.open("wb") as handle:
        qpy.dump(circuit, handle)
    guppy_path = output_dir / "fe2s2_spanning_r1_guppy.py"
    guppy_path.write_text(guppy_source, encoding="utf-8")

    baselines = matched_subspace_baselines(
        h1e,
        eri,
        norb,
        nelec,
        ecore,
        list(args.dimensions),
        list(args.random_seeds),
    )
    readme_text = (
        args.tracker_readme.read_text(encoding="utf-8", errors="replace")
        if args.tracker_readme and args.tracker_readme.is_file()
        else None
    )
    references = tracker_references(args.tracker_submissions)
    manifest = {
        "schema_version": 1,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "instance": "synthetic [Fe2S2(SCH3)4]2- CAS(30e,20o)",
        "charge": -2,
        "target_sector": {
            "n_orbitals": norb,
            "n_electrons": nelec_total,
            "n_alpha": nelec[0],
            "n_beta": nelec[1],
            "ms2": ms2,
            "target_spin": "singlet S=0",
            "target_spin_squared": 0.0,
        },
        "orbital_provenance": {
            "tracker_description_present": readme_text is not None,
            "tracker_readme": (
                {
                    "path": str(args.tracker_readme.expanduser().resolve()),
                    "sha256": sha256_file(args.tracker_readme.expanduser().resolve()),
                }
                if args.tracker_readme and args.tracker_readme.is_file()
                else None
            ),
            "tracker_submissions": (
                {
                    "path": str(args.tracker_submissions.expanduser().resolve()),
                    "sha256": sha256_file(
                        args.tracker_submissions.expanduser().resolve()
                    ),
                }
                if args.tracker_submissions and args.tracker_submissions.is_file()
                else None
            ),
            "method": "localized DFT / BP86 / TZP-DKH / sf-X2C",
            "source_fcidump_basis": "tracker localized active orbitals",
            "circuit_and_recovery_basis": "RHF canonical rotation within the same 20-orbital active space",
            "mo_coefficient_sha256": stable_hash(coefficients.tolist()),
        },
        "fcidump": {
            "path": str(fcidump_path),
            "sha256": digest,
            "canonical_hash_match": digest == CANONICAL_SHA256,
            "ecore_Eh": ecore,
        },
        "references": {
            "tracker_submissions": references,
            "tracker_HCI_energy_Eh": TRACKER_HCI_ENERGY,
            "reference_kind": "external selected-CI benchmark; not exact FCI",
            "legacy_local_energy_Eh": -116.6054788854,
            "legacy_local_reference_status": "provenance-poor; do not use as exact truth",
            "fresh_local_FCI_candidate_Eh": -116.60560149015248,
            "fresh_local_FCI_status": "unconverged with <S^2>=0.009266; not an exact reference",
        },
        "classical_baselines": {
            "RHF": {"energy_Eh": e_rhf, "converged": True},
            "CCSD": {
                "energy_Eh": e_ccsd,
                "correlation_energy_Eh": float(e_corr),
                "converged": bool(ccsd.converged),
                "status": "baseline only; do not promote if unconverged",
            },
            "matched_subspace_metric": "Cartesian unique-alpha x unique-beta dimension",
            "rows": baselines,
            "DMRG": {
                "status": "not run: pyblock2 is absent from the active WSL environment",
                "required_continuation": "smoke M=250,500 then staged M=500,1000,2000,4000 with SU(2) and convergence gates",
            },
        },
        "frozen_candidate": {
            "label": "fe2s2-spanning-r1-ccsd-seeded",
            "status": (
                "frozen Helios-1SC cost candidate; CCSD seed is unconverged"
                if not ccsd.converged
                else "frozen Helios-1SC cost candidate"
            ),
            "n_qubits": circuit.num_qubits,
            "n_reps": 1,
            "same_spin_pairs": [list(pair) for pair in pairs[0]],
            "opposite_spin_pairs": [list(pair) for pair in pairs[1]],
            "two_qubit_gates_prefusion": int(two_qubit_gates),
            "circuit_sha256": circuit_hash,
            "molecule_specific_angles": True,
            "n2_angles_reused": False,
            "system_npz": str(system_path),
            "amplitude_npz": str(amplitude_path),
            "operator_npz": str(operator_path),
            "qpy": str(circuit_path),
            "guppy_source": str(guppy_path),
        },
        "cost_and_execution_gate": {
            "SC_cost_status": "pending; this program intentionally made no Nexus call",
            "SC_system": "Helios-1SC",
            "emulator_production_authorized": False,
            "real_hardware_authorized": False,
            "real_hardware_total_cap_HQC": 1000.0,
            "proposed_cost_points_shots": [1, 10, 50, 100],
            "stop_if": [
                "Helios-1SC syntax fails",
                "predicted hardware campaign exceeds 1000 HQC",
                "returned ideal shots fail 30-electron (15,15) sector validation",
                "CCSD/DMRG/recovery provenance changes after freeze",
            ],
        },
        "environment": {
            "python": sys.version.replace("\n", " "),
            "platform": platform.platform(),
            "numpy": np.__version__,
        },
    }
    for key, path in {
        "system_npz_sha256": system_path,
        "amplitude_npz_sha256": amplitude_path,
        "operator_npz_sha256": operator_path,
        "qpy_sha256": circuit_path,
        "guppy_source_sha256": guppy_path,
    }.items():
        manifest["frozen_candidate"][key] = sha256_file(path)
    manifest_path = output_dir / "FE2S2_CAMPAIGN_MANIFEST.json"
    atomic_json(manifest_path, manifest)
    print(json.dumps({
        "manifest": str(manifest_path),
        "fcidump_sha256": digest,
        "RHF_Eh": e_rhf,
        "CCSD_Eh": e_ccsd,
        "CCSD_converged": bool(ccsd.converged),
        "two_qubit_gates_prefusion": int(two_qubit_gates),
        "circuit_sha256": circuit_hash,
    }, indent=2))


if __name__ == "__main__":
    main()
