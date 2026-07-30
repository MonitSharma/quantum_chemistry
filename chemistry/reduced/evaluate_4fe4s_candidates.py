"""Local, zero-HQC comparison of sparse 4Fe-4S sampling architectures.

This program deliberately separates two scientific objects:

* a CAS(8e,8o) frozen-core proxy, where FCI and shot sampling are feasible; and
* the full CAS(54e,36o) circuit *structure*, where only gate/support projections
  are made on this workstation.

The reduced-space result is an architecture test, not an accuracy claim for the
full Hamiltonian.  Full-system CCSD amplitudes are neither computed nor implied.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SQD_DIR = HERE.parent / "sqd"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(SQD_DIR))

from downfold import downfold_fcidump
from lucj import build_lucj
from lucj_to_guppy import lucj_qiskit_circuit
from sqd_core import (
    bitstrings_to_ci_strs,
    filter_by_particle_number,
    hf_determinant,
    sqd_energy,
)
from sqd_recovery import score_recovery


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fcidump_header(path: Path) -> dict[str, int]:
    text = ""
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            text += line
            if "&END" in line.upper() or "/" in line:
                break
            if len(text) > 65536:
                break

    def field(name: str) -> int:
        match = re.search(rf"\b{name}\s*=\s*(-?\d+)", text, re.IGNORECASE)
        if match is None:
            raise ValueError(f"FCIDUMP header has no {name}= field")
        return int(match.group(1))

    return {"norb": field("NORB"), "nelec": field("NELEC"), "ms2": field("MS2")}


def maximum_spanning_tree(matrix: np.ndarray, forbidden: set[tuple[int, int]] | None = None):
    """Return a deterministic maximum spanning tree, avoiding edges if possible."""
    n = matrix.shape[0]
    forbidden = forbidden or set()
    edges = sorted(
        (
            (float(abs(matrix[i, j])), i, j, (i, j) in forbidden)
            for i in range(n)
            for j in range(i + 1, n)
        ),
        key=lambda item: (item[3], -item[0], item[1], item[2]),
    )
    parent = list(range(n))

    def root(node: int) -> int:
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    tree: list[tuple[int, int]] = []
    for _, left, right, _ in edges:
        a, b = root(left), root(right)
        if a == b:
            continue
        parent[b] = a
        tree.append((left, right))
        if len(tree) == n - 1:
            break
    if len(tree) != n - 1:
        raise RuntimeError("failed to construct a spanning tree")
    return tree


def complementary_trees(matrix: np.ndarray, count: int = 3):
    """Build edge-diverse spanning trees for a complementary circuit ensemble."""
    used: set[tuple[int, int]] = set()
    trees = []
    for _ in range(count):
        tree = maximum_spanning_tree(matrix, used)
        trees.append(tree)
        used.update(tree)
    return trees


def interaction_pairs(tree: list[tuple[int, int]], norb: int):
    return tree, [(i, i) for i in range(norb)] + tree


def count_two_qubit(qiskit_circuit) -> int:
    return sum(1 for inst in qiskit_circuit.data if len(inst.qubits) == 2)


def sample_qiskit(circuit, shots: int, seed: int) -> np.ndarray:
    from pytket.extensions.qiskit import AerBackend, qiskit_to_tk

    measured = circuit.copy()
    measured.measure_all()
    backend = AerBackend()
    compiled = backend.get_compiled_circuit(qiskit_to_tk(measured))
    handle = backend.process_circuit(compiled, n_shots=shots, seed=seed)
    return np.asarray(backend.get_result(handle).get_shots(), dtype=np.uint8)


def evaluate_prefix(samples, system, n_shots: int, noise: float, seed: int):
    raw = np.asarray(samples[:n_shots], dtype=np.uint8)
    rng = np.random.default_rng(seed)
    noisy = np.where(rng.random(raw.shape) < noise, 1 - raw, raw).astype(np.uint8)
    sa, sb = bitstrings_to_ci_strs(noisy, system["norb"], order="alpha_then_beta")
    va, vb = filter_by_particle_number(sa, sb, system["nelec"])
    valid_pct = 100.0 * len(va) / max(len(sa), 1)
    joint = len(set(zip(va.tolist(), vb.tolist())))
    unique_alpha = len(np.unique(va))
    unique_beta = len(np.unique(vb))

    ha, hb = hf_determinant(system["norb"], system["nelec"])
    post_a = np.concatenate([va, ha])
    post_b = np.concatenate([vb, hb])
    e_post = sqd_energy(
        system["h1e"],
        system["eri"],
        system["norb"],
        system["nelec"],
        post_a,
        post_b,
        ecore=system["ecore"],
    )
    e_recovered, history, recovered = score_recovery(
        noisy,
        system["h1e"],
        system["eri"],
        system["norb"],
        system["nelec"],
        ecore=system["ecore"],
        spin_sq=0.0,
        n_iter=3,
        seed=seed,
    )
    return {
        "shots": n_shots,
        "bitflip_probability": noise,
        "valid_pct": valid_pct,
        "observed_joint_determinants": joint,
        "unique_alpha": unique_alpha,
        "unique_beta": unique_beta,
        "solver_product_dimension": unique_alpha * unique_beta,
        "recovered_determinants": recovered,
        "postselect_energy_ha": e_post,
        "postselect_error_mha": 1000.0 * (e_post - system["e_fci"]),
        "score_energy_ha": e_recovered,
        "score_error_mha": 1000.0 * (e_recovered - system["e_fci"]),
        "score_history_ha": history,
    }


def hqc_projection(cost_row: dict, budget: float):
    per_shot = float(cost_row["marginal_hqc_per_shot"])
    fixed = float(cost_row["fixed_overhead_hqc"])
    return max(0, math.floor((budget - fixed) / per_shot))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fcidump", required=True)
    parser.add_argument("--mi", default="results/mi_4fe4s_36o.npy")
    parser.add_argument("--costs", default="results/lucj_helios_cost.json")
    parser.add_argument("--output", default="results/4fe4s_classical_first/candidate_results.json")
    parser.add_argument("--shots", nargs="+", type=int, default=[50, 100, 500, 2000])
    parser.add_argument("--seeds", nargs="+", type=int, default=[1234, 2345, 3456])
    parser.add_argument("--noise", type=float, default=0.03)
    args = parser.parse_args()

    fcidump = Path(args.fcidump).resolve()
    mi_path = Path(args.mi).resolve()
    cost_path = Path(args.costs).resolve()
    output = Path(args.output).resolve()
    header = fcidump_header(fcidump)
    if header != {"norb": 36, "nelec": 54, "ms2": 0}:
        raise ValueError(f"unexpected full-system identity: {header}")

    mi = np.load(mi_path)
    if mi.shape != (36, 36) or not np.all(np.isfinite(mi)):
        raise ValueError(f"expected a finite 36x36 screening matrix, got {mi.shape}")
    if not np.allclose(mi, mi.T, atol=1e-10):
        raise ValueError("screening matrix is not symmetric")

    system = downfold_fcidump(str(fcidump), ncas=8, nelecas=8)
    full_trees = complementary_trees(np.abs(mi), count=3)
    full_pair_sets = [
        ("s-chain-r1", [(i, i + 1) for i in range(35)]),
        *[(f"spanning-tree-{i + 1}-r1", tree) for i, tree in enumerate(full_trees)],
    ]

    # The reduced Hamiltonian has been rotated to active-RHF orbitals.  Rank its
    # trees from its own CCSD-derived coupling, never from the incompatible
    # full-space localized-orbital matrix.
    from lucj import _coupling_importance
    reduced_metric = _coupling_importance(system["t1"], system["t2"], system["norb"])
    reduced_trees = complementary_trees(reduced_metric, count=3)
    reduced_pair_sets = [
        ("s-chain-r1", [(i, i + 1) for i in range(7)]),
        *[(f"spanning-tree-{i + 1}-r1", tree) for i, tree in enumerate(reduced_trees)],
    ]

    candidates = []
    max_shots = max(args.shots)
    for label, tree in reduced_pair_sets:
        pairs = (
            (tree, [(i, i) for i in range(system["norb"])])
            if label == "s-chain-r1"
            else interaction_pairs(tree, system["norb"])
        )
        op, _ = build_lucj(
            system["t1"],
            system["t2"],
            system["norb"],
            n_reps=1,
            interaction_pairs=pairs,
        )
        circuit = lucj_qiskit_circuit(op, system["norb"], system["nelec"])
        rows = []
        for sample_seed in args.seeds:
            clean = sample_qiskit(circuit, max_shots, sample_seed)
            for prefix in sorted(set(args.shots)):
                row = evaluate_prefix(
                    clean, system, prefix, args.noise, seed=sample_seed + prefix
                )
                row["seed"] = sample_seed
                rows.append(row)
        candidates.append(
            {
                "label": label,
                "architecture": "single connected maximum-weight spanning tree",
                "n_reps": 1,
                "reduced_pairs_aa": [list(pair) for pair in tree],
                "reduced_two_qubit_gates_prefusion": count_two_qubit(circuit),
                "rows": rows,
            }
        )

    # Structure-only 72q circuits use deterministic nonzero placeholders.  They
    # are compiled locally only to count gates; they are not a wavefunction model.
    rng = np.random.default_rng(20260727)
    full_t1 = rng.normal(0.0, 0.01, (27, 9))
    full_t2 = rng.normal(0.0, 0.01, (27, 27, 9, 9))
    by_label = {candidate["label"]: candidate for candidate in candidates}
    for label, tree in full_pair_sets:
        pairs = (
            (tree, [(i, i) for i in range(36)])
            if label == "s-chain-r1"
            else interaction_pairs(tree, 36)
        )
        op, _ = build_lucj(
            full_t1, full_t2, 36, n_reps=1, interaction_pairs=pairs
        )
        circuit = lucj_qiskit_circuit(op, 36, (27, 27))
        by_label[label]["full_pairs_aa"] = [list(pair) for pair in tree]
        by_label[label]["full_pairs_ab_count"] = len(pairs[1])
        by_label[label]["full_two_qubit_gates_prefusion"] = count_two_qubit(circuit)

    with cost_path.open("r", encoding="utf-8") as handle:
        costs = json.load(handle)
    s_cost = costs["S-r1"]
    # Existing SC costs are the closest measured cost for the same edge counts.
    # The packet requires a fresh SC query of the exact frozen finalist.
    cost_projection = {
        "source": str(cost_path),
        "source_sha256": sha256(cost_path),
        "scope": "exact SC-costed S-chain-r1 architecture with placeholder amplitudes; other trees are edge-count proxies",
        "fixed_overhead_hqc": s_cost["fixed_overhead_hqc"],
        "marginal_hqc_per_shot": s_cost["marginal_hqc_per_shot"],
        "shots_at_1000_hqc": hqc_projection(s_cost, 1000.0),
        "shots_at_5000_hqc": hqc_projection(s_cost, 5000.0),
        "s_chain_architecture_sc_costed": True,
        "requires_fresh_frozen_parameter_program_cost": True,
    }

    report = {
        "schema_version": 1,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "evidence_kind": "local reduced-space proxy plus full-system structural projection",
        "hqc_spent": 0,
        "full_system": {
            "instance": "4fe_4s_54e_36o",
            "fcidump_path": str(fcidump),
            "fcidump_sha256": sha256(fcidump),
            **header,
            "n_qubits_without_ancillas": 72,
            "target_spin_s": 0,
            "orbital_basis": "tracker localized Fe 3d / S 3p active orbitals; see tracker README",
            "screening_matrix_path": str(mi_path),
            "screening_matrix_sha256": sha256(mi_path),
            "screening_matrix_shape": list(mi.shape),
        },
        "reduced_proxy": {
            "definition": "frozen 23 doubly occupied orbitals, CAS(8e,8o), then active-RHF orbital rotation",
            "ncore": system["ncore"],
            "norb": system["norb"],
            "nelec": list(system["nelec"]),
            "n_qubits": 16,
            "ecore_ha": system["ecore"],
            "hf_energy_ha": system["e_hf"],
            "ccsd_energy_ha": system["e_ccsd"],
            "fci_energy_ha": system["e_fci"],
            "warning": "energies and rankings in this proxy are not full 54e/36o accuracy evidence",
        },
        "fixed_protocol": {
            "shots": sorted(set(args.shots)),
            "seeds": args.seeds,
            "bitflip_probability": args.noise,
            "score_iterations": 3,
            "spin_sq_target": 0.0,
            "selection_rule": "aggregate all predeclared seeds; no post-hoc row selection",
        },
        "candidates": candidates,
        "ensemble": {
            "definition": "three separately sampled edge-diverse connected trees; union samples before one frozen S-CORE solve",
            "full_unique_same_spin_edges": len(
                set(pair for tree in full_trees for pair in tree)
            ),
            "shots_are_split_equally_across_members": True,
            "not_locally_scored_as_a_union": True,
            "reason": "individual deterministic streams are retained; union evaluation belongs in the frozen launch harness",
        },
        "helios_cost_projection": cost_projection,
        "claims": {
            "full_system_accuracy_measured": False,
            "full_system_support_measured": False,
            "full_system_hardware_ready": False,
            "reduced_architectures_locally_tested": True,
        },
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")
    print(output)


if __name__ == "__main__":
    main()
