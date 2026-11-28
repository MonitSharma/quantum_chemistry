"""Independent fresh-process Gates 1-7 verifier for N2 Milestone 3 Addendum (3 short-bond 0.80/0.90/1.00A WP0.1 teachers)."""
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

from audit_hamiltonian import sha256_file  # noqa: E402
from audit_state_replay import audit_selected_ci  # noqa: E402

CASES = [
    ("0.80A", "0-80", "n2_0-80_d2h_no_dmrg_M5000_teacher"),
    ("0.90A", "0-90", "n2_0-90_d2h_no_dmrg_M5000_teacher"),
    ("1.00A", "1-00", "n2_1-00_d2h_no_dmrg_M5000_teacher"),
]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo-root", type=Path, required=True)
    ap.add_argument("--manifest-dir", type=Path, required=True)
    ap.add_argument("--state-dir", type=Path, required=True)
    ap.add_argument("--m2-dir", type=Path, default=Path("/home/hclau/swarm_runs/n2/m2_high_m"))
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()

    if str(args.repo_root) not in sys.path:
        sys.path.insert(0, str(args.repo_root))
    from chemistry.teacher.basis import basis_identity
    from chemistry.teacher.package import SCHEMA, load_teacher

    canonical = args.repo_root / "results/project_state/CANONICAL_STATUS.json"
    t0 = time.time()
    results = {}
    all_passed = True

    for geom, tag, stem in CASES:
        mpath = args.manifest_dir / f"{stem}.json"
        spath = args.state_dir / f"{stem}.npz"
        upath = args.m2_dir / f"R{tag}" / "u_from_qat.npz"

        manifest = json.loads(mpath.read_text(encoding="utf-8"))
        fcidump_path = Path(manifest["fcidump"])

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

        z_state = np.load(spath, allow_pickle=False)
        z_u = np.load(upath, allow_pickle=False)
        u_diff = float(np.abs(np.asarray(z_state["U"], dtype=np.float64) - np.asarray(z_u["U_qat_to_run"], dtype=np.float64)).max())
        u_matches = u_diff < 1e-14

        state_sha = sha256_file(spath)
        source_sha_ok = state_sha == manifest.get("source_sha256")
        schema_ok = manifest.get("schema") == SCHEMA and manifest.get("source_format") == "sparse_npz"
        lane_ok = manifest.get("lane") == "oracle"
        bid_recomputed = basis_identity(manifest["fcidump_sha256"], np.asarray(z_state["U"], dtype=np.float64), 28, (7, 7))
        bid_ok = bid_recomputed == manifest.get("basis_identity")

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
            "u_matches_qat_direct_m2": u_matches,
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
            "u_max_diff_vs_m2_qat_direct": u_diff,
            "checks": {**rep["checks"], **extra_checks},
            "defects": rep["defects"] + ([f"load_teacher error: {load_err}"] if load_err else []),
            "audit_wall_s": round(rep["wall_s"], 3),
        }
        print(
            f"[{geom}] {results[geom]['status']} D={results[geom]['dimension']} "
            f"E={results[geom]['replay_energy_eh']:.10f} dE={results[geom]['delta_eh']:.2e} "
            f"S2={results[geom]['s2']:.2e} res={results[geom]['physical_residual_eh']:.2e} ({results[geom]['audit_wall_s']}s)",
            flush=True,
        )

    out = {
        "schema_version": 1,
        "tool": "results/audits/verify_n2_m3_addendum.py",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "all_passed": all_passed,
        "n_cases": len(CASES),
        "n_passed": sum(1 for v in results.values() if v["status"] == "PASS"),
        "total_audit_wall_s": round(time.time() - t0, 3),
        "geometries": results,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
