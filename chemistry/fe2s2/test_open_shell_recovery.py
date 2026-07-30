"""Molecule-specific particle-sector and target-spin S-CORE smoke test.

The test deliberately corrupts fixed-particle samples and verifies recovery
for both the [2Fe-2S] singlet sector (15 alpha, 15 beta) and a distinct
open-shell M_S=1 sector (16 alpha, 14 beta).  It uses the frozen transformed
Hamiltonian and makes no external calls.
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np
from qiskit_addon_sqd.fermion import recover_configurations, solve_fermion

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "chemistry" / "sqd"))

from sqd_recovery import shots_to_bool_matrix


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--system", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--shots", type=int, default=24)
    parser.add_argument("--flip-probability", type=float, default=0.04)
    parser.add_argument("--seed", type=int, default=2718)
    return parser.parse_args()


def reference_connected_valid_shots(
    norb: int, nelec: tuple[int, int], shots: int, rng: np.random.Generator
) -> np.ndarray:
    result = np.zeros((shots, 2 * norb), dtype=np.uint8)
    for row in result:
        row[: nelec[0]] = 1
        row[norb : norb + nelec[1]] = 1
        # A single particle-conserving excitation per spin keeps the smoke
        # close enough to a spin-complete reference that explicit spin closure
        # remains small, while still exercising nontrivial configurations.
        for offset, count in ((0, nelec[0]), (norb, nelec[1])):
            occupied = int(rng.integers(0, count))
            virtual = int(rng.integers(count, norb))
            row[offset + occupied] = 0
            row[offset + virtual] = 1
    return result


def counts_from_sqd_rows(rows: np.ndarray, norb: int) -> tuple[np.ndarray, np.ndarray]:
    rows = np.asarray(rows, dtype=np.uint8)
    beta = rows[:, :norb][:, ::-1]
    alpha = rows[:, norb:][:, ::-1]
    return np.sum(alpha, axis=1), np.sum(beta, axis=1)


def spin_complete_rows(rows: np.ndarray, norb: int, cap: int = 20000) -> np.ndarray:
    """Close sampled determinants under alpha/beta assignments of open shells.

    A particle-valid determinant set is not necessarily invariant under S^2.
    For every spatial occupation pattern, enumerate all alpha/beta assignments
    of its singly occupied orbitals that preserve (N_alpha,N_beta).  Without
    this closure, ``fix_spin_`` can still return the wrong spin because the
    requested eigenfunction is absent from the selected space.
    """
    completed: list[np.ndarray] = []
    for row in np.asarray(rows, dtype=np.uint8):
        beta = row[:norb][::-1].copy()
        alpha = row[norb:][::-1].copy()
        double = np.logical_and(alpha, beta)
        singles = np.flatnonzero(np.logical_xor(alpha, beta))
        n_alpha_single = int(np.sum(np.logical_and(alpha, np.logical_not(beta))))
        combinations = math.comb(len(singles), n_alpha_single)
        if len(completed) + combinations > cap:
            raise RuntimeError(
                f"spin completion would exceed cap={cap}; reduce smoke size"
            )
        for alpha_single_indices in itertools.combinations(
            range(len(singles)), n_alpha_single
        ):
            alpha_new = double.astype(np.uint8)
            beta_new = double.astype(np.uint8)
            alpha_choice = set(alpha_single_indices)
            for local_index, orbital in enumerate(singles):
                if local_index in alpha_choice:
                    alpha_new[orbital] = 1
                else:
                    beta_new[orbital] = 1
            completed.append(
                np.hstack([beta_new[::-1], alpha_new[::-1]]).astype(bool)
            )
    return np.unique(np.asarray(completed, dtype=bool), axis=0)


def run_case(
    system: dict[str, np.ndarray],
    nelec: tuple[int, int],
    target_spin_squared: float,
    shots: int,
    flip_probability: float,
    seed: int,
) -> dict:
    norb = int(system["norb"])
    rng = np.random.default_rng(seed)
    clean = reference_connected_valid_shots(norb, nelec, shots, rng)
    corrupted = np.where(
        rng.random(clean.shape) < flip_probability, 1 - clean, clean
    ).astype(np.uint8)
    before_alpha = np.sum(corrupted[:, :norb], axis=1)
    before_beta = np.sum(corrupted[:, norb:], axis=1)
    before_valid = np.logical_and(
        before_alpha == nelec[0], before_beta == nelec[1]
    )

    matrix = shots_to_bool_matrix(corrupted, norb)
    probabilities = np.full(len(matrix), 1.0 / len(matrix))
    occ_a = np.zeros(norb)
    occ_b = np.zeros(norb)
    occ_a[: nelec[0]] = 1.0
    occ_b[: nelec[1]] = 1.0
    recovered, _ = recover_configurations(
        matrix,
        probabilities,
        (occ_a, occ_b),
        nelec[0],
        nelec[1],
        rand_seed=seed,
    )
    after_alpha, after_beta = counts_from_sqd_rows(recovered, norb)
    if not np.all(after_alpha == nelec[0]) or not np.all(after_beta == nelec[1]):
        raise AssertionError("S-CORE returned an invalid particle sector")

    reference = np.zeros((1, 2 * norb), dtype=np.uint8)
    reference[0, : nelec[0]] = 1
    reference[0, norb : norb + nelec[1]] = 1
    reference_sqd = shots_to_bool_matrix(reference, norb)
    unique = np.unique(np.vstack([recovered, reference_sqd]), axis=0)
    spin_complete = spin_complete_rows(unique, norb)
    energy, _, _, measured_spin_squared = solve_fermion(
        spin_complete,
        system["h1e"],
        system["eri"],
        open_shell=True,
        spin_sq=target_spin_squared,
        # Fe-S subspaces contain a dense spin ladder.  The addon default of
        # 0.1 Eh is too small even for this smoke and can return a lower-energy
        # state in the wrong spin sector.  Freeze a deliberately strong local
        # target-spin penalty; production must revalidate it prospectively.
        shift=10.0,
    )
    if not np.isfinite(energy):
        raise AssertionError("Recovered subspace energy is not finite")
    spin_tolerance = 5e-3
    target_spin_pass = bool(
        abs(float(measured_spin_squared) - target_spin_squared) <= spin_tolerance
    )
    return {
        "nelec": list(nelec),
        "target_spin_squared": target_spin_squared,
        "raw_shots": shots,
        "raw_valid_shots": int(np.sum(before_valid)),
        "raw_valid_percent": float(100.0 * np.mean(before_valid)),
        "recovered_valid_shots": int(len(recovered)),
        "recovered_valid_percent": 100.0,
        "recovered_unique_configurations": int(len(unique)),
        "spin_complete_configurations": int(len(spin_complete)),
        "recovered_energy_without_ecore_Eh": float(energy),
        "solver_reported_spin_squared": float(measured_spin_squared),
        "spin_tolerance": spin_tolerance,
        "target_spin_pass": target_spin_pass,
    }


def main() -> None:
    args = parse_args()
    with np.load(args.system.expanduser().resolve(), allow_pickle=False) as archive:
        system = {key: archive[key] for key in archive.files}
    cases = [
        run_case(
            system,
            (15, 15),
            0.0,
            args.shots,
            args.flip_probability,
            args.seed,
        ),
        run_case(
            system,
            (16, 14),
            2.0,
            args.shots,
            args.flip_probability,
            args.seed + 1,
        ),
    ]
    payload = {
        "schema_version": 1,
        "system": str(args.system.expanduser().resolve()),
        "test_kind": "local molecule-specific S-CORE particle/open-shell smoke",
        "pass": all(
            case["recovered_valid_percent"] == 100.0
            and case["target_spin_pass"]
            for case in cases
        ),
        "cases": cases,
    }
    output = args.output.expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(output.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    temporary.replace(output)
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
