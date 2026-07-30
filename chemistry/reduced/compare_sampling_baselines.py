"""Matched-subspace baselines for the N2 SQD campaign.

The script compares determinant-selection policies at the actual Cartesian
alpha/beta Hamiltonian subspace dimension. Quantum, S-CORE, random, and
selected-CI curves can therefore use the same fixed-subspace solver and metric.

Implemented classical policies
------------------------------
random-valid
    Uniform fixed-(N_alpha, N_beta) determinants.
HF-connected-random
    Seeded random walks from the Hartree-Fock strings using particle-conserving
    single excitations, so every selected spin string is connected to HF.
diagonal-CI
    Determinants ranked by their Hamiltonian diagonal (a cheap selected-CI
    heuristic).
FCI-oracle
    Spin-string marginals ranked by exact FCI coefficient norm. This is a
    privileged diagnostic, not a deployable competitor or a guaranteed
    optimal fixed-product subspace.

When ``--quantum-manifest`` is supplied, completed Helios sample files are
re-evaluated and each classical proposal is given exactly the same number of
unique alpha and beta strings as the corresponding quantum solver space.
Postselected and frozen one-iteration S-CORE views are kept separate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from pyscf import fci
from pyscf.fci import cistring

import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "chemistry" / "sqd"))
sys.path.insert(0, str(ROOT / "chemistry" / "reduced"))

from run_n2_tournament import load_system
from optimize_n2_scaling import score_recovery_detailed, shot_diagnostics
from sqd_core import (
    bitstrings_to_ci_strs,
    filter_by_particle_number,
    qiskit_sqd_energy,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--system", type=Path, required=True, help="n2_*q.npz")
    parser.add_argument(
        "--dimensions",
        type=int,
        nargs="+",
        default=[16, 64, 256, 1024],
        help="Target Cartesian alpha/beta SQD subspace dimensions",
    )
    parser.add_argument("--random-seeds", type=int, nargs="+", default=list(range(10)))
    parser.add_argument(
        "--quantum-manifest",
        type=Path,
        help="HELIOS_16Q_MANIFEST.json; adds matched ideal/noisy comparisons",
    )
    parser.add_argument(
        "--quantum-stages",
        nargs="+",
        default=["ideal_500", "noisy_500"],
        help="Completed manifest stages to re-evaluate",
    )
    parser.add_argument(
        "--prefix-shots",
        type=int,
        nargs="+",
        default=[100, 500, 2000],
        help="Predeclared nested prefixes, when available in a stage",
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--summary", type=Path, help="Optional Markdown summary")
    return parser.parse_args()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def determinant_strings(norb: int, nelec: int) -> np.ndarray:
    return np.asarray(cistring.make_strings(range(norb), nelec), dtype=np.int64)


def factor_shape(target: int, max_alpha: int, max_beta: int) -> tuple[int, int]:
    """Choose the most balanced exact factorization allowed by both sectors."""
    options = [
        (a, target // a)
        for a in range(1, min(target, max_alpha) + 1)
        if target % a == 0 and target // a <= max_beta
    ]
    if not options:
        raise ValueError(f"cannot realize exact Cartesian dimension {target}")
    return min(options, key=lambda shape: abs(shape[0] - shape[1]))


def row_for_subspace(
    system: dict,
    method: str,
    target: int,
    alpha: np.ndarray,
    beta: np.ndarray,
    *,
    seed: int | None = None,
) -> dict:
    energy = qiskit_sqd_energy(
        system["h1e"],
        system["eri"],
        system["norb"],
        system["nelec"],
        alpha,
        beta,
        ecore=system["ecore"],
    )
    return {
        "method": method,
        "seed": seed,
        "target_subspace_dimension": int(target),
        "n_unique_alpha": int(len(np.unique(alpha))),
        "n_unique_beta": int(len(np.unique(beta))),
        "actual_subspace_dimension": int(
            len(np.unique(alpha)) * len(np.unique(beta))
        ),
        "energy": float(energy),
        "error_mHa": float((energy - system["e_fci"]) * 1000.0),
    }


def atomic_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def freeze_source_snapshot(source: Path, output_dir: Path) -> tuple[Path, str]:
    """Copy source bytes once and refuse any later content mismatch."""
    content = source.read_bytes()
    digest = hashlib.sha256(content).hexdigest()
    snapshot_dir = output_dir / "source_snapshots"
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    snapshot = snapshot_dir / f"helios_manifest_{digest[:16]}.json"
    if snapshot.exists():
        if hashlib.sha256(snapshot.read_bytes()).hexdigest() != digest:
            raise RuntimeError(f"immutable source snapshot mismatch: {snapshot}")
    else:
        try:
            with snapshot.open("xb") as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
        except FileExistsError:
            if hashlib.sha256(snapshot.read_bytes()).hexdigest() != digest:
                raise RuntimeError(f"immutable source snapshot race: {snapshot}")
    return snapshot.resolve(), digest


def random_strings(strings: np.ndarray, seed: int) -> np.ndarray:
    return np.random.default_rng(seed).permutation(strings)


def hf_connected_strings(norb: int, nelec: int, seed: int) -> np.ndarray:
    """Order all fixed-particle strings by a seeded excitation walk from HF."""
    rng = np.random.default_rng(seed)
    current = sum(1 << orbital for orbital in range(nelec))
    ordered = [current]
    seen = {current}
    total = int(cistring.num_strings(norb, nelec))
    while len(ordered) < total:
        occupied = [i for i in range(norb) if (current >> i) & 1]
        virtual = [i for i in range(norb) if not (current >> i) & 1]
        proposal = current ^ (1 << int(rng.choice(occupied)))
        proposal ^= 1 << int(rng.choice(virtual))
        current = proposal
        if current not in seen:
            seen.add(current)
            ordered.append(current)
    return np.asarray(ordered, dtype=np.int64)


def ranked_strings(
    system: dict,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    norb = system["norb"]
    nelec = system["nelec"]
    alpha = determinant_strings(norb, nelec[0])
    beta = determinant_strings(norb, nelec[1])

    hdiag = np.asarray(
        fci.direct_spin1.make_hdiag(
            system["h1e"], system["eri"], norb, nelec
        )
    ).reshape(len(alpha), len(beta))
    diagonal_alpha = alpha[np.argsort(np.min(hdiag, axis=1))]
    diagonal_beta = beta[np.argsort(np.min(hdiag, axis=0))]

    _, civec = fci.direct_spin1.kernel(
        system["h1e"],
        system["eri"],
        norb,
        nelec,
        ecore=system["ecore"],
        verbose=0,
    )
    coefficients = np.abs(np.asarray(civec)).reshape(len(alpha), len(beta))
    oracle_alpha = alpha[np.argsort(np.linalg.norm(coefficients, axis=1))[::-1]]
    oracle_beta = beta[np.argsort(np.linalg.norm(coefficients, axis=0))[::-1]]
    return alpha, beta, diagonal_alpha, diagonal_beta, oracle_alpha, oracle_beta


def quantum_postselection_row(
    system: dict, stage: str, shots: np.ndarray, sample_path: Path
) -> dict:
    strsa, strsb = bitstrings_to_ci_strs(
        shots, system["norb"], order="alpha_then_beta"
    )
    valid_a, valid_b = filter_by_particle_number(strsa, strsb, system["nelec"])
    if not len(valid_a):
        raise RuntimeError(f"{stage} has no particle-valid shots")
    energy = qiskit_sqd_energy(
        system["h1e"],
        system["eri"],
        system["norb"],
        system["nelec"],
        valid_a,
        valid_b,
        ecore=system["ecore"],
    )
    diagnostics = shot_diagnostics(shots, system)
    return {
        "proposal_family": "quantum",
        "method": stage.split("_", 1)[0] + "-Helios-1E",
        "view": "postselected",
        "stage": stage,
        "shots": int(len(shots)),
        "sample_path": str(sample_path),
        "sample_sha256": sha256_file(sample_path),
        "n_unique_alpha": diagnostics["valid_unique_alpha"],
        "n_unique_beta": diagnostics["valid_unique_beta"],
        "actual_subspace_dimension": diagnostics["postselection_product_dimension"],
        "valid_shots": diagnostics["valid_shots"],
        "valid_shots_pct": diagnostics["valid_shots_pct"],
        "unique_joint_configurations": diagnostics[
            "valid_unique_joint_configurations"
        ],
        "energy": float(energy),
        "error_mHa": float((energy - system["e_fci"]) * 1000.0),
        "replicate_energy_variance_mHa2": None,
        "variance_status": "requires at least two independent executions",
    }


def quantum_recovery_row(
    system: dict, stage: str, shots: np.ndarray, sample_path: Path
) -> dict:
    score = score_recovery_detailed(
        shots,
        system,
        n_iter=1,
        seed=0,
        initialization="hf",
        cap=0,
    )
    diagnostics = shot_diagnostics(shots, system)
    return {
        "proposal_family": "quantum-plus-frozen-recovery",
        "method": stage.split("_", 1)[0] + "-Helios-1E-plus-S-CORE",
        "view": "recovered",
        "stage": stage,
        "shots": int(len(shots)),
        "sample_path": str(sample_path),
        "sample_sha256": sha256_file(sample_path),
        "recovery_policy": {
            "initialization": "hf",
            "iterations": 1,
            "cap": None,
            "seed": 0,
        },
        "n_unique_alpha": score["recovered_unique_alpha"],
        "n_unique_beta": score["recovered_unique_beta"],
        "actual_subspace_dimension": score["recovered_product_dimension"],
        "valid_shots": diagnostics["valid_shots"],
        "valid_shots_pct": diagnostics["valid_shots_pct"],
        "unique_joint_configurations": score["recovered_joint_configurations"],
        "effective_support": score["recovered_effective_support"],
        "energy": score["energy_Ha"],
        "error_mHa": score["error_mHa"],
        "replicate_energy_variance_mHa2": None,
        "variance_status": "requires at least two independent executions",
    }


def baseline_rows_for_shape(
    system: dict,
    ordered: dict[str, tuple[np.ndarray, np.ndarray]],
    n_alpha: int,
    n_beta: int,
    random_seeds: list[int],
    matched_to: str,
) -> list[dict]:
    rows = []
    target = n_alpha * n_beta
    for method in ("diagonal-CI", "FCI-oracle"):
        ordered_alpha, ordered_beta = ordered[method]
        row = row_for_subspace(
            system,
            method,
            target,
            ordered_alpha[:n_alpha],
            ordered_beta[:n_beta],
        )
        row.update(
            proposal_family="classical",
            matched_to=matched_to,
            matched_shape=[n_alpha, n_beta],
        )
        rows.append(row)
    all_alpha, all_beta = ordered["all-valid"]
    for seed in random_seeds:
        for method, alpha, beta in (
            (
                "random-valid",
                random_strings(all_alpha, 2 * seed)[:n_alpha],
                random_strings(all_beta, 2 * seed + 1)[:n_beta],
            ),
            (
                "HF-connected-random",
                hf_connected_strings(
                    system["norb"], system["nelec"][0], 2 * seed
                )[:n_alpha],
                hf_connected_strings(
                    system["norb"], system["nelec"][1], 2 * seed + 1
                )[:n_beta],
            ),
        ):
            row = row_for_subspace(
                system, method, target, alpha, beta, seed=seed
            )
            row.update(
                proposal_family="classical",
                matched_to=matched_to,
                matched_shape=[n_alpha, n_beta],
            )
            rows.append(row)
    return rows


def markdown_summary(payload: dict) -> str:
    lines = [
        "# N2 matched Hamiltonian and solver-space comparison",
        "",
        "All rows use the frozen CAS(8e,8o) Hamiltonian and exact active-space "
        "FCI reference. Classical comparators are allocated the exact "
        "(unique alpha, unique beta) solver shape of each quantum view.",
        "",
        "| Matched view | Proposal | Shape | Error (mHa) | Valid % | Joint support |",
        "|---|---|---:|---:|---:|---:|",
    ]
    quantum_rows = payload["quantum_rows"]
    for quantum in quantum_rows:
        shape = f"{quantum['n_unique_alpha']}x{quantum['n_unique_beta']}"
        matched_view = (
            f"{quantum['stage']}/{quantum['shots']}-shot/"
            f"{quantum['view']}"
        )
        lines.append(
            f"| {matched_view} | {quantum['method']} | "
            f"{shape} | {quantum['error_mHa']:.3f} | "
            f"{quantum['valid_shots_pct']:.1f} | "
            f"{quantum['unique_joint_configurations']} |"
        )
        matches = [
            row
            for row in payload["matched_classical_rows"]
            if row["matched_to"] == quantum["comparison_id"]
        ]
        for method in ("diagonal-CI", "FCI-oracle"):
            row = next(item for item in matches if item["method"] == method)
            lines.append(
                f"| {matched_view} | {method} | "
                f"{shape} | {row['error_mHa']:.3f} | n/a | n/a |"
            )
        for method in ("random-valid", "HF-connected-random"):
            values = np.asarray(
                [row["error_mHa"] for row in matches if row["method"] == method]
            )
            lines.append(
                f"| {matched_view} | {method} "
                f"(mean +/- sd) | {shape} | {values.mean():.3f} +/- "
                f"{values.std():.3f} | n/a | n/a |"
            )
    lines.extend(
        [
            "",
            "The FCI-oracle is a non-deployable privileged diagnostic, not "
            "a guaranteed optimal fixed-product subspace. "
            "Replicate-to-replicate energy variance is intentionally null: "
            "one execution per mode cannot estimate it. The independent "
            "replication/shot curve is the remaining paid validation gate.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    args = parse_args()
    output = args.output.expanduser().resolve()
    system_path = args.system.expanduser().resolve()
    system = load_system(system_path)
    dimensions = sorted(set(args.dimensions))
    if not dimensions or dimensions[0] < 1:
        raise ValueError("--dimensions must contain positive integers")

    (
        all_alpha,
        all_beta,
        diagonal_alpha,
        diagonal_beta,
        oracle_alpha,
        oracle_beta,
    ) = ranked_strings(system)
    rows = []
    for target in dimensions:
        n_alpha, n_beta = factor_shape(target, len(all_alpha), len(all_beta))
        for method, ordered_alpha, ordered_beta in (
            ("diagonal-CI", diagonal_alpha, diagonal_beta),
            ("FCI-oracle", oracle_alpha, oracle_beta),
        ):
            alpha, beta = ordered_alpha[:n_alpha], ordered_beta[:n_beta]
            rows.append(row_for_subspace(system, method, target, alpha, beta))
        for seed in args.random_seeds:
            alpha = random_strings(all_alpha, 2 * seed)[:n_alpha]
            beta = random_strings(all_beta, 2 * seed + 1)[:n_beta]
            rows.append(
                row_for_subspace(
                    system,
                    "random-valid",
                    target,
                    alpha,
                    beta,
                    seed=seed,
                )
            )
            alpha = hf_connected_strings(
                system["norb"], system["nelec"][0], 2 * seed
            )[:n_alpha]
            beta = hf_connected_strings(
                system["norb"], system["nelec"][1], 2 * seed + 1
            )[:n_beta]
            rows.append(
                row_for_subspace(
                    system,
                    "HF-connected-random",
                    target,
                    alpha,
                    beta,
                    seed=seed,
                )
            )

    payload = {
        "schema_version": 1,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "system_path": str(system_path),
        "system_sha256": sha256_file(system_path),
        "norb": system["norb"],
        "nelec": list(system["nelec"]),
        "e_fci": system["e_fci"],
        "metric": "Cartesian product of unique alpha and beta determinant counts",
        "dmrg_mps_status": (
            "the validated retained MPS is full CAS(14e,28o), whereas this "
            "comparison is reduced CAS(8e,8o); no cross-Hamiltonian row is "
            "fabricated"
        ),
        "rows": rows,
        "quantum_rows": [],
        "matched_classical_rows": [],
    }
    if args.quantum_manifest:
        manifest_path = args.quantum_manifest.expanduser().resolve()
        manifest_snapshot, manifest_digest = freeze_source_snapshot(
            manifest_path, output.parent
        )
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        payload["quantum_manifest_path"] = str(manifest_snapshot)
        payload["quantum_manifest_sha256"] = manifest_digest
        payload["quantum_manifest_live_source"] = str(manifest_path)
        ordered = {
            "all-valid": (all_alpha, all_beta),
            "diagonal-CI": (diagonal_alpha, diagonal_beta),
            "FCI-oracle": (oracle_alpha, oracle_beta),
        }
        for stage in args.quantum_stages:
            record = manifest.get("stages", {}).get(stage)
            if not record or record.get("status") != "completed":
                raise RuntimeError(f"{stage} is not a completed manifest stage")
            sample_path = Path(record["raw_samples"]["path"]).expanduser().resolve()
            if sha256_file(sample_path) != record["raw_samples"]["sha256"]:
                raise RuntimeError(f"raw-sample hash mismatch for {stage}")
            with np.load(sample_path, allow_pickle=False) as archive:
                shots = np.asarray(archive["shots"], dtype=np.uint8)
            prefixes = sorted(
                set(value for value in args.prefix_shots if value <= len(shots))
            )
            if len(shots) not in prefixes:
                prefixes.append(len(shots))
            for prefix in prefixes:
                subset = shots[:prefix]
                for row in (
                    quantum_postselection_row(system, stage, subset, sample_path),
                    quantum_recovery_row(system, stage, subset, sample_path),
                ):
                    row["comparison_id"] = (
                        f"{stage}:{prefix}:{row['view']}:"
                        f"{row['n_unique_alpha']}x{row['n_unique_beta']}"
                    )
                    row["hqc_actual_full_execution"] = float(
                        record["result_refs"][0]["cost"]
                    )
                    row["hqc_prefix_allocation"] = (
                        None
                        if prefix != len(shots)
                        else float(record["result_refs"][0]["cost"])
                    )
                    payload["quantum_rows"].append(row)
                    payload["matched_classical_rows"].extend(
                        baseline_rows_for_shape(
                            system,
                            ordered,
                            row["n_unique_alpha"],
                            row["n_unique_beta"],
                            sorted(set(args.random_seeds)),
                            row["comparison_id"],
                        )
                    )
    atomic_json(output, payload)
    if args.summary:
        summary = args.summary.expanduser().resolve()
        summary.parent.mkdir(parents=True, exist_ok=True)
        summary.write_text(markdown_summary(payload), encoding="utf-8")
        print(f"Wrote {summary}")
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()
