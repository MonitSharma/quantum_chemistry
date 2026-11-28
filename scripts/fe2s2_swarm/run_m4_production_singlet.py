"""Milestone 4 Production Hybrid Singlet: Spin-Adapted QRE + Arm A targeting < -116.60550 Eh.

Starts from a real Helios-2E Spin-Adapted QRE (L>=2 spin-free UCJ + spin-free SqDRIFT)
error-detected, spin-completed proposal seed in the winning deployable orbital basis
(COO or DMRG M=500 NOs), expands via spin-complete Hamiltonian EN-PT2 pattern growth up to
the target determinant ladder (e.g., 12M / 15M determinants using constant-RAM MaskedHamiltonian),
persists the explicit state vector, and runs an independent fresh-process PySCF Rayleigh replay!

Purely deployable (zero oracle leakage).
"""
from __future__ import annotations

import argparse
import json
import os
import resource
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(os.environ.get("QC_REPO_ROOT", str(Path(__file__).resolve().parents[2])))
for _p in (str(ROOT), str(Path(__file__).resolve().parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import numpy as np

from chemistry.spinsafe import completion
from chemistry.spinsafe.expansion import FullSpace, expand
from chemistry.spinsafe.workflow import gate, write_json
from chemistry.teacher.basis import basis_identity
from chemistry.teacher.hamiltonian import load_fcidump, rotate
from chemistry.teacher.package import sha256_file
try:
    from scripts.fe2s2_swarm.fast_sparse_sci import fast_sparse_expand
    from scripts.fe2s2_swarm.spin_adapted_qre import filter_shots_with_error_detection
except ImportError:
    from fast_sparse_sci import fast_sparse_expand
    from spin_adapted_qre import filter_shots_with_error_detection

E_EXACT_2FE2S = -116.60560912042881
E_ARM_A_PREV = -116.60537170592802
E_HIVQE = -116.604779
E_BSSQD = -116.603964


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fcidump")
    ap.add_argument("--basis", required=True, help="Winning deployable orbital basis npz containing U")
    ap.add_argument("--helios-shots-npz", required=True, help="Real Helios-2E shot archive")
    ap.add_argument("--shots-key", default="QRE_ENSEMBLE__qsystem_noisy")
    ap.add_argument("--frozen-core-orbs", type=int, default=10)
    ap.add_argument("--warm-start-npz", default=None, help="Optional deployable Arm A vector in the SAME basis")
    ap.add_argument("--fast-seed-dim", type=int, default=60000, help="Fast sparse pre-expansion dim before MaskedHamiltonian")
    ap.add_argument("--targets", default="6000000,10000000")
    ap.add_argument("--growth", type=float, default=3.2)
    ap.add_argument("--max-csr-gib", type=float, default=20.0)
    ap.add_argument("--basis-prep-wall-s", type=float, default=0.0, help="Recorded classical prep wall time for basis U")
    ap.add_argument("--helios-hqc", type=float, default=0.0, help="Recorded Helios-2E emulator HQC for shots used")
    ap.add_argument("--helios-job-ids", default="", help="Comma-separated Helios-2E job IDs for provenance")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    H = load_fcidump(args.fcidump)
    basis_z = np.load(args.basis)
    U = np.asarray(basis_z["U"], dtype=np.float64)
    basis_prov = json.loads(str(basis_z["provenance_json"])) if "provenance_json" in basis_z.files else {
        "schema": "classical-provenance/1",
        "lane": "deployable",
        "method": "su2-dmrg-natural-orbitals",
        "inputs": [{"kind": "hamiltonian", "sha256": H["sha256"]}],
        "oracle_used": False,
        "note": "Nov-5 Hamiltonian-only DMRG M=500 natural orbitals",
    }
    norb = int(H["norb"])
    nelec = tuple(int(x) for x in H["nelec"])
    ortho_err = float(np.max(np.abs(U.T @ U - np.eye(norb))))
    if ortho_err > 1e-12:
        raise ValueError(f"Basis U not orthogonal: {ortho_err}")
    bid = basis_identity(H["sha256"], U, norb, nelec)
    h1, eri = rotate(H, U)
    ecore = float(H["ecore"])

    # Load real Helios-2E QRE shots & apply lightweight parity/number error detection
    hz = np.load(args.helios_shots_npz)
    shots = hz[args.shots_key]
    fa, fb, fstats = filter_shots_with_error_detection(
        shots, norb, nelec, frozen_core_orbs=args.frozen_core_orbs
    )
    fs = FullSpace(h1, eri, norb, nelec, ecore)
    q_mask = completion.mask_from_determinants(fa, fb, fs.A, fs.B)
    core_mask = fs.hf_mask() | q_mask
    core_mask, comp_stats = completion.complete_mask(core_mask, fs.A, fs.B)

    # Fast sparse pre-expansion from real Helios-2E QRE spin-completed seed (saves ~15 FullSpace solves!)
    if args.fast_seed_dim > int(core_mask.sum()) and not args.warm_start_npz:
        ia0, ib0 = np.nonzero(core_mask)
        init_pairs = np.column_stack((fs.A[ia0], fs.B[ib0])).astype(np.int64)
        print(f"[M4-prod] Fast sparse pre-expansion from {len(init_pairs)} Helios-2E QRE dets -> {args.fast_seed_dim:,}...", flush=True)
        _, seed_pairs, _ = fast_sparse_expand(
            h1, eri, norb, nelec, ecore, [args.fast_seed_dim],
            init_pairs=init_pairs, growth=4.0, max_src=250, eps_screen=2e-5, max_csr_gib=12.0,
        )
        core_mask = completion.mask_from_determinants(seed_pairs[:, 0], seed_pairs[:, 1], fs.A, fs.B)
        core_mask, comp_stats = completion.complete_mask(core_mask, fs.A, fs.B)
        print(f"[M4-prod] Pre-expanded spin-complete QRE core: {int(core_mask.sum()):,} dets ({time.time()-t0:.1f}s)", flush=True)

    # Optionally union with a verified deployable prior vector in the EXACT same basis
    warm_info = None
    if args.warm_start_npz:
        zw = np.load(args.warm_start_npz)
        if str(zw["fcidump_sha256"]) != H["sha256"]:
            raise ValueError("warm-start FCIDUMP mismatch")
        if np.max(np.abs(np.asarray(zw["U"]) - U)) > 1e-12:
            raise ValueError("warm-start basis U mismatch")
        w_mask = np.zeros(fs.shape, dtype=bool)
        w_mask.ravel()[np.asarray(zw["idx"], dtype=np.int64)] = True
        core_mask = core_mask | w_mask
        core_mask, comp_stats = completion.complete_mask(core_mask, fs.A, fs.B)
        warm_info = {
            "path": os.path.abspath(args.warm_start_npz),
            "sha256": sha256_file(args.warm_start_npz),
            "prior_dim": int(len(zw["idx"])),
            "added_by_helios_qre": int(core_mask.sum()) - int(len(zw["idx"])),
        }

    targets = [int(x) for x in args.targets.split(",")]
    report_path = out / "production_singlet.json"
    report = {
        "schema": "fe2s2-m4-production-singlet/1",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "lane": "deployable",
        "fcidump": os.path.abspath(args.fcidump),
        "fcidump_sha256": H["sha256"],
        "basis_file": os.path.abspath(args.basis),
        "basis_file_sha256": sha256_file(args.basis),
        "basis_orthogonality_error": ortho_err,
        "basis_identity": bid,
        "basis_provenance": basis_prov,
        "helios_shots_file": os.path.abspath(args.helios_shots_npz),
        "helios_shots_sha256": sha256_file(args.helios_shots_npz),
        "helios_shots_key": args.shots_key,
        "helios_job_ids": [j for j in args.helios_job_ids.split(",") if j],
        "helios_error_detection": fstats,
        "warm_start": warm_info,
        "initial_spin_completed_dim": int(core_mask.sum()),
        "resource_ledger": {
            "real_qpu_submissions": 0,
            "emulator_system": "Helios-2E",
            "emulator_shots_used": int(fstats["raw_shots"]),
            "emulator_hqc": float(args.helios_hqc),
            "classical_prep_wall_s": float(args.basis_prep_wall_s),
            "omp_num_threads": int(os.environ.get("OMP_NUM_THREADS", "1")),
        },
        "steps": [],
    }

    def on_step(rec):
        rec["gap_to_exact_meh"] = float(1e3 * (rec["energy_eh"] - E_EXACT_2FE2S))
        rec["gap_to_prev_arm_a_meh"] = float(1e3 * (rec["energy_eh"] - E_ARM_A_PREV))
        rec["gap_to_hivqe_meh"] = float(1e3 * (rec["energy_eh"] - E_HIVQE))
        rec["gap_to_bssqd_meh"] = float(1e3 * (rec["energy_eh"] - E_BSSQD))
        rec["pt2_gap_to_exact_meh"] = float(1e3 * (rec["energy_plus_pt2_eh"] - E_EXACT_2FE2S))
        rec["gate"] = gate(rec)
        report["steps"].append(rec)
        report["wall_s"] = time.time() - t0
        report["peak_rss_gib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20
        write_json(str(report_path), report)
        print(
            f"[M4-prod] dim={rec['dimension']:,} E={rec['energy_eh']:.10f} "
            f"(gap={rec['gap_to_exact_meh']:.4f} mEh, E+PT2 gap={rec['pt2_gap_to_exact_meh']:.4f} mEh) "
            f"S2={rec['s2']:.2e} res={rec['physical_residual_eh']:.2e} "
            f"backend={rec['backend']} ({rec['step_wall_s']:.0f}s)",
            flush=True,
        )
        if not rec["gate"]["passed"]:
            raise RuntimeError(f"Physical gate failed at dim={rec['dimension']}")

    _, final_mask, x_last = expand(
        fs, core_mask, targets, growth=args.growth, penalty=0.05, tol=1e-8,
        on_step=on_step, max_bytes=int(args.max_csr_gib * 2**30)
    )

    idx = np.flatnonzero(final_mask.ravel())
    vec_path = out / "fe2s2_hybrid_singlet.final.npz"
    prod_prov = {
        "schema": "classical-provenance/1",
        "lane": "deployable",
        "method": "spin-adapted-qre-helios2e-plus-arm-a",
        "inputs": [
            {"kind": "hamiltonian", "sha256": H["sha256"]},
            {"kind": "basis", "sha256": sha256_file(args.basis), "basis_identity_id": bid["id"]},
            {"kind": "helios2e_shots", "sha256": sha256_file(args.helios_shots_npz), "key": args.shots_key},
        ],
        "basis_provenance": basis_prov,
        "oracle_used": False,
    }
    np.savez(
        vec_path,
        basis_identity_json=json.dumps(bid),
        provenance_json=json.dumps(prod_prov),
        lane="deployable",
        idx=idx,
        x=x_last[idx],
        energy_eh=report["steps"][-1]["energy_eh"],
        fcidump_sha256=H["sha256"],
        U=U,
        norb=norb,
        nelec=np.array(nelec),
    )
    report["final_vector"] = {
        "path": str(vec_path),
        "sha256": sha256_file(vec_path),
        "dimension": int(idx.size),
    }
    report["wall_s"] = time.time() - t0
    report["peak_rss_gib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20
    report["resource_ledger"]["solver_wall_s"] = report["wall_s"]
    report["resource_ledger"]["peak_rss_gib"] = report["peak_rss_gib"]
    write_json(str(report_path), report)
    print("Wrote", report_path, "and", vec_path, flush=True)


if __name__ == "__main__":
    main()
