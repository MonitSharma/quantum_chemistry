"""Screen a sparse LUCJ operator initialized from active-space MP2 amplitudes.

The existing B5 sampler used hand-scaled Jastrow angles.  This diagnostic uses
the same frozen generation-2 Givens/reference orbitals but obtains a
principled density-density factorization from an active-space MP2 t2 tensor.
The factorization is restricted to a held-out graph's cross-spin pairs and is
truncated to a small orbital-rotation budget before local compilation.

This script is local-only: it never calls a provider and never appends public
Davidson determinants to samples or recovery spaces.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.correlated_sampler import _rows_from_cudaq_counts, sector_counts
from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from scripts.qat_phase_b2.run_phase_b2 import load_integrals

NORB = 20
NELEC = (15, 15)
NOCC = 15
NVIRT = NORB - NOCC
BASE = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
GRAPH = ROOT / "results/qat_phase_b5_2fe2s/correlations/guided_support_correlation_graph.json"
OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/mp2_initialized_lucj_screen.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_mp2_t2(h1e: np.ndarray, eri: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Build a deterministic closed-shell MP2 t2 guess in the RHF basis."""
    fock = np.asarray(h1e, dtype=float).copy()
    for p in range(NORB):
        for q in range(NORB):
            fock[p, q] += sum(
                2.0 * eri[p, q, i, i] - eri[p, i, i, q]
                for i in range(NOCC)
            )
    orbital_energies = np.diag(fock).copy()
    t2 = np.zeros((NOCC, NOCC, NVIRT, NVIRT), dtype=float)
    for i in range(NOCC):
        for j in range(NOCC):
            for a in range(NVIRT):
                for b in range(NVIRT):
                    aa, bb = NOCC + a, NOCC + b
                    denominator = orbital_energies[i] + orbital_energies[j] - orbital_energies[aa] - orbital_energies[bb]
                    numerator = 2.0 * eri[i, aa, j, bb] - eri[i, bb, j, aa]
                    if abs(denominator) < 1e-10:
                        raise ValueError("MP2 denominator is too close to zero")
                    t2[i, j, a, b] = numerator / denominator
    return t2, orbital_energies


def graph_cross_spin_pairs() -> list[tuple[int, int]]:
    graph = json.loads(GRAPH.read_text(encoding="utf-8"))
    edges = graph["edge_sets"]["cross_spin"]["8"]
    pairs = sorted({(min(int(left), int(right) - NORB), max(int(left), int(right) - NORB)) for left, right in edges})
    if len(pairs) != 6:
        raise ValueError(f"expected six unique spatial cross-spin pairs, got {pairs}")
    return pairs


def build_circuit(t2: np.ndarray, pairs: list[tuple[int, int]], reps: int, max_givens: int):
    import ffsim
    from qiskit import QuantumCircuit

    # The interaction-pair restriction applies to the diagonal Coulomb/Jastrow
    # layer: no same-spin terms, and only the frozen cross-spin graph pairs.
    op = ffsim.UCJOpSpinBalanced.from_t_amplitudes(
        t2,
        n_reps=reps,
        interaction_pairs=([], pairs),
        tol=1e-3,
        optimize=False,
    )
    gate = ffsim.qiskit.UCJOpSpinBalancedJW(op, orb_rot_max_givens=max_givens)
    circuit = QuantumCircuit(2 * NORB, 2 * NORB)
    for q in list(range(NOCC)) + list(range(NORB, NORB + NOCC)):
        circuit.x(q)
    circuit.append(gate, list(range(2 * NORB)))
    circuit.measure(range(2 * NORB), range(2 * NORB))
    return circuit, op


def sample(circuit, shots: int, seed: int) -> np.ndarray:
    from qiskit import transpile
    import cudaq
    from chemistry.sqd.cudaq_bridge import qiskit_to_cudaq

    transpiled = transpile(circuit, basis_gates=["rx", "ry", "rz", "cx", "x", "h"], optimization_level=0)
    unsupported = sorted({str(inst.operation.name) for inst in transpiled.data if str(inst.operation.name) not in {"rx", "ry", "rz", "cx", "x", "h", "measure", "barrier"}})
    if unsupported:
        raise RuntimeError(f"unsupported transpiled gates: {unsupported}")
    kernel = qiskit_to_cudaq(transpiled)
    cudaq.set_target("tensornet")
    if hasattr(cudaq, "set_random_seed"):
        cudaq.set_random_seed(int(seed))
    counts = cudaq.sample(kernel, shots_count=int(shots))
    return _rows_from_cudaq_counts(counts, shots), transpiled


def analyze(rows: np.ndarray, h1e, eri, ecore) -> dict:
    determinants = [Determinant.from_sqd_convention(row) for row in rows]
    valid = [det for det in determinants if det.is_valid(*NELEC)]
    canonical = np.asarray([det.to_bool_array(NORB) for det in valid], dtype=bool)
    ordering, ranking = rank_quantum_samples(canonical, nelec=NELEC) if valid else ([], {})
    fixed = {}
    for k in (100, 500):
        if len(ordering) >= k:
            result = solve_exact_joint_subspace(ordering[:k], h1e, eri, ecore, NELEC)
            fixed[str(k)] = {
                "energy_Eh": float(result.variational_energy),
                "residual_norm": float(result.residual_norm),
                "converged": bool(result.converged),
            }
        else:
            fixed[str(k)] = {"status": "support_shortfall"}
    return {
        "sector_metrics": sector_counts(rows),
        "unique_valid_determinants": len(ordering),
        "ranking": ranking,
        "fixed_budget_variational": fixed,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shots", type=int, default=1000)
    parser.add_argument("--reps", type=int, default=2)
    parser.add_argument("--max-givens", type=int, default=8)
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.reps <= 0 or args.max_givens <= 0:
        parser.error("shots, reps, and max-givens must be positive")
    h1e, eri, ecore = load_integrals()
    t2, orbital_energies = build_mp2_t2(h1e, eri)
    pairs = graph_cross_spin_pairs()
    started = time.perf_counter()
    circuit, op = build_circuit(t2, pairs, args.reps, args.max_givens)
    transpile_started = time.perf_counter()
    rows, transpiled = sample(circuit, args.shots, 20260815)
    analysis = analyze(rows, h1e, eri, ecore)
    output = args.output if args.output.is_absolute() else ROOT / args.output
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, mp2_initialized_lucj=rows.astype(np.uint8))
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_MP2_INITIALIZED_LUCJ_SCREEN",
        "system": "2fe_2s_30e_20o",
        "shots": args.shots,
        "backend": "cudaq_tensornet_direct",
        "seed": 20260815,
        "repetitions": args.reps,
        "orb_rot_max_givens_per_layer": args.max_givens,
        "initialization": "active-space closed-shell MP2 t2 guess from canonical RHF h1e/eri; no physical samples or public determinants used",
        "graph_policy": "six unique spatial cross-spin pairs derived from the held-out guided-support graph J8 edge set; graph used only for Jastrow interaction restriction",
        "source_artifacts": [str(BASE.relative_to(ROOT)), str(GRAPH.relative_to(ROOT)), "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_rhf.npz"],
        "source_hashes": {str(BASE.relative_to(ROOT)): sha256(BASE), str(GRAPH.relative_to(ROOT)): sha256(GRAPH)},
        "t2_shape": list(t2.shape),
        "t2_frobenius_norm": float(np.linalg.norm(t2)),
        "t2_max_abs": float(np.max(np.abs(t2))),
        "t2_sha256": hashlib.sha256(t2.tobytes()).hexdigest(),
        "orbital_energies": [float(value) for value in orbital_energies],
        "cross_spin_pairs": [list(pair) for pair in pairs],
        "logical_circuit_depth": int(circuit.depth()),
        "logical_operation_counts": {str(key): int(value) for key, value in circuit.count_ops().items()},
        "transpiled_circuit_depth": int(transpiled.depth()),
        "transpiled_operation_counts": {str(key): int(value) for key, value in transpiled.count_ops().items()},
        "resource_warning": "The truncated ffsim orbital-rotation decomposition is a local feasibility diagnostic; native Quantinuum compilation is not yet authorized or measured.",
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "analysis": analysis,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "wall_time_s": time.perf_counter() - started,
        "transpile_and_sample_time_s": time.perf_counter() - transpile_started,
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "unique_valid": analysis["unique_valid_determinants"], "fixed_budget": analysis["fixed_budget_variational"], "transpiled_cx": payload["transpiled_operation_counts"].get("cx"), "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
