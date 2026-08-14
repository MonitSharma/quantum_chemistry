"""Screen bounded CCSD-seeded factorized LUCJ samplers locally.

This is a zero-HQC diagnostic for the local-correlated-sampler gate.  The
archived CCSD amplitudes are used only to initialize a factorized LUCJ
operator; the archived CCSD run is unconverged and is not treated as a
reference energy.  Samples and recovery spaces contain only measured support.

The pair sets are deliberately bounded so that the experiment tests whether a
compact factorized construction is promising before any provider execution.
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
from scripts.qat_phase_b5.run_canonical_givens_double_sparse_screen import analyze
from scripts.qat_phase_b2.run_phase_b2 import load_integrals

NORB = 20
NOCC = 15
NELEC = (15, 15)
BASE = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
CCSD_SEED = ROOT / "results/fe2s2_classical/fe2s2_ccsd_seed.npz"
FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/ccsd_factorized_lucj_screen.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_seed() -> tuple[np.ndarray, np.ndarray, bool, float]:
    with np.load(CCSD_SEED, allow_pickle=False) as archive:
        t1 = np.asarray(archive["t1"], dtype=float)
        t2 = np.asarray(archive["t2"], dtype=float)
        converged = bool(np.asarray(archive["ccsd_converged"]).item())
        energy = float(np.asarray(archive["e_ccsd"]).item())
    if t1.shape != (NOCC, NORB - NOCC) or t2.shape != (NOCC, NOCC, NORB - NOCC, NORB - NOCC):
        raise ValueError(f"unexpected CCSD seed shapes: t1={t1.shape}, t2={t2.shape}")
    return t1, t2, converged, energy


def bounded_pairs(t1: np.ndarray, t2: np.ndarray) -> dict[str, tuple[list[tuple[int, int]], list[tuple[int, int]]]]:
    """Return compact topology and amplitude-ranked pair sets."""
    import ffsim
    from chemistry.sqd.lucj import screen_pairs

    sparse_aa, sparse_ab = screen_pairs(t1, t2, NORB, variant="S")
    ranked_aa, ranked_ab = screen_pairs(t1, t2, NORB, variant="D1")
    return {
        "lucj_sparse8_r1": (sparse_aa[:8], sparse_ab),
        "lucj_ranked8_r1": (ranked_aa[:8], ranked_ab[:NORB + 4]),
        "lucj_ranked16_r2": (ranked_aa[:16], ranked_ab[:NORB + 8]),
    }


def build_circuit(t1, t2, pairs, reps: int, max_givens: int):
    import ffsim
    from qiskit import QuantumCircuit

    op = ffsim.UCJOpSpinBalanced.from_t_amplitudes(
        t2,
        t1=t1,
        n_reps=reps,
        interaction_pairs=pairs,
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


def sample(circuit, shots: int, seed: int):
    from qiskit import transpile

    transpiled = transpile(circuit, basis_gates=["rx", "ry", "rz", "cx", "x", "h"], optimization_level=0)
    unsupported = sorted({str(inst.operation.name) for inst in transpiled.data if str(inst.operation.name) not in {"rx", "ry", "rz", "cx", "x", "h", "measure", "barrier"}})
    if unsupported:
        raise RuntimeError(f"unsupported transpiled gates: {unsupported}")
    try:
        import cudaq
        from chemistry.sqd.cudaq_bridge import qiskit_to_cudaq

        kernel = qiskit_to_cudaq(transpiled)
        cudaq.set_target("tensornet")
        if hasattr(cudaq, "set_random_seed"):
            cudaq.set_random_seed(int(seed))
        counts = cudaq.sample(kernel, shots_count=int(shots))
        return _rows_from_cudaq_counts(counts, shots), transpiled, "cudaq_tensornet_direct"
    except ImportError:
        # The ffsim environment used for this local diagnostic may not carry
        # CUDA-Q.  Aer MPS is an equivalent local-only fallback for a smoke
        # screen; it does not authorize or emulate a provider execution.
        from qiskit_aer import AerSimulator

        simulator = AerSimulator(method="matrix_product_state", max_parallel_threads=1)
        result = simulator.run(transpiled, shots=int(shots), seed_simulator=int(seed)).result()
        counts = result.get_counts()
        return _rows_from_cudaq_counts(counts, shots), transpiled, "qiskit_aer_mps_fallback"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shots", type=int, default=500)
    parser.add_argument("--max-givens", type=int, default=4)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.max_givens <= 0:
        parser.error("shots and max-givens must be positive")

    h1e, eri, ecore = load_integrals()
    t1, t2, ccsd_converged, ccsd_energy = load_seed()
    pair_sets = bounded_pairs(t1, t2)
    results = []
    rows_by_candidate = {}
    started_all = time.perf_counter()
    for index, (candidate_id, pairs) in enumerate(pair_sets.items()):
        started = time.perf_counter()
        row = {
            "candidate_id": candidate_id,
            "same_spin_pairs": [list(pair) for pair in pairs[0]],
            "cross_spin_pairs": [list(pair) for pair in pairs[1]],
            "repetitions": 2 if candidate_id.endswith("r2") else 1,
            "orb_rot_max_givens_per_layer": int(args.max_givens),
            "status": "COMPLETED",
        }
        try:
            circuit, op = build_circuit(t1, t2, pairs, row["repetitions"], args.max_givens)
            row["logical_depth"] = int(circuit.depth())
            row["logical_operation_counts"] = {str(k): int(v) for k, v in circuit.count_ops().items()}
            samples, transpiled, backend_used = sample(circuit, args.shots, 20260840 + index)
            rows_by_candidate[candidate_id] = samples
            row["backend"] = backend_used
            row["transpiled_depth"] = int(transpiled.depth())
            row["transpiled_operation_counts"] = {str(k): int(v) for k, v in transpiled.count_ops().items()}
            row["analysis"] = analyze(samples, h1e, eri, ecore)
            row["sector_metrics"] = sector_counts(samples)
            row["operator_parameters"] = int(len(op.to_parameters()))
            if row["analysis"]["unique_valid_determinants"] <= 1:
                row["status"] = "COMPLETED_SUPPORT_COLLAPSE"
                row["diagnostic"] = "All measured support was the Hartree-Fock determinant; candidate is not eligible for the local correlated-sampler gate."
        except Exception as exc:
            row["status"] = "RUNTIME_OR_COMPILATION_FAILURE"
            row["error"] = f"{type(exc).__name__}: {exc}"
        row["wall_time_s"] = time.perf_counter() - started
        results.append(row)

    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in rows_by_candidate.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_CCSD_FACTORIZED_LUCJ_SCREEN_SUPPORT_COLLAPSE",
        "system": "2fe_2s_30e_20o",
        "shots_per_candidate": int(args.shots),
        "backend": "cudaq_tensornet_direct_with_qiskit_aer_mps_fallback",
        "seed": 20260840,
        "pair_policy": "bounded sparse topology and amplitude-ranked LUCJ pairs; no public or DMRG determinants used",
        "initialization": "archived canonical-basis CCSD t1/t2 amplitudes; unconverged CCSD is initialization-only",
        "ccsd_converged": ccsd_converged,
        "ccsd_energy_Eh_diagnostic_only": ccsd_energy,
        "source_artifacts": [str(BASE.relative_to(ROOT)), str(CCSD_SEED.relative_to(ROOT)), str(FCIDUMP.relative_to(ROOT))],
        "source_hashes": {str(BASE.relative_to(ROOT)): sha256(BASE), str(CCSD_SEED.relative_to(ROOT)): sha256(CCSD_SEED), str(FCIDUMP.relative_to(ROOT)): sha256(FCIDUMP)},
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "recovery_policy": "frequency-ranked measured support only; no external determinant padding",
        "results": results,
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "wall_time_s": time.perf_counter() - started_all,
    }
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "summary": [{"candidate": row["candidate_id"], "status": row["status"], "unique": row.get("analysis", {}).get("unique_valid_determinants"), "K100": row.get("analysis", {}).get("fixed_budget_variational", {}).get("100"), "K500": row.get("analysis", {}).get("fixed_budget_variational", {}).get("500")} for row in results], "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
