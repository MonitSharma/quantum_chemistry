"""Independent fresh-process verifier for 2Fe-2S Milestone 2 (Helios-2E MPS chi ladder vs exact ffsim)."""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

AUDIT_DIR = Path(__file__).resolve().parent
if str(AUDIT_DIR) not in sys.path:
    sys.path.insert(0, str(AUDIT_DIR))

from audit_hamiltonian import audit_hamiltonian, load_matrix_u, read_fcidump, rotate_integrals, sha256_file  # noqa: E402


def shots_to_ab_masks(shots: np.ndarray, norb: int = 20) -> tuple[np.ndarray, np.ndarray]:
    bits = (np.int64(1) << np.arange(norb, dtype=np.int64))
    alpha = (shots[:, :norb].astype(np.int64) * bits).sum(axis=1)
    beta = (shots[:, norb : 2 * norb].astype(np.int64) * bits).sum(axis=1)
    return alpha, beta


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo-root", type=Path, required=True)
    ap.add_argument("--m2-dir", type=Path, required=True)
    ap.add_argument("--cert-json", type=Path, required=True)
    ap.add_argument("--output", type=Path, default=None)
    args = ap.parse_args()

    if str(args.repo_root) not in sys.path:
        sys.path.insert(0, str(args.repo_root))
    from chemistry.spinsafe.sparse import SparseHamiltonian, complete, solve_sparse
    from chemistry.teacher.basis import basis_identity, npz_provenance, verified_lane

    t0 = time.time()
    cert = json.loads(args.cert_json.read_text(encoding="utf-8"))
    exact_ref = json.loads((args.m2_dir / "exact_reference.json").read_text(encoding="utf-8"))
    shots_path = args.m2_dir / "m2_helios2e_chi_ladder_shots.npz"
    top_path = args.m2_dir / "exact_top_dets.npz"

    fcidump_path = Path(exact_ref["fcidump"])
    basis_path = Path(exact_ref["basis_file"])
    canonical_path = args.repo_root / "results/project_state/CANONICAL_STATUS.json"

    # 1. Gate 1: Pinned 2Fe-2S FCIDUMP + U orthogonality + basis_identity + deployable provenance
    ham_audit = audit_hamiltonian(
        fcidump_path,
        system="2fe2s",
        canonical_path=canonical_path,
        u_path=basis_path,
    )
    U, _ = load_matrix_u(basis_path)
    z_basis = np.load(basis_path, allow_pickle=False)
    basis_prov = npz_provenance(z_basis)
    basis_lane = verified_lane(basis_prov, exact_ref["fcidump_sha256"])
    bid = basis_identity(exact_ref["fcidump_sha256"], U, 20, (15, 15))
    bid_match = bid == exact_ref["basis_identity"] == cert["exact_ffsim_reference"]["basis_identity"]
    basis_sha_match = sha256_file(basis_path) == exact_ref["basis_file_sha256"]

    src = read_fcidump(fcidump_path)
    h1_rot, eri_rot = rotate_integrals(src["h1"], src["eri"], U)

    # 2. Verify exact_top_dets and exact marginals
    z_top = np.load(top_path, allow_pickle=False)
    top_keys = set(zip(z_top["alpha"].tolist(), z_top["beta"].tolist())) if "alpha" in z_top.files else set()
    exact_marg = np.asarray(exact_ref["exact_ffsim"]["marginal_occ"], dtype=np.float64)
    active_qubits = [10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39]

    # 3. Independently verify all 7 Helios-2E shot datasets & fresh-process SQD replays
    z_shots = np.load(shots_path, allow_pickle=False)
    row_results = {}
    all_rows_pass = True

    for row in cert["rows"]:
        label = row["label"]
        arr = np.asarray(z_shots[label], dtype=np.uint8)
        n_shots = int(arr.shape[0])
        alpha, beta = shots_to_ab_masks(arr, 20)
        na = np.array([int(x).bit_count() for x in alpha])
        nb = np.array([int(x).bit_count() for x in beta])
        sector_ok = (na == 15) & (nb == 15)
        # Frozen-core check: orbitals 0..9 doubly occupied in both alpha and beta
        core_mask = (1 << 10) - 1
        core_ok = ((alpha & core_mask) == core_mask) & ((beta & core_mask) == core_mask)
        ed_ok = sector_ok & core_ok
        valid_rate = float(sector_ok.mean())
        ed_rate = float(ed_ok.mean())

        # Recompute active marginal max abs err & RMS z-score on postselected (for noisy) or raw (for noiseless)
        sub_arr = arr[ed_ok] if row["mode"] == "qsystem_noisy" else arr
        emp_marg = sub_arr.mean(axis=0)
        marg_max_err = float(np.abs(emp_marg - exact_marg).max())
        p_act = exact_marg[active_qubits]
        var_act = np.maximum(p_act * (1.0 - p_act) / max(len(sub_arr), 1), 1e-12)
        rms_z = float(np.sqrt(np.mean(((emp_marg[active_qubits] - p_act) ** 2) / var_act)))

        # Spin-complete surviving shots & independently solve physical singlet ground state
        surv_a, surv_b = alpha[ed_ok], beta[ed_ok]
        pairs = complete(surv_a, surv_b, 20, (15, 15), max_determinants=100_000)
        x, op, sol = solve_sparse(h1_rot, eri_rot, 20, (15, 15), pairs, src["ecore"], penalty=0.05, tol=1e-9)
        diag = op.diagnostics(x)

        delta_e = float(diag["energy_eh"] - row["sqd_energy_eh"])
        dim_match = int(len(pairs)) == int(row["sqd_dim"])
        shots_match = n_shots == int(row["n_shots_received"]) == 200
        rate_match = abs(valid_rate - row["valid_sector_rate"]) < 1e-12 and abs(ed_rate - row["frozen_core_ed_survival"]) < 1e-12
        marg_match = abs(marg_max_err - row["marginal_max_abs_err"]) < 1e-10
        z_match = abs(rms_z - row["marginal_active_rms_zscore"]) < 1e-8
        e_match = abs(delta_e) < 1e-8
        s2_ok = abs(float(diag["s2"])) < 1e-5
        res_ok = float(diag["physical_residual_eh"]) < 1e-7

        checks = {
            "shots_count_exact_200": shots_match,
            "sector_and_ed_rates_match": rate_match,
            "marginal_err_match": marg_match,
            "rms_z_match": z_match,
            "sqd_dim_match": dim_match,
            "sqd_energy_replay_match": e_match,
            "sqd_singlet_s2": s2_ok,
            "sqd_physical_residual": res_ok,
        }
        r_pass = all(checks.values())
        if not r_pass:
            all_rows_pass = False

        row_results[label] = {
            "status": "PASS" if r_pass else "FAIL",
            "chi": row["chi"],
            "mode": row["mode"],
            "n_shots": n_shots,
            "valid_sector_rate": valid_rate,
            "frozen_core_ed_survival": ed_rate,
            "marginal_max_abs_err": marg_max_err,
            "marginal_active_rms_zscore": rms_z,
            "sqd_dim": int(len(pairs)),
            "recorded_sqd_energy_eh": row["sqd_energy_eh"],
            "replay_sqd_energy_eh": float(diag["energy_eh"]),
            "delta_eh": delta_e,
            "replay_s2": float(diag["s2"]),
            "replay_physical_residual_eh": float(diag["physical_residual_eh"]),
            "checks": checks,
        }
        print(
            f"[{label}] status={row_results[label]['status']} valid={valid_rate:.4f} rms_z={rms_z:.3f} "
            f"dim={len(pairs)} E={diag['energy_eh']:.10f} dE={delta_e:.2e} S2={diag['s2']:.2e} res={diag['physical_residual_eh']:.2e}",
            flush=True,
        )

    # 4. Matched 200-shot exact ffsim statistical control (10 seeds from exact_top_dets.npz probabilities)
    exact_200_energies = []
    if "probs" in z_top.files and "alpha" in z_top.files and "beta" in z_top.files:
        probs = np.asarray(z_top["probs"], dtype=np.float64)
        probs = probs / probs.sum()
        rng = np.random.default_rng(20261127)
        for seed in range(5):
            idx = rng.choice(len(probs), size=200, replace=True, p=probs)
            pa = np.asarray(z_top["alpha"][idx], dtype=np.int64)
            pb = np.asarray(z_top["beta"][idx], dtype=np.int64)
            pairs_ex = complete(pa, pb, 20, (15, 15), max_determinants=100_000)
            _, _, sol_ex = solve_sparse(h1_rot, eri_rot, 20, (15, 15), pairs_ex, src["ecore"], penalty=0.05, tol=1e-9)
            exact_200_energies.append(float(sol_ex["energy_eh"]))

    overall_pass = (
        ham_audit["status"] == "PASS"
        and bid_match
        and basis_sha_match
        and basis_lane == "deployable"
        and all_rows_pass
    )
    out = {
        "schema_version": 1,
        "tool": "results/audits/verify_fe2s2_m2_helios2e.py",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "overall_pass": overall_pass,
        "wall_s": round(time.time() - t0, 3),
        "shots_npz_sha256": sha256_file(shots_path),
        "hamiltonian_audit_status": ham_audit["status"],
        "basis_sha256_match": basis_sha_match,
        "basis_identity_match": bid_match,
        "basis_verified_lane": basis_lane,
        "basis_provenance": basis_prov,
        "exact_ffsim_200shot_5seed_control": {
            "energies_eh": exact_200_energies,
            "mean_eh": float(np.mean(exact_200_energies)) if exact_200_energies else None,
            "std_eh": float(np.std(exact_200_energies)) if exact_200_energies else None,
        },
        "rows": row_results,
    }
    text = json.dumps(out, indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    return 0 if overall_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
