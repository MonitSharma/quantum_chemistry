"""Incremental measured-only higher-rank recovery.

This runner preserves the existing EN/HCI/ASCI selection policy but avoids
re-enumerating every selected-space Hamiltonian edge after each batch.  The
selected space is still exactly the measured anchor plus connected
singles/doubles chosen by the coefficient-dependent score; no public or
Hamiltonian-ranked padding is introduced.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix, csr_matrix, hstack, vstack

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.dynamic_sci import (
    DynamicSCIRecord,
    _diagonal,
    _score_candidates,
    connected_determinants,
    generate_candidate_partials,
    iter_connected_excitations,
    joint_matrix_element,
    records_to_dict,
    solve_sparse_ground_state,
)
from chemistry.budget_sqd.fixed_budget import ordered_determinant_hash, rank_quantum_samples
from scripts.qat_phase_b2.run_phase_b2 import load_integrals
from scripts.qat_phase_b5.run_higher_rank_recovery_screen import load_ordering, rank_summary

NELEC = (15, 15)
NORB = 20
DEFAULT_SAMPLES = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_best_10k.npz"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/recovery/incremental_higher_rank_recovery.json"
DETERMINISTIC_POLICY = "measured-first-seen-order; connected-singles-doubles; stable-score-order; workers-fixed"
EXPECTED_K10_CHECKPOINT_SHA256 = "cfa66626bba8ad26abd8c9b75481a7f58b19dd25abde7a1a67d1a0a364f6d7f6"
EXPECTED_K10_TARGET = 10000
EXPECTED_K25_TARGET = 25000
EXPECTED_K10_ENERGY = -116.44030825255558


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def validate_checkpoint_payload(payload: dict, provenance: dict) -> None:
    """Fail closed before reconstructing a selected-CI restart."""
    if payload.get("provenance") != provenance:
        raise RuntimeError("checkpoint provenance mismatch; refusing restart")
    determinants = [Determinant(int(x["alpha"]), int(x["beta"])) for x in payload.get("determinants", [])]
    if payload.get("basis_hash_ordered") != ordered_determinant_hash(determinants):
        raise RuntimeError("checkpoint determinant hash mismatch; refusing restart")


def checkpoint_history_sha256(payload: dict) -> str:
    history = {"records": payload.get("records", []), "iteration_metrics": payload.get("iteration_metrics", [])}
    encoded = json.dumps(history, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def validate_extension_checkpoint(payload: dict, parent_provenance: dict, checkpoint_sha256: str) -> list[Determinant]:
    """Validate the certified K10 parent before permitting a K25 continuation."""
    if checkpoint_sha256 != EXPECTED_K10_CHECKPOINT_SHA256:
        raise RuntimeError("unexpected K10 parent checkpoint SHA256; refusing extension")
    validate_checkpoint_payload(payload, parent_provenance)
    records = payload.get("records", [])
    iteration_metrics = payload.get("iteration_metrics", [])
    if not records or len(records) != len(iteration_metrics):
        raise RuntimeError("K10 checkpoint iteration history is incomplete; refusing extension")
    if payload.get("iteration") != records[-1].get("iteration"):
        raise RuntimeError("K10 checkpoint iteration history is inconsistent; refusing extension")
    for record, metrics in zip(records, iteration_metrics):
        if record.get("iteration") != metrics.get("iteration"):
            raise RuntimeError("K10 checkpoint iteration history is inconsistent; refusing extension")
    determinants = [Determinant(int(x["alpha"]), int(x["beta"])) for x in payload["determinants"]]
    if len(determinants) != EXPECTED_K10_TARGET:
        raise RuntimeError("K10 parent checkpoint target is not 10000; refusing extension")
    return determinants


class IncrementalHamiltonian:
    """Sparse selected-space Hamiltonian with append-only row construction."""

    def __init__(self, determinants: list[Determinant], h1e, eri, ecore, norb: int = NORB):
        self.determinants = list(determinants)
        self.index = {det: i for i, det in enumerate(self.determinants)}
        self.h1e, self.eri, self.ecore = h1e, eri, ecore
        self.norb = norb
        self.raw_connected = 0
        self.offdiagonal_edges = 0
        self.matrix_csr: csr_matrix | None = None
        self._append_rows(self.determinants, initial=True)

    def _append_rows(self, new_determinants: list[Determinant], *, initial: bool = False) -> None:
        old_size = 0 if initial else len(self.determinants) - len(new_determinants)
        total_size = len(self.determinants)
        rows: list[int] = []
        cols: list[int] = []
        values: list[float] = []
        top_rows: list[int] = []
        top_cols: list[int] = []
        top_values: list[float] = []
        for offset, det in enumerate(new_determinants):
            i = offset
            rows.append(i)
            cols.append(self.index[det])
            values.append(_diagonal(det, self.norb, self.h1e, self.eri, self.ecore))
            for excitation in iter_connected_excitations(det, self.norb):
                self.raw_connected += 1
                j = self.index.get(excitation.target)
                if j is None or (initial and j <= i):
                    continue
                value = joint_matrix_element(det, excitation.target, self.norb, self.h1e, self.eri, self.ecore)
                if value == 0.0:
                    continue
                global_i = self.index[det]
                rows.append(i)
                cols.append(j)
                values.append(value)
                if initial:
                    rows.append(j)
                    cols.append(global_i)
                    values.append(value)
                elif j < old_size:
                    top_rows.append(j)
                    top_cols.append(i)
                    top_values.append(value)
                self.offdiagonal_edges += 1
        block = coo_matrix((values, (rows, cols)), shape=(len(new_determinants), total_size), dtype=float).tocsr()
        if initial:
            self.matrix_csr = block
        else:
            if self.matrix_csr is None or self.matrix_csr.shape != (old_size, old_size):
                raise RuntimeError("incremental matrix size invariant failed")
            top_right = coo_matrix((top_values, (top_rows, top_cols)), shape=(old_size, len(new_determinants)), dtype=float).tocsr()
            top = hstack((self.matrix_csr, top_right), format="csr")
            self.matrix_csr = vstack((top, block), format="csr")

    def append(self, new_determinants: list[Determinant]) -> None:
        if not new_determinants:
            return
        if any(det in self.index for det in new_determinants):
            raise ValueError("incremental append contains an existing determinant")
        start = len(self.determinants)
        self.determinants.extend(new_determinants)
        self.index.update({det: start + i for i, det in enumerate(new_determinants)})
        self._append_rows(new_determinants)

    def matrix(self):
        if self.matrix_csr is None:
            raise RuntimeError("incremental matrix is not initialized")
        return self.matrix_csr, {
            "determinant_count": len(self.determinants),
            "raw_connected_candidates": self.raw_connected,
            "stored_off_diagonal_elements": self.offdiagonal_edges,
            "wall_time_s": 0.0,
        }


def run_recovery(anchor: list[Determinant], h1e, eri, ecore, *, method: str, target_size: int, batch_size: int, coefficient_core: int | None, max_iterations: int, workers: int = 1, checkpoint: Path | None = None, checkpoint_provenance: dict | None = None, resume_payload: dict | None = None, protected_parent_indices: list[int] | None = None) -> tuple[list[Determinant], list[DynamicSCIRecord], float, float, list[dict]]:
    started_all = time.perf_counter()
    norb = int(h1e.shape[0])
    dets = list(anchor) if resume_payload is None else [Determinant(int(x["alpha"]), int(x["beta"])) for x in resume_payload["determinants"]]
    ham = IncrementalHamiltonian(dets, h1e, eri, ecore, norb=norb)
    records: list[DynamicSCIRecord] = [DynamicSCIRecord(**x) for x in (resume_payload or {}).get("records", [])]
    iteration_metrics: list[dict] = list((resume_payload or {}).get("iteration_metrics", []))
    diagonal_cache: dict[Determinant, float] = {}
    start_iteration = int((resume_payload or {}).get("iteration", -1)) + 1
    for iteration in range(start_iteration, max_iterations):
        matrix, stats = ham.matrix()
        started = time.perf_counter()
        diagonalization_started = time.perf_counter()
        energy, coefficients, residual = solve_sparse_ground_state(matrix)
        diagonalization_s = time.perf_counter() - diagonalization_started
        if coefficient_core is None:
            core_indices = np.arange(len(dets), dtype=int)
        else:
            core_indices = np.argsort(-np.abs(coefficients))[: min(coefficient_core, len(dets))]
            if protected_parent_indices:
                protected = np.asarray([i for i in protected_parent_indices if 0 <= i < len(dets)], dtype=int)
                core_indices = np.unique(np.concatenate((core_indices, protected)))
        current = set(dets)
        sources = [(int(index), dets[int(index)], float(coefficients[int(index)])) for index in core_indices]
        candidates, generation_stats = generate_candidate_partials(
            sources, norb, h1e, eri, ecore, workers=workers, current=current
        )
        generated = generation_stats["generated"]
        coupling_evaluations = generation_stats["coupling_evaluations"]
        scoring_started = time.perf_counter()
        scored, near_zero = _score_candidates(candidates, energy, h1e, eri, ecore, norb, method, diagonal_cache=diagonal_cache)
        scoring_s = time.perf_counter() - scoring_started
        passing = scored
        selected = scored[: min(batch_size, max(0, target_size - len(dets)))]
        selected_dets = [item[1] for item in selected]
        ham.append(selected_dets)
        dets.extend(selected_dets)
        termination = "iteration_in_progress"
        if not selected:
            termination = "support_shortfall"
        elif len(dets) >= target_size:
            termination = "target_reached"
        elif iteration + 1 >= max_iterations:
            termination = "iteration_cap"
        record = DynamicSCIRecord(
            method=method,
            iteration=iteration,
            determinant_count=len(dets) - len(selected_dets),
            energy_Eh=energy,
            residual_norm=residual,
            generated_candidates=generated,
            unique_external_candidates=len(candidates),
            scored_candidates=len(scored),
            passing_candidates=len(passing),
            retained_candidates=len(selected_dets),
            coupling_evaluations=coupling_evaluations,
            wall_time_s=time.perf_counter() - started,
            sparse_build_s=stats["wall_time_s"],
            raw_connected_candidates=stats["raw_connected_candidates"],
            stored_space_edges=stats["stored_off_diagonal_elements"],
            near_zero_denominator_candidates=near_zero,
            termination_status=termination,
        )
        records.append(record)
        iteration_metrics.append({"iteration": iteration, "energy_Eh": energy, "residual_norm": residual, "matrix_build_s": stats["wall_time_s"], "diagonalization_s": diagonalization_s, "candidate_generation_s": generation_stats["candidate_generation_s"], "merge_s": generation_stats["merge_s"], "scoring_s": scoring_s, "selection_s": time.perf_counter() - started, "determinant_count_after": len(dets), "selected": len(selected_dets), "wall_time_total_s": time.perf_counter() - started_all, "workers": workers, "coupling_evaluations": coupling_evaluations, "peak_rss_bytes": generation_stats.get("peak_rss_bytes")})
        if checkpoint is not None:
            checkpoint_started = time.perf_counter()
            checkpoint.parent.mkdir(parents=True, exist_ok=True)
            checkpoint.write_text(json.dumps({
                "schema_version": 1, "status": "CHECKPOINT",
                "provenance": checkpoint_provenance or {}, "iteration": iteration,
                "determinants": [{"alpha": int(d.alpha), "beta": int(d.beta)} for d in dets],
                "records": records_to_dict(records), "iteration_metrics": iteration_metrics,
                "basis_hash_ordered": ordered_determinant_hash(dets),
            }, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            iteration_metrics[-1]["checkpoint_io_s"] = time.perf_counter() - checkpoint_started
        if not selected_dets or len(dets) >= target_size:
            break
    matrix, final_stats = ham.matrix()
    final_energy, final_coefficients, final_residual = solve_sparse_ground_state(matrix)
    final_energy = float(np.dot(final_coefficients, matrix @ final_coefficients))
    return dets, records, float(final_energy), float(final_residual), iteration_metrics


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=Path, default=DEFAULT_SAMPLES)
    parser.add_argument("--candidate", default=None)
    parser.add_argument("--anchor-size", type=int, default=99)
    parser.add_argument("--target-size", type=int, default=5000)
    parser.add_argument("--batch-size", type=int, default=1000)
    parser.add_argument("--coefficient-core", type=int, default=500)
    parser.add_argument("--max-iterations", type=int, default=12)
    parser.add_argument("--method", choices=("EN_TOP_B", "ASCI_STYLE_TOP_B", "HCI_TOP_B"), default="EN_TOP_B")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--checkpoint", type=Path, default=None)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--extend-from", type=Path, default=None, help="certified K10 checkpoint to extend to K25")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if min(args.anchor_size, args.target_size, args.batch_size, args.coefficient_core, args.max_iterations) <= 0 or args.anchor_size > args.target_size:
        parser.error("sizes and max-iterations must be positive; anchor must not exceed target")
    samples = args.samples if args.samples.is_absolute() else ROOT / args.samples
    output = args.output if args.output.is_absolute() else ROOT / args.output
    ordering, sample_metadata = load_ordering(samples, args.candidate)
    if args.anchor_size > len(ordering):
        parser.error(f"anchor-size {args.anchor_size} exceeds measured support {len(ordering)}")
    anchor = ordering[: args.anchor_size]
    h1e, eri, ecore = load_integrals()
    started = time.perf_counter()
    if args.workers < 1:
        parser.error("--workers must be positive")
    if args.extend_from is not None:
        if args.resume:
            parser.error("--extend-from cannot be combined with --resume")
        if args.target_size != EXPECTED_K25_TARGET:
            parser.error("--extend-from only permits target-size 25000")
        if args.checkpoint is None:
            parser.error("--extend-from requires --checkpoint for the extended checkpoint")
    checkpoint = args.checkpoint if args.checkpoint is None or args.checkpoint.is_absolute() else ROOT / args.checkpoint
    extend_from = args.extend_from if args.extend_from is None or args.extend_from.is_absolute() else ROOT / args.extend_from
    if extend_from is not None and checkpoint.resolve() == extend_from.resolve():
        parser.error("--extend-from and --checkpoint must be different files")
    source_commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    provenance = {"source_commit": source_commit, "canonical_fcidump_path": "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump", "canonical_fcidump_sha256": "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7", "sample_archive_sha256": sha256(samples), "candidate": args.candidate, "method": args.method, "target_size": args.target_size, "batch_size": args.batch_size, "coefficient_core": args.coefficient_core, "workers": args.workers, "anchor_size": args.anchor_size, "deterministic_policy": DETERMINISTIC_POLICY, "python": platform.python_version()}
    resume_payload = None
    extension = None
    parent_determinants = None
    parent_final_energy = None
    parent_checkpoint_sha256 = None
    if extend_from is not None:
        if not extend_from.exists():
            parser.error("--extend-from requires an existing checkpoint")
        parent_checkpoint_sha256 = sha256(extend_from)
        parent_payload = json.loads(extend_from.read_text(encoding="utf-8"))
        parent_provenance = dict(provenance)
        parent_provenance["target_size"] = EXPECTED_K10_TARGET
        # K10 checkpoints written before this extension mode predate the
        # explicit policy field; all other provenance remains exact.
        stored_provenance = dict(parent_payload.get("provenance", {}))
        stored_provenance.setdefault("deterministic_policy", DETERMINISTIC_POLICY)
        for key in ("source_commit", "python"):
            if key in stored_provenance:
                parent_provenance[key] = stored_provenance[key]
        parent_payload["provenance"] = stored_provenance
        parent_determinants = validate_extension_checkpoint(parent_payload, parent_provenance, parent_checkpoint_sha256)
        parent_ham = IncrementalHamiltonian(parent_determinants, h1e, eri, ecore, norb=int(h1e.shape[0]))
        parent_matrix, _ = parent_ham.matrix()
        parent_coefficients = solve_sparse_ground_state(parent_matrix)[1]
        parent_final_energy = float(np.dot(parent_coefficients, parent_matrix @ parent_coefficients))
        if abs(parent_final_energy - EXPECTED_K10_ENERGY) > 1e-10:
            raise RuntimeError("K10 parent energy mismatch; refusing extension")
        resume_payload = parent_payload
    if args.resume:
        if checkpoint is None or not checkpoint.exists():
            parser.error("--resume requires an existing --checkpoint")
        resume_payload = json.loads(checkpoint.read_text(encoding="utf-8"))
        validate_checkpoint_payload(resume_payload, provenance)
    dets, records, final_energy, final_residual, iteration_metrics = run_recovery(anchor, h1e, eri, ecore, method=args.method, target_size=args.target_size, batch_size=args.batch_size, coefficient_core=args.coefficient_core, max_iterations=args.max_iterations, workers=args.workers, checkpoint=checkpoint, checkpoint_provenance=provenance, resume_payload=resume_payload)
    basis_hash = ordered_determinant_hash(dets)
    if extend_from is not None:
        extension = {"parent_target_size": EXPECTED_K10_TARGET, "target_size": EXPECTED_K25_TARGET, "parent_checkpoint_sha256": parent_checkpoint_sha256, "parent_basis_hash": ordered_determinant_hash(parent_determinants), "parent_final_energy_Eh": parent_final_energy, "parent_iteration_history_sha256": checkpoint_history_sha256(resume_payload)}
    hf = get_hf_determinant(*NELEC)
    manifest_path = output.with_name(output.stem + "_determinants.json")
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest = {"schema_version": 1, "status": "LOCAL_ZERO_HQC_INCREMENTAL_RECOVERY_DETERMINANT_MANIFEST", "system": "2fe_2s_30e_20o", "canonical_fcidump_sha256": "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7", "ordering": "final selected-CI basis order returned by incremental measured-only recovery", "determinant_count": len(dets), "determinants": [{"alpha": int(det.alpha), "beta": int(det.beta)} for det in dets], "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(), "command": " ".join(sys.argv)}
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_INCREMENTAL_HIGHER_RANK_RECOVERY",
        "system": "2fe_2s_30e_20o",
        "hamiltonian_source": "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump",
        "canonical_fcidump_sha256": "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7",
        "canonical_fcidump_source": "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump",
        "canonical_fcidump_file_sha256": sha256(ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"),
        "sample_source": str(samples.relative_to(ROOT)),
        "sample_archive_sha256": sha256(samples),
        "candidate": args.candidate,
        "sample_metadata": sample_metadata,
        "anchor_size": int(args.anchor_size),
        "target_size": int(args.target_size),
        "batch_size": int(args.batch_size),
        "coefficient_core": int(args.coefficient_core),
        "max_iterations": int(args.max_iterations),
        "workers": int(args.workers),
        "method": args.method,
        "proposal_policy": "first measured determinants from frozen frequency/first-seen ordering; no public or Hamiltonian-ranked padding",
        "recovery_policy": "same connected singles/doubles coefficient-dependent EN/HCI/ASCI selection as dynamic_sci, with incremental selected-space Hamiltonian construction",
        "returned_basis_size": len(dets),
        "final_energy_Eh": final_energy,
        "final_residual_norm": final_residual,
        "basis_hash_ordered": basis_hash,
        "rank_summary": rank_summary(dets, hf),
        "determinant_manifest": str(manifest_path.relative_to(ROOT)),
        "determinant_manifest_sha256": sha256(manifest_path),
        "iteration_metrics": iteration_metrics,
        "records": records_to_dict(records),
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "emulator_hqc": 0,
        "physical_hqc": 0,
        "provider_calls": 0,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "wall_time_s": float(time.perf_counter() - started),
        "runtime_accounting": {"total_s": float(time.perf_counter() - started), "candidate_generation_s": float(sum(x.get("candidate_generation_s", 0.0) for x in iteration_metrics)), "merge_s": float(sum(x.get("merge_s", 0.0) for x in iteration_metrics)), "diagonalization_s": float(sum(x.get("diagonalization_s", 0.0) for x in iteration_metrics)), "checkpoint_io_s": float(sum(x.get("checkpoint_io_s", 0.0) for x in iteration_metrics)), "peak_rss_bytes": max((int(x.get("peak_rss_bytes") or 0) for x in iteration_metrics), default=0)},
    }
    if extension is not None:
        payload["extension"] = extension
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "energy_Eh": final_energy, "residual": final_residual, "returned_basis": len(dets), "wall_time_s": payload["wall_time_s"], "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
