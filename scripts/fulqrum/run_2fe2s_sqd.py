#!/usr/bin/env python3
"""Run a hash-checked Fulqrum SQD support curve for canonical 2Fe-2S samples."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import resource
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np
import scipy
import scipy.sparse.linalg as spla
from pyscf import fci
from pyscf.fci import cistring
from pyscf.tools import fcidump
import fulqrum as fq

ROOT = Path(__file__).resolve().parents[2]
FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
SAMPLES = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/canonical_givens_double_sparse_g8_d32_10k.npz"
SAMPLE_META = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/canonical_givens_double_sparse_g8_d32_10k.json"
OUT = ROOT / "results/fulqrum_sqd_2fe2s/fulqrum_support_curve.json"
EXPECTED_FCIDUMP_SHA256 = "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7"
EXPECTED_SAMPLE_SHA256 = "98535891b5c3ecb98acdb5cc59c7a90fd969122a4cbd694f998f79f1eefe5ec8"
REFERENCE_EH = -116.60560912042881
REFERENCE_LABEL = "Phase B matched-hash Rayleigh value; residual 9.864909e-8 Eh; one-sided variational reference"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def atomic_json(path: Path, obj: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)


def rss_peak_mib() -> float:
    # Linux reports ru_maxrss in KiB.
    return float(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0)


def get_fullstring(raw_bits: np.ndarray, norb: int) -> str:
    # The archived rows already use Fulqrum's documented full-string convention:
    # beta[norb-1..0] followed by alpha[norb-1..0].
    full = "".join(str(int(x)) for x in raw_bits)
    if len(full) != 2 * norb:
        raise ValueError(f"bad string width {len(full)} != {2*norb}")
    return full


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fcidump", type=Path, default=FCIDUMP)
    parser.add_argument("--samples", type=Path, default=SAMPLES)
    parser.add_argument("--sample-meta", type=Path, default=SAMPLE_META)
    parser.add_argument("--output", type=Path, default=OUT)
    parser.add_argument("--sizes", type=int, nargs="+", default=[100, 250, 500, 1000])
    parser.add_argument("--tol", type=float, default=1e-9)
    parser.add_argument("--maxiter", type=int, default=2000)
    args = parser.parse_args()

    for path in (args.fcidump, args.samples, args.sample_meta):
        if not path.is_file():
            raise FileNotFoundError(path)

    fcidump_sha = sha256(args.fcidump)
    sample_sha = sha256(args.samples)
    if fcidump_sha != EXPECTED_FCIDUMP_SHA256:
        raise ValueError(f"FCIDUMP hash mismatch: {fcidump_sha}")
    if sample_sha != EXPECTED_SAMPLE_SHA256:
        raise ValueError(f"sample archive hash mismatch: {sample_sha}")

    metadata = json.loads(args.sample_meta.read_text(encoding="utf-8"))
    if metadata.get("fcidump_sha256") != fcidump_sha:
        raise ValueError("sample manifest FCIDUMP hash does not match selected Hamiltonian")
    if metadata.get("provider_calls") != 0:
        raise ValueError("expected zero-provider-call sample archive")
    if metadata.get("system") != "2fe_2s_30e_20o":
        raise ValueError(f"unexpected system metadata: {metadata.get('system')}")
    norb, nelec = 20, (15, 15)

    arrays = np.load(args.samples, allow_pickle=False)
    if len(arrays.files) != 1:
        raise ValueError(f"expected one candidate array, got {arrays.files}")
    candidate = arrays.files[0]
    rows = np.asarray(arrays[candidate], dtype=np.uint8)
    arrays.close()
    if rows.ndim != 2 or rows.shape[1] != 2 * norb:
        raise ValueError(f"expected (nshots,{2*norb}) sample matrix, got {rows.shape}")

    counts: Counter[str] = Counter()
    invalid = 0
    for row in rows:
        beta_half = row[:norb]
        alpha_half = row[norb:]
        if int(alpha_half.sum()) != nelec[0] or int(beta_half.sum()) != nelec[1]:
            invalid += 1
            continue
        counts[get_fullstring(row, norb)] += 1
    if invalid:
        raise ValueError(f"sample archive contains {invalid} invalid-sector rows")
    if not counts:
        raise ValueError("no valid sample configurations")
    hf_half = format((1 << nelec[0]) - 1, f"0{norb}b")
    hf = hf_half + hf_half
    first_seen: dict[str, int] = {}
    for shot_index, row in enumerate(rows):
        full = get_fullstring(row, norb)
        if full in counts:
            first_seen.setdefault(full, shot_index)
    ranked = sorted(counts, key=lambda s: (-counts[s], first_seen[s], s))
    if hf not in counts:
        ranked.append(hf)
    unique_with_hf = len(set(ranked))
    sizes = sorted(set(min(n, unique_with_hf) for n in args.sizes if n > 0) | {unique_with_hf})

    fci_data = fcidump.read(str(args.fcidump), verbose=0)
    h1 = np.asarray(fci_data["H1"])
    h2 = np.asarray(fci_data["H2"])
    ecore = float(fci_data["ECORE"])
    strings_a = cistring.make_strings(range(norb), nelec[0])
    strings_b = cistring.make_strings(range(norb), nelec[1])
    hf_int = (1 << nelec[0]) - 1
    ia = cistring.str2addr(norb, nelec[0], hf_int)
    ib = cistring.str2addr(norb, nelec[1], hf_int)
    ci_hf = np.zeros((len(strings_a), len(strings_b)))
    ci_hf[ia, ib] = 1.0
    pyscf_hf_e = float(fci.direct_spin1.energy(h1, h2, ci_hf, norb, nelec) + ecore)

    op_start = time.perf_counter()
    fop = fq.FermionicOperator.from_fcidump(str(args.fcidump))
    op = fop.extended_jw_transformation()
    op_seconds = time.perf_counter() - op_start
    hf_subspace = fq.Subspace([[hf]])
    hf_h = fq.SubspaceHamiltonian(op, hf_subspace)
    fq_hf_e = float(hf_h.diagonal_vector()[0])
    hf_abs_diff = abs(fq_hf_e - pyscf_hf_e)
    if hf_abs_diff > 2e-8:
        raise ValueError(
            f"Fulqrum/PySCF HF convention mismatch: {fq_hf_e:.14f} vs "
            f"{pyscf_hf_e:.14f}; abs diff {hf_abs_diff:.3e} Eh"
        )

    result = {
        "schema_version": 1,
        "status": "running",
        "study": "Fulqrum direct sampled-subspace SQD support curve",
        "host": platform.node(),
        "python": sys.version,
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "fulqrum_source": "/home/hclau/software/fulqrum",
        "fulqrum_commit": subprocess.check_output(
            ["git", "-C", "/home/hclau/software/fulqrum", "rev-parse", "HEAD"], text=True
        ).strip(),
        "inputs": {
            "fcidump": str(args.fcidump.relative_to(ROOT)),
            "fcidump_sha256": fcidump_sha,
            "sample_archive": str(args.samples.relative_to(ROOT)),
            "sample_archive_sha256": sample_sha,
            "sample_metadata": str(args.sample_meta.relative_to(ROOT)),
            "sample_candidate": candidate,
            "shots": int(len(rows)),
            "unique_valid_sampled_determinants": len(counts),
            "hartree_fock_added": hf not in counts,
            "invalid_sample_rows": invalid,
            "norb": norb,
            "nelec_alpha_beta": list(nelec),
            "provider_calls": 0,
            "hardware_calls": 0,
        },
        "reference": {
            "energy_eh": REFERENCE_EH,
            "label": REFERENCE_LABEL,
            "same_fcidump_sha256": fcidump_sha,
        },
        "convention_check": {
            "pyscf_hf_energy_eh": pyscf_hf_e,
            "fulqrum_hf_energy_eh": fq_hf_e,
            "absolute_difference_eh": hf_abs_diff,
            "pass_tolerance_eh": 2e-8,
        },
        "operator": {
            "construction_seconds": op_seconds,
            "fermionic_terms": int(fop.size()),
            "qubit_width": int(op.width),
        },
        "settings": {
            "subspace_mode": "full-string; exact measured alpha-beta pairings retained",
            "raw_sample_layout": "beta[norb-1..0] followed by alpha[norb-1..0]",
            "support_order": "descending empirical frequency, first-seen shot tie break",
            "support_sizes_including_hf": sizes,
            "eigensolver": "scipy.sparse.linalg.eigsh",
            "which": "SA",
            "tol": args.tol,
            "maxiter": args.maxiter,
            "omp_num_threads": os.environ.get("OMP_NUM_THREADS"),
        },
        "points": [],
    }
    atomic_json(args.output, result)
    print(f"FCIDUMP SHA256 {fcidump_sha}", flush=True)
    print(f"Sample SHA256 {sample_sha}", flush=True)
    print(f"shots={len(rows)} unique={len(counts)} invalid={invalid} candidate={candidate}", flush=True)
    print(f"Fulqrum/PySCF HF check difference={hf_abs_diff:.3e} Eh", flush=True)
    print(f"operator build took {op_seconds:.2f}s; width={op.width}, terms={fop.size()}", flush=True)

    hsub = fq.SubspaceHamiltonian(op, hf_subspace)
    for n in sizes:
        chosen: list[str] = []
        seen: set[str] = set()
        for string in [hf, *ranked]:
            if string not in seen:
                chosen.append(string)
                seen.add(string)
            if len(chosen) >= n:
                break
        sub_start = time.perf_counter()
        sub = fq.Subspace([chosen])
        hsub.update_subspace(sub)
        matrix_start = time.perf_counter()
        A = hsub.to_csr_linearoperator_fast()
        matrix_seconds = time.perf_counter() - matrix_start
        diag = np.asarray(hsub.diagonal_vector())
        v0 = np.zeros(len(sub), dtype=np.float64)
        v0[int(np.argmin(diag))] = 1.0
        solve_start = time.perf_counter()
        evals, evecs = spla.eigsh(
            A, k=1, which="SA", tol=args.tol, maxiter=args.maxiter, v0=v0
        )
        solve_seconds = time.perf_counter() - solve_start
        energy = float(evals[0])
        vector = np.asarray(evecs[:, 0])
        residual = float(np.linalg.norm(A @ vector - energy * vector))
        point = {
            "requested_support_size_including_hf": n,
            "actual_subspace_dimension": int(len(sub)),
            "support_construction_seconds": matrix_start - sub_start,
            "projection_seconds": matrix_seconds,
            "eigensolve_seconds": solve_seconds,
            "total_seconds": time.perf_counter() - sub_start,
            "csr_memory_bytes": int(A.memory_size),
            "process_peak_rss_mib": rss_peak_mib(),
            "energy_eh": energy,
            "error_vs_matched_phase_b_rayleigh_mEh": (energy - REFERENCE_EH) * 1000.0,
            "eigenpair_residual_eh": residual,
            "is_below_reference_by_more_than_1_microEh": bool(
                energy < REFERENCE_EH - 1e-6
            ),
        }
        result["points"].append(point)
        result["status"] = "running"
        atomic_json(args.output, result)
        print(json.dumps(point, sort_keys=True), flush=True)

    result["status"] = "completed"
    result["completed_at_unix"] = time.time()
    atomic_json(args.output, result)
    print(f"completed: {args.output}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
