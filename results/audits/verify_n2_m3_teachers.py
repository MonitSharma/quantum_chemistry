"""Independent fresh-process Gates 1-7 batch verifier for N2 Milestone 3 WP0.1 teacher packages."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

AUDIT_DIR = Path(__file__).resolve().parent
if str(AUDIT_DIR) not in sys.path:
    sys.path.insert(0, str(AUDIT_DIR))

from audit_hamiltonian import sha256_file  # noqa: E402
from audit_state_replay import audit_selected_ci  # noqa: E402

CASES = [
    ("1.10A", "1-10", "n2_1-10_d2h_no_dmrg_M4000_teacher", "U_qat_to_d2h_no"),
    ("1.20A", "1-20", "n2_1-20_d2h_no_dmrg_M4000_teacher", "U_qat_to_d2h_no"),
    ("1.50A", "1-50", "n2_1-50_d2h_no_dmrg_M5000_teacher", "U_qat_to_refined_no"),
    ("2.00A", "2-00", "n2_2-00_d2h_no_dmrg_M4000_teacher", "U_qat_to_d2h_no"),
    ("2.50A", "2-50", "n2_2-50_d2h_no_dmrg_M4000_teacher", "U_qat_to_d2h_no"),
    ("3.00A", "3-00", "n2_3-00_d2h_no_dmrg_M4000_teacher", "U_qat_to_d2h_no"),
]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo-root", type=Path, required=True)
    ap.add_argument("--manifest-dir", type=Path, required=True)
    ap.add_argument("--state-dir", type=Path, required=True)
    ap.add_argument("--u-dir", type=Path, required=True)
    ap.add_argument("--output", type=Path, default=None)
    args = ap.parse_args()

    if str(args.repo_root) not in sys.path:
        sys.path.insert(0, str(args.repo_root))
    from chemistry.teacher.basis import basis_identity
    from chemistry.teacher.package import SCHEMA, load_teacher

    canonical = args.repo_root / "results/project_state/CANONICAL_STATUS.json"
    t0 = time.time()
    results = {}
    all_passed = True

    for geom, tag, stem, u_key in CASES:
        mpath = args.manifest_dir / f"{stem}.json"
        spath = args.state_dir / f"{stem}.npz"
        upath = args.u_dir / f"n2_{tag}_u_transforms.npz"

        manifest = json.loads(mpath.read_text(encoding="utf-8"))
        fcidump_path = Path(manifest["fcidump"])

        # Independent Gates 1-5 sparse-CI fresh-process replay via audit_state_replay
        rep = audit_selected_ci(
            "sparse-ci",
            spath,
            fcidump_path,
            system="n2",
            geometry=geom,
            canonical_path=canonical,
            recorded_energy_override=float(manifest["recorded"]["energy_eh"]),
            pyscf_check=False,
        )

        # Cross-check U against Gate-1-certified M1 U matrix
        z_state = np.load(spath, allow_pickle=False)
        z_u = np.load(upath, allow_pickle=False)
        u_diff_m1 = float(np.abs(np.asarray(z_state["U"], dtype=np.float64) - np.asarray(z_u[u_key], dtype=np.float64)).max())
        u_matches_m1 = u_diff_m1 < 1e-14

        # Check WP0.1 manifest schema, source_sha256, lane=oracle, basis_identity, and load_teacher()
        state_sha = sha256_file(spath)
        source_sha_ok = state_sha == manifest.get("source_sha256")
        schema_ok = manifest.get("schema") == SCHEMA and manifest.get("source_format") == "sparse_npz"
        lane_ok = manifest.get("lane") == "oracle"
        bid_recomputed = basis_identity(manifest["fcidump_sha256"], np.asarray(z_state["U"], dtype=np.float64), 28, (7, 7))
        bid_ok = bid_recomputed == manifest.get("basis_identity")

        # Verify load_teacher API works cleanly (WP0.1 compatibility)
        try:
            T = load_teacher(str(mpath), verify_hash=True)
            load_teacher_ok = (
                T.norb == 28
                and tuple(T.nelec) == (7, 7)
                and len(T.coefficients) == rep["sector_info"]["dimension"]
                and abs(float(np.linalg.norm(T.coefficients)) - 1.0) < 1e-8
            )
            load_err = None
        except Exception as exc:
            load_teacher_ok = False
            load_err = str(exc)

        extra_checks = {
            "u_matches_gate1_certified_m1": u_matches_m1,
            "manifest_source_sha256_match": source_sha_ok,
            "wp01_schema_and_format": schema_ok,
            "lane_explicitly_oracle": lane_ok,
            "basis_identity_exact_match": bid_ok,
            "load_teacher_verified": load_teacher_ok,
        }
        case_pass = (rep["status"] == "PASS") and all(extra_checks.values())
        if not case_pass:
            all_passed = False

        results[geom] = {
            "name": stem,
            "status": "PASS" if case_pass else "FAIL",
            "manifest_sha256": sha256_file(mpath),
            "state_sha256": state_sha,
            "dimension": rep["sector_info"]["dimension"],
            "spin_closed": rep["sector_info"]["spin_closed"],
            "recorded_energy_eh": rep["recorded_energy_eh"],
            "replay_energy_eh": rep["replay_energy_eh"],
            "delta_eh": rep["delta_eh"],
            "raw_vector_norm": rep["norm"],
            "s2": rep["s2"],
            "physical_residual_eh": rep["physical_residual_eh"],
            "u_max_diff_vs_m1_cert": u_diff_m1,
            "evaluator": rep["evaluator_details"].get("evaluator"),
            "dmrg_source_energy_eh": manifest["recorded"].get("dmrg_replayed_energy_eh"),
            "dmrg_bond_dim": manifest["recorded"].get("dmrg_bond_dim"),
            "export_wall_s": manifest["recorded"].get("export_wall_s"),
            "export_peak_rss_gib": manifest["recorded"].get("peak_rss_gib"),
            "checks": {**rep["checks"], **extra_checks},
            "defects": rep["defects"] + ([f"load_teacher error: {load_err}"] if load_err else []),
            "audit_wall_s": round(rep["wall_s"], 3),
        }
        print(
            f"[{geom}] status={results[geom]['status']} D={results[geom]['dimension']} "
            f"E={results[geom]['replay_energy_eh']:.10f} dE={results[geom]['delta_eh']:.2e} "
            f"norm={results[geom]['raw_vector_norm']:.12f} S2={results[geom]['s2']:.2e} "
            f"res={results[geom]['physical_residual_eh']:.2e} ({results[geom]['audit_wall_s']}s)",
            flush=True,
        )

    out = {
        "schema_version": 1,
        "tool": "results/audits/verify_n2_m3_teachers.py",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "all_passed": all_passed,
        "n_cases": len(CASES),
        "n_passed": sum(1 for v in results.values() if v["status"] == "PASS"),
        "total_audit_wall_s": round(time.time() - t0, 3),
        "geometries": results,
    }
    text = json.dumps(out, indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
