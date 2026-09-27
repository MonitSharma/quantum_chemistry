"""Run oracle-safe classical offline RC-HSQD calibration (no quantum circuit).

The core is constructed prospectively with the repository's fixed-iteration
ASCI proposer. Only aggregate residual features leave the privileged residual
calculation; both baseline arms use the shared half-space decoder.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.system import CanonicalSystem
from chemistry.budget_sqd.determinants import Determinant, hash_determinant_set
from chemistry.budget_sqd.external_residual import evaluate_external_residual
from chemistry.budget_sqd.fixed_subspace_solver import (
    solve_exact_joint_subspace,
)
from chemistry.budget_sqd.fixed_budget import ordered_determinant_hash
from chemistry.budget_sqd.half_space_decoder import decode_half_space
from chemistry.budget_sqd.matched_feature_proposer import (
    propose_matched_feature_classical, propose_sector_random,
)
from chemistry.budget_sqd.matched_proposal_baselines import generate_asci_proposals
from chemistry.budget_sqd.residual_features import compress_external_residual

DEFAULT_SYSTEM = ROOT / "results/fe2s2_classical/fe2s2_40q_rhf_basis.npz"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _peak_rss_bytes() -> int:
    value = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    return value if sys.platform == "darwin" else value * 1024


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, sort_keys=True, indent=2, allow_nan=False) + "\n")
    tmp.replace(path)


def _det_payload(dets: tuple[Determinant, ...] | list[Determinant]) -> list[dict[str, int]]:
    return [{"alpha": d.alpha, "beta": d.beta} for d in dets]


def run(args: argparse.Namespace) -> dict:
    system_path = Path(args.system).resolve()
    system = CanonicalSystem.load(system_path)
    system.verify_integral_symmetries()
    if args.core_size != 100:
        raise ValueError("this runner is the K_C=100 engineering path only")
    if tuple(system.nelec) != tuple(args.expected_nelec):
        raise ValueError(f"expected sector {args.expected_nelec}, got {system.nelec}")

    start_all = time.perf_counter()
    common = dict(norb=system.norb, nelec=system.nelec,
                  h1e=system.h1e, eri=system.eri, ecore=system.ecore)
    t0 = time.perf_counter()
    core_proposal = generate_asci_proposals(
        **common, k_max=args.core_size, core_size=args.core_size,
        search_size=args.asci_search_size, n_iterations=1, seed=args.core_seed)
    core = tuple(item.determinant for item in core_proposal.items[:args.core_size])
    if len(core) != args.core_size or len(set(core)) != args.core_size:
        raise RuntimeError("prospective ASCI core did not return exact unique K_C")
    for det in core:
        det.validate(system.norb, system.nelec)
    core_build_s = time.perf_counter() - t0

    t0 = time.perf_counter()
    core_solve = solve_exact_joint_subspace(core, system.h1e, system.eri,
        system.ecore, system.nelec, tolerance=args.solver_tolerance)
    core_solve_s = time.perf_counter() - t0
    external = evaluate_external_residual(core, core_solve.coefficients,
        core_solve.variational_energy, system.h1e, system.eri, system.ecore,
        system.nelec, projected_residual_norm=core_solve.residual_norm or 0.0)
    features = compress_external_residual(external, core, norb=system.norb,
        nelec=system.nelec, hamiltonian_hash=system.sha256)
    external_norm = external.external_residual_norm
    external_candidate_count = external.external_candidate_count
    # Deliberately discard privileged determinant/coupling arrays before the
    # proposer-facing code path.
    del external

    outdir = Path(args.output).resolve()
    outdir.mkdir(parents=True, exist_ok=True)
    _write_json(outdir / "core_manifest.json", {
        "schema_version": 1, "method": "fixed_iteration_asci",
        "core_size": len(core), "seed": args.core_seed,
        "search_size": args.asci_search_size, "iterations": 1,
        "determinant_hash": hash_determinant_set(core),
        "ordered_determinant_hash": ordered_determinant_hash(core),
        "determinants": _det_payload(core),
        "coefficients": [float(x) for x in core_solve.coefficients],
        "coefficients_sha256": hashlib.sha256(
            np.ascontiguousarray(core_solve.coefficients, dtype=np.float64).tobytes()).hexdigest(),
        "energy_Eh": core_solve.variational_energy,
        "projected_residual_norm_Eh": core_solve.residual_norm,
        "eigensolver_converged": core_solve.converged,
        "construction_runtime_seconds": core_build_s,
        "note": "prospective Hamiltonian-only ASCI core; not selected from any full-CAS state",
    })
    _write_json(outdir / "residual_features.json", features.to_dict())

    proposer_rows: list[dict] = []
    max_budget = max(args.budgets)
    sample_count = args.samples_per_spin or max(4 * max_budget, 512)
    for proposer_name in ("random", "matched_feature_classical"):
        proposal_start = time.perf_counter()
        proposal_cpu_start = time.process_time()
        if proposer_name == "random":
            proposal = propose_sector_random(norb=system.norb,
                nelec=system.nelec, samples_per_spin=sample_count, seed=args.seed)
        else:
            proposal = propose_matched_feature_classical(features, core,
                samples_per_spin=sample_count, seed=args.seed)
        proposal_s = time.perf_counter() - proposal_start
        proposal_cpu_s = time.process_time() - proposal_cpu_start
        for budget in args.budgets:
            decoded = decode_half_space(proposal.alpha, proposal.beta, core,
                norb=system.norb, nelec=system.nelec, B=budget,
                pair_candidate_cap=args.pair_candidate_cap)
            row = {
                "proposer": proposer_name, "seed": args.seed,
                "proposer_hash": proposal.proposer_hash,
                "feature_hash": features.feature_hash,
                "core_hash": hash_determinant_set(core),
                "decoder_hash": decoded.decoder_hash,
                "alpha_samples": decoded.alpha_sample_count,
                "beta_samples": decoded.beta_sample_count,
                "unique_alpha": decoded.unique_alpha,
                "unique_beta": decoded.unique_beta,
                "candidate_pairs_considered": decoded.pairs_considered,
                "candidate_pairs_generated": decoded.pairs_generated,
                "pair_candidate_cap": decoded.pair_candidate_cap,
                "pairing_runtime_seconds": decoded.pairing_runtime_seconds,
                "screening_runtime_seconds": decoded.screening_runtime_seconds,
                "requested_B": budget, "returned_B": decoded.returned_B,
                "support_status": decoded.status,
                "additions_hash": decoded.additions_hash,
                "sampling_runtime_seconds": proposal_s,
                "sampling_cpu_seconds": proposal_cpu_s,
                "rediagonalization_runtime_seconds": None,
                "rediagonalization_cpu_seconds": None,
                "peak_rss_bytes": _peak_rss_bytes(),
                "E_core_Eh": core_solve.variational_energy,
                "E_aug_Eh": None, "G_Eh": None,
                "residual_norm_before_Eh": external_norm,
                "residual_norm_after_Eh": None,
                "post_residual_status": "not_computed_in_bounded_engineering_runner",
                "oracle_access": False,
            }
            if decoded.returned_B == budget:
                solve_start = time.perf_counter()
                solve_cpu_start = time.process_time()
                augmented = list(core) + list(decoded.additions)
                solved = solve_exact_joint_subspace(augmented, system.h1e,
                    system.eri, system.ecore, system.nelec,
                    tolerance=args.solver_tolerance)
                row["rediagonalization_runtime_seconds"] = time.perf_counter() - solve_start
                row["rediagonalization_cpu_seconds"] = time.process_time() - solve_cpu_start
                row["E_aug_Eh"] = solved.variational_energy
                row["G_Eh"] = core_solve.variational_energy - solved.variational_energy
                row["peak_rss_bytes"] = max(row["peak_rss_bytes"], solved.peak_rss_bytes,
                                             _peak_rss_bytes())
                row["augmented_determinant_hash"] = hash_determinant_set(augmented)
                row["solver_residual_norm"] = solved.residual_norm
                if solved.variational_energy > core_solve.variational_energy + 1e-9:
                    raise RuntimeError("variational energy increased beyond tolerance")
            proposer_rows.append(row)
            print(f"{proposer_name} B={budget} {decoded.status} "
                  f"{decoded.returned_B}/{budget} pairs={decoded.pairs_considered}", flush=True)

    payload = {
        "schema_version": 1,
        "status": "K100_ENGINEERING_ONLY",
        "system": system_path.relative_to(ROOT).as_posix() if system_path.is_relative_to(ROOT) else str(system_path),
        "hamiltonian_npz_sha256": system.sha256,
        "norb": system.norb, "nelec": list(system.nelec),
        "core_size": args.core_size, "core_hash": hash_determinant_set(core),
        "core_method": "fixed_iteration_asci", "core_seed": args.core_seed,
        "core_runtime_seconds": core_build_s,
        "E_core_Eh": core_solve.variational_energy,
        "core_solver_runtime_seconds": core_solve_s,
        "external_residual_norm_Eh": external_norm,
        "external_candidate_count_privileged": external_candidate_count,
        "feature_hash": features.feature_hash,
        "feature_schema": features.schema_version,
        "budgets": args.budgets, "samples_per_spin": sample_count,
        "pair_candidate_cap": args.pair_candidate_cap,
        "oracle_access": False, "provider_calls": 0,
        "emulator_hqc": 0, "physical_hqc": 0,
        "platform": platform.platform(), "python": sys.version,
        "peak_rss_bytes_process": _peak_rss_bytes(),
        "wall_runtime_seconds": time.perf_counter() - start_all,
        "records": proposer_rows,
    }
    _write_json(outdir / "engineering_results.json", payload)
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--system", type=Path, default=DEFAULT_SYSTEM)
    parser.add_argument("--output", type=Path, default=ROOT / "results/residual_hsqd/k100_engineering")
    parser.add_argument("--core-size", type=int, default=100)
    parser.add_argument("--expected-nelec", type=int, nargs=2, default=(15, 15))
    parser.add_argument("--core-seed", type=int, default=0)
    parser.add_argument("--asci-search-size", type=int, default=500)
    parser.add_argument("--budgets", type=int, nargs="+", default=[25, 50, 100])
    parser.add_argument("--samples-per-spin", type=int, default=0)
    parser.add_argument("--pair-candidate-cap", type=int, default=20000)
    parser.add_argument("--seed", type=int, default=20260924)
    parser.add_argument("--solver-tolerance", type=float, default=1e-9)
    args = parser.parse_args()
    run(args)


if __name__ == "__main__":
    main()
