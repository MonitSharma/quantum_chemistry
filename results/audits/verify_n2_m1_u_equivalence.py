"""Independent fresh-process Gate 1 batch verifier for N2 Milestone 1 (exact U equivalence)."""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

AUDIT_DIR = Path(__file__).resolve().parent
if str(AUDIT_DIR) not in sys.path:
    sys.path.insert(0, str(AUDIT_DIR))

from audit_hamiltonian import audit_hamiltonian, sha256_file  # noqa: E402

GEOMS = [
    ("0.80A", "0-80"),
    ("0.90A", "0-90"),
    ("1.00A", "1-00"),
    ("1.10A", "1-10"),
    ("1.20A", "1-20"),
    ("1.50A", "1-50"),
    ("2.00A", "2-00"),
    ("2.50A", "2-50"),
    ("3.00A", "3-00"),
]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--canonical-status", type=Path, required=True)
    ap.add_argument("--qat-dir", type=Path, required=True)
    ap.add_argument("--live-dir", type=Path, required=True)
    ap.add_argument("--d2h-campaign-dir", type=Path, required=True)
    ap.add_argument("--refined-150-dir", type=Path, required=True)
    ap.add_argument("--u-dir", type=Path, required=True)
    ap.add_argument("--output", type=Path, default=None)
    args = ap.parse_args()

    t0 = time.time()
    results = {}
    n_live_to_qat_pass = 0
    n_qat_to_d2h_pass = 0
    n_live_to_d2h_pass = 0
    strict_pass_geoms = []
    invariant_floor_geoms = []

    for geom, tag in GEOMS:
        qat_fci = args.qat_dir / f"n2_{tag}_14e_28o.fcidump"
        live_fci = args.live_dir / f"n2_{tag}_14e_28o.fcidump"
        d2h_fci = args.d2h_campaign_dir / f"R{tag}" / f"n2_{tag}_d2h_natural_orbitals.fcidump"
        u_npz = args.u_dir / f"n2_{tag}_u_transforms.npz"

        r_live_qat = audit_hamiltonian(
            live_fci,
            system="n2",
            geometry=geom,
            canonical_path=args.canonical_status,
            u_path=u_npz,
            u_key="U_live_to_qat",
            rotated_fcidump_path=qat_fci,
        )
        r_qat_d2h = audit_hamiltonian(
            qat_fci,
            system="n2",
            geometry=geom,
            canonical_path=args.canonical_status,
            u_path=u_npz,
            u_key="U_qat_to_d2h_no",
            rotated_fcidump_path=d2h_fci,
        )
        r_live_d2h = audit_hamiltonian(
            live_fci,
            system="n2",
            geometry=geom,
            canonical_path=args.canonical_status,
            u_path=u_npz,
            u_key="U_live_to_d2h_no",
            rotated_fcidump_path=d2h_fci,
        )

        entry = {
            "tag": tag,
            "u_npz_sha256": sha256_file(u_npz),
            "live_to_qat": {
                "status": r_live_qat["status"],
                "max_dh1": r_live_qat["rotated_fcidump_check"]["max_abs_delta_h1_eh"],
                "max_deri": r_live_qat["rotated_fcidump_check"]["max_abs_delta_eri_eh"],
                "d_ecore": r_live_qat["rotated_fcidump_check"]["ecore_abs_diff_eh"],
                "orth_err": r_live_qat["orbital_transform_u"]["max_abs_utu_minus_i"],
                "live_sha256": r_live_qat["source_fcidump"]["sha256"],
                "qat_sha256": r_live_qat["rotated_fcidump_check"]["rotated_fcidump"]["sha256"],
                "defects": r_live_qat["defects"],
            },
            "qat_to_d2h_no": {
                "status": r_qat_d2h["status"],
                "max_dh1": r_qat_d2h["rotated_fcidump_check"]["max_abs_delta_h1_eh"],
                "max_deri": r_qat_d2h["rotated_fcidump_check"]["max_abs_delta_eri_eh"],
                "d_ecore": r_qat_d2h["rotated_fcidump_check"]["ecore_abs_diff_eh"],
                "orth_err": r_qat_d2h["orbital_transform_u"]["max_abs_utu_minus_i"],
                "eri_super_eig_diff": r_qat_d2h["rotated_fcidump_check"]["rotation_invariant_diffs"]["eri_super_eigvals_max_diff"],
                "h1_eig_diff": r_qat_d2h["rotated_fcidump_check"]["rotation_invariant_diffs"]["h1_eigvals_max_diff"],
                "d2h_sha256": r_qat_d2h["rotated_fcidump_check"]["rotated_fcidump"]["sha256"],
                "defects": r_qat_d2h["defects"],
            },
            "live_to_d2h_no": {
                "status": r_live_d2h["status"],
                "max_dh1": r_live_d2h["rotated_fcidump_check"]["max_abs_delta_h1_eh"],
                "max_deri": r_live_d2h["rotated_fcidump_check"]["max_abs_delta_eri_eh"],
                "d_ecore": r_live_d2h["rotated_fcidump_check"]["ecore_abs_diff_eh"],
                "orth_err": r_live_d2h["orbital_transform_u"]["max_abs_utu_minus_i"],
                "defects": r_live_d2h["defects"],
            },
        }

        if geom == "1.50A":
            ref_fci = args.refined_150_dir / "n2_1-50_d2h_refined_natural_orbitals.fcidump"
            r_qat_ref = audit_hamiltonian(
                qat_fci,
                system="n2",
                geometry=geom,
                canonical_path=args.canonical_status,
                u_path=u_npz,
                u_key="U_qat_to_refined_no",
                rotated_fcidump_path=ref_fci,
            )
            r_live_ref = audit_hamiltonian(
                live_fci,
                system="n2",
                geometry=geom,
                canonical_path=args.canonical_status,
                u_path=u_npz,
                u_key="U_live_to_refined_no",
                rotated_fcidump_path=ref_fci,
            )
            entry["qat_to_refined_no"] = {
                "status": r_qat_ref["status"],
                "max_dh1": r_qat_ref["rotated_fcidump_check"]["max_abs_delta_h1_eh"],
                "max_deri": r_qat_ref["rotated_fcidump_check"]["max_abs_delta_eri_eh"],
                "d_ecore": r_qat_ref["rotated_fcidump_check"]["ecore_abs_diff_eh"],
                "orth_err": r_qat_ref["orbital_transform_u"]["max_abs_utu_minus_i"],
                "ref_sha256": r_qat_ref["rotated_fcidump_check"]["rotated_fcidump"]["sha256"],
                "defects": r_qat_ref["defects"],
            }
            entry["live_to_refined_no"] = {
                "status": r_live_ref["status"],
                "max_dh1": r_live_ref["rotated_fcidump_check"]["max_abs_delta_h1_eh"],
                "max_deri": r_live_ref["rotated_fcidump_check"]["max_abs_delta_eri_eh"],
                "d_ecore": r_live_ref["rotated_fcidump_check"]["ecore_abs_diff_eh"],
                "orth_err": r_live_ref["orbital_transform_u"]["max_abs_utu_minus_i"],
                "defects": r_live_ref["defects"],
            }

        if r_live_qat["status"] == "PASS":
            n_live_to_qat_pass += 1
        if r_qat_d2h["status"] == "PASS":
            n_qat_to_d2h_pass += 1
            strict_pass_geoms.append(geom)
        else:
            invariant_floor_geoms.append(geom)
        if r_live_d2h["status"] == "PASS":
            n_live_to_d2h_pass += 1

        results[geom] = entry

    summary = {
        "schema_version": 1,
        "tool": "results/audits/verify_n2_m1_u_equivalence.py",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "wall_s": round(time.time() - t0, 3),
        "n_geometries": len(GEOMS),
        "live_to_qat_passed": n_live_to_qat_pass,
        "qat_to_d2h_no_strict_passed": n_qat_to_d2h_pass,
        "live_to_d2h_no_strict_passed": n_live_to_d2h_pass,
        "strict_pass_geometries": strict_pass_geoms,
        "below_1e12_failed_geometries": invariant_floor_geoms,
        "refined_150_passed": (
            results["1.50A"]["qat_to_refined_no"]["status"] == "PASS"
            and results["1.50A"]["live_to_refined_no"]["status"] == "PASS"
        ),
        "geometries": results,
    }
    text = json.dumps(summary, indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
