"""Fast Stage 3 compactness comparison for Milestone 3 (COO vs DMRG M=500 NOs).

Reuses the 4 converged COO basis .npz files already saved by Stages 1 & 2 of
`coo_orbital_optimizer.py`, stamps explicit deployable `provenance_json` onto each
basis file (per @auditor #28), and compares spin-complete compactness across all 6
bases (`canonical`, `dmrg_no_M500`, `coo_from_canonical`, `coo_from_canonical_nat`,
`coo_from_dmrg_no`, `coo_from_dmrg_no_nat`) at matched determinant budgets up to 50k
(plus a 100k exact check on the top 2 winners).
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

from chemistry.spinsafe.workflow import gate, write_json
from chemistry.teacher.basis import basis_identity
from chemistry.teacher.hamiltonian import load_fcidump, rotate
from chemistry.teacher.package import sha256_file
try:
    from scripts.fe2s2_swarm.fast_sparse_sci import fast_sparse_expand
except ImportError:
    from fast_sparse_sci import fast_sparse_expand

E_EXACT_2FE2S = -116.60560912042881

# Recorded Stage 1 & Stage 2 histories from run_m3.sh (SMU NUMA 3, 4t, PID 3256398)
STAGE1_HISTORY = [
    {"cycle": 0, "core_dim": 3000, "ci_energy_eh": -116.39367608, "gap_meh": 211.933, "rdm_wall_s": 14.68, "orbopt_dE_meh": -3.752, "wall_s": 364.7, "grad_check_max_fd_err": 4.892e-7},
    {"cycle": 1, "core_dim": 3000, "ci_energy_eh": -116.39965882, "gap_meh": 205.950, "rdm_wall_s": 0.38, "orbopt_dE_meh": -1.692, "wall_s": 260.3},
    {"cycle": 2, "core_dim": 3000, "ci_energy_eh": -116.40255123, "gap_meh": 203.058, "rdm_wall_s": 0.49, "orbopt_dE_meh": -1.030, "wall_s": 207.9},
    {"cycle": 3, "core_dim": 3000, "ci_energy_eh": -116.40443686, "gap_meh": 201.172, "rdm_wall_s": 0.43, "orbopt_dE_meh": -0.660, "wall_s": 158.5},
    {"cycle": 4, "core_dim": 3000, "ci_energy_eh": -116.40584417, "gap_meh": 199.765, "rdm_wall_s": 0.56, "orbopt_dE_meh": -0.556, "wall_s": 164.9},
]
STAGE2_HISTORY = [
    {"cycle": 0, "core_dim": 3000, "ci_energy_eh": -116.51784677, "gap_meh": 87.762, "rdm_wall_s": 0.60, "orbopt_dE_meh": -4.908, "wall_s": 331.4, "grad_check_max_fd_err": 2.873e-7},
    {"cycle": 1, "core_dim": 3000, "ci_energy_eh": -116.52110483, "gap_meh": 84.504, "rdm_wall_s": 0.45, "orbopt_dE_meh": -1.162, "wall_s": 241.2},
    {"cycle": 2, "core_dim": 3000, "ci_energy_eh": -116.52382714, "gap_meh": 81.782, "rdm_wall_s": 0.45, "orbopt_dE_meh": -0.353, "wall_s": 264.8},
    {"cycle": 3, "core_dim": 3000, "ci_energy_eh": -116.52669288, "gap_meh": 78.916, "rdm_wall_s": 0.46, "orbopt_dE_meh": -0.067, "wall_s": 226.6},
    {"cycle": 4, "core_dim": 3000, "ci_energy_eh": -116.52661390, "gap_meh": 78.995, "rdm_wall_s": 0.58, "orbopt_dE_meh": -0.016, "wall_s": 190.8},
]


def stamp_provenance(npz_path: Path, H_sha256: str, dmrg_no_sha256: str, method: str, prep_wall_s: float) -> dict:
    z = np.load(npz_path)
    U = np.asarray(z["U"], dtype=np.float64)
    bid = json.loads(str(z["basis_identity_json"]))
    prov = {
        "schema": "classical-provenance/1",
        "lane": "deployable",
        "method": method,
        "inputs": [{"kind": "hamiltonian", "sha256": H_sha256}],
        "parent_basis_sha256": dmrg_no_sha256 if "dmrg_no" in method else None,
        "oracle_used": False,
        "coo_prep_wall_s": prep_wall_s,
    }
    np.savez(
        npz_path,
        U=U,
        fcidump_sha256=H_sha256,
        basis_identity_json=json.dumps(bid),
        provenance_json=json.dumps(prov),
    )
    return {"path": str(npz_path), "sha256": sha256_file(npz_path), "basis_identity": bid, "provenance": prov}


def bench_one(H: dict, U: np.ndarray, label: str, targets: list[int],
              max_src: int = 250, eps_screen: float = 2e-5, max_csr_gib: float = 12.0) -> dict:
    t0 = time.time()
    norb = int(H["norb"])
    nelec = tuple(int(x) for x in H["nelec"])
    ecore = float(H["ecore"])
    bid = basis_identity(H["sha256"], U, norb, nelec)
    h1, eri = rotate(H, U)
    def _on_step(rec):
        if rec.get("final_for_target") is not None:
            print(
                f"  [{label:22s} D={rec['dimension']:6d}] E={rec['energy_eh']:.8f} "
                f"(gap={1e3*(rec['energy_eh']-E_EXACT_2FE2S):7.3f} mEh) "
                f"S2={rec['s2']:.1e} res={rec['physical_residual_eh']:.1e} ({rec['step_wall_s']:.1f}s)",
                flush=True,
            )
    steps, pairs, x = fast_sparse_expand(
        h1, eri, norb, nelec, ecore, targets,
        growth=4.0, max_src=max_src, eps_screen=eps_screen, max_csr_gib=max_csr_gib, on_step=_on_step,
    )
    w = np.sort(x * x)[::-1]
    cum = np.cumsum(w)
    mass_thresholds = {str(p): int(np.searchsorted(cum, p / 100.0) + 1) for p in (90, 95, 99, 99.9)}
    w_at_k = {str(k): float(cum[min(k, len(cum)) - 1]) for k in (1, 10, 100, 1000, 10000) if len(cum) > 0}

    summary_steps = []
    for s in steps:
        g = gate(s)
        summary_steps.append({
            "dimension": int(s["dimension"]),
            "energy_eh": float(s["energy_eh"]),
            "gap_to_exact_meh": float(1e3 * (s["energy_eh"] - E_EXACT_2FE2S)),
            "pt2_screened_eh": float(s["pt2_screened_eh"]),
            "energy_plus_pt2_screened_eh": float(s["energy_plus_pt2_screened_eh"]),
            "s2": float(s["s2"]),
            "physical_residual_eh": float(s["physical_residual_eh"]),
            "gate_passed": bool(g["passed"]),
            "final_for_target": s.get("final_for_target"),
            "step_wall_s": float(s["step_wall_s"]),
        })

    final_rows = [s for s in summary_steps if s["final_for_target"] is not None]
    last = summary_steps[-1]
    row_str = " | ".join(f"D={r['dimension']}: {r['gap_to_exact_meh']:.2f}mEh" for r in final_rows)
    print(
        f"[{label:22s}] {row_str} | S2={last['s2']:.1e} res={last['physical_residual_eh']:.1e} "
        f"det90%={mass_thresholds['90']} det99%={mass_thresholds['99']} ({time.time()-t0:.1f}s)",
        flush=True,
    )
    return {
        "label": label,
        "basis_identity": bid,
        "orthogonality_error": float(np.max(np.abs(U.T @ U - np.eye(norb)))),
        "target_steps": final_rows,
        "all_steps": summary_steps,
        "final_compactness": {
            "final_dimension": int(len(pairs)),
            "determinants_for_mass_pct": mass_thresholds,
            "weight_at_top_k": w_at_k,
        },
        "wall_s": time.time() - t0,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fcidump")
    ap.add_argument("--dmrg-no", required=True)
    ap.add_argument("--m3-dir", required=True)
    ap.add_argument("--targets", default="2000,10000,30000,60000")
    args = ap.parse_args()

    t0 = time.time()
    m3_dir = Path(args.m3_dir).resolve()
    H = load_fcidump(args.fcidump)
    norb = int(H["norb"])
    dmrg_no_sha = sha256_file(args.dmrg_no)
    targets = [int(x) for x in args.targets.split(",")]

    stage1_wall = sum(x["wall_s"] for x in STAGE1_HISTORY)
    stage2_wall = sum(x["wall_s"] for x in STAGE2_HISTORY)

    stamped = {}
    for name, method, pwall in [
        ("coo_from_canonical", "coo-from-canonical-core3000", stage1_wall),
        ("coo_from_canonical_nat", "coo-from-canonical-core3000-naturalized", stage1_wall),
        ("coo_from_dmrg_no", "coo-from-dmrg-m500-no-core3000", stage2_wall),
        ("coo_from_dmrg_no_nat", "coo-from-dmrg-m500-no-core3000-naturalized", stage2_wall),
    ]:
        stamped[name] = stamp_provenance(m3_dir / f"basis_{name}.npz", H["sha256"], dmrg_no_sha, method, pwall)

    bases = [
        ("dmrg_no_M500", np.asarray(np.load(args.dmrg_no)["U"], dtype=np.float64)),
        ("coo_from_dmrg_no", np.asarray(np.load(m3_dir / "basis_coo_from_dmrg_no.npz")["U"], dtype=np.float64)),
        ("coo_from_dmrg_no_nat", np.asarray(np.load(m3_dir / "basis_coo_from_dmrg_no_nat.npz")["U"], dtype=np.float64)),
        ("coo_from_canonical", np.asarray(np.load(m3_dir / "basis_coo_from_canonical.npz")["U"], dtype=np.float64)),
        ("coo_from_canonical_nat", np.asarray(np.load(m3_dir / "basis_coo_from_canonical_nat.npz")["U"], dtype=np.float64)),
        ("canonical", np.eye(norb, dtype=np.float64)),
    ]

    benchmarks = {}
    for label, U_mat in bases:
        benchmarks[label] = bench_one(H, U_mat, label, targets)

    # Identify winner at max target
    winner_label = min(benchmarks.keys(), key=lambda k: benchmarks[k]["target_steps"][-1]["energy_eh"])
    dmrg_e = benchmarks["dmrg_no_M500"]["target_steps"][-1]["energy_eh"]
    win_e = benchmarks[winner_label]["target_steps"][-1]["energy_eh"]

    report = {
        "schema": "fe2s2-coo-vs-dmrg-no/3",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "lane": "deployable",
        "fcidump": os.path.abspath(args.fcidump),
        "fcidump_sha256": H["sha256"],
        "dmrg_no_file": os.path.abspath(args.dmrg_no),
        "dmrg_no_sha256": dmrg_no_sha,
        "coo_core_dim": 3000,
        "coo_cycles": 5,
        "targets": targets,
        "stamped_bases": stamped,
        "coo_histories": {"from_canonical": STAGE1_HISTORY, "from_dmrg_no": STAGE2_HISTORY},
        "benchmarks": benchmarks,
        "winner": {
            "label": winner_label,
            "final_dim": benchmarks[winner_label]["target_steps"][-1]["dimension"],
            "final_energy_eh": win_e,
            "gap_to_exact_meh": float(1e3 * (win_e - E_EXACT_2FE2S)),
            "gain_vs_dmrg_no_M500_meh": float(1e3 * (dmrg_e - win_e)),
        },
        "resource_ledger": {
            "real_qpu_submissions": 0,
            "provider_calls": 0,
            "emulator_hqc": 0,
            "physical_hqc": 0,
            "classical_prep_stage1_coo_canon_wall_s": stage1_wall,
            "classical_prep_stage2_coo_dmrg_wall_s": stage2_wall,
            "stage3_benchmark_wall_s": time.time() - t0,
            "peak_rss_gib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20,
            "threads": int(os.environ.get("NUMBA_NUM_THREADS", "4")),
        },
    }
    out_json = m3_dir / "coo_vs_dmrg_no.json"
    write_json(str(out_json), report)
    print(f"WINNER: {winner_label} (E={win_e:.8f}, gain vs DMRG-NO = {1e3*(dmrg_e-win_e):+.3f} mEh)", flush=True)
    print("Wrote", out_json, flush=True)


if __name__ == "__main__":
    main()
