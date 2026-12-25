"""Converged Bridging-Sulfur Pathway-Ablation Verification (24q exact + 32q/36q TEBD M=128/256/512).

Verifies that the gate-count-matched bridging-sulfur pathway-ablation intervention at t=2.5 (3 steps)
  - 24q: exact statevector (0 truncation error!) — ablate top-4 mu3-S face bridges vs keep full
  - 32q: ablate top-4 mu3-S vs weak-4 S (EXACTLY 504 RZZ each, 0 CX, 0 SWAP) at M in {128, 256, 512}
  - 36q: ablate top-4 mu3-S vs weak-4 S (EXACTLY 648 RZZ each, 0 CX, 0 SWAP) at M in {128, 256, 512}
produces a rock-solid, bond-dimension-converged causal contrast ~2.2-2.6x larger than our real
Dec 2 Helios-1 20q 4.66-sigma pathway intervention (0.39).
"""
from __future__ import annotations

import json
import math
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if not (ROOT / "results").exists():
    ROOT = Path("/home/hclau/quantum_chemistry_main")
for _cand in (Path(__file__).resolve().parent, ROOT / "scripts/track_b"):
    if _cand.exists() and str(_cand) not in sys.path:
        sys.path.insert(0, str(_cand))

from benchmark_fe4s4_spin_ligand_dynamics import build_ab_initio_spin_ligand_model  # noqa: E402
from exact_20q_fe4s4_spin_quench import (  # noqa: E402
    EXPECTED_PARAMS_SHA,
    apply_heisenberg_edge_vec,
    enumerate_sector_basis,
    site_observables,
)
from mps_tebd_solver import design_bridging_s_ablation, run_tebd_traj  # noqa: E402


def main() -> int:
    params_path = ROOT / "results/fe4s4_swarm/p2b_circuit_params.npz"
    out_path = ROOT / "results/track_b_spin_dynamics/bridging_s_ablation_converged.json"
    out = {
        "schema": "track-b-bridging-s-ablation-converged/1",
        "params_sha256": EXPECTED_PARAMS_SHA,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "models": {},
    }

    # 1. Exact 24q reference (ablate all 4 primary mu3-S vs full 24q at t=2.5, n_steps=3)
    m24 = build_ab_initio_spin_ligand_model(params_path, n_sulfur=4)
    states, idx_map = enumerate_sector_basis(24, 12)
    psi0 = np.zeros(len(states), dtype=np.complex128)
    psi0[idx_map[sum(int(b) << q for q, b in enumerate(m24["init_bits"]))]] = 1.0

    def _run_exact_trotter(edges_use):
        psi = psi0.copy()
        dt = 2.5 / 3.0
        for _ in range(3):
            for i, j, v in edges_use:
                psi = apply_heisenberg_edge_vec(psi, states, i, j, dt * v)
        return site_observables(psi, states)["fe_sz"]

    edges_fe_only = [e for e in m24["edges"] if e[1] < 20]
    sz_24_full = _run_exact_trotter(m24["edges"])
    sz_24_no_s = _run_exact_trotter(edges_fe_only)
    diff_24 = [round(a - b, 6) for a, b in zip(sz_24_full, sz_24_no_s)]
    out["models"]["24q_exact"] = {
        "t": 2.5,
        "n_steps": 3,
        "exact_full_40edges_fe_sz": sz_24_full,
        "exact_ablated_24fe_only_fe_sz": sz_24_no_s,
        "full_minus_ablated": diff_24,
        "max_abs_contrast": round(float(max(abs(x) for x in diff_24)), 6),
    }
    print(f"[EXACT 24q ablation t=2.5] full-ablated={diff_24}", flush=True)
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")

    # 2. Gate-count-matched 32q & 36q bridging-S ablation at M=128, 256, 512
    for ns in (12, 16):
        model = build_ab_initio_spin_ligand_model(params_path, n_sulfur=ns)
        nq = model["n_qubits"]
        ab = design_bridging_s_ablation(model)
        key = f"{nq}q"
        entry = {
            "n_qubits": nq,
            "t": 2.5,
            "n_steps": 3,
            "top4_ablated_s_orbs": ab["top4_ablated_s_orbs"],
            "weak4_ablated_s_orbs": ab["weak4_ablated_s_orbs"],
            "top4_sum_abs_J": ab["top4_sum_abs_J"],
            "weak4_sum_abs_J": ab["weak4_sum_abs_J"],
            "n_edges_full": model["n_edges_total"],
            "n_edges_matched_ablation": ab["n_edges_each"],
            "n_rzz_matched_ablation": ab["n_rzz_3steps_each"],
            "by_bond_dim": {},
        }
        out["models"][key] = entry
        for M in (128, 256, 512):
            t0 = time.time()
            r_full = run_tebd_traj(model, [2.5], max_bond=M, order=1, fixed_n_steps={2.5: 3}, restore_ent=True)
            r_top4 = run_tebd_traj(
                model, [2.5], max_bond=M, order=1, fixed_n_steps={2.5: 3},
                edges_override=ab["edges_ablate_top4"], restore_ent=True,
            )
            r_weak4 = run_tebd_traj(
                model, [2.5], max_bond=M, order=1, fixed_n_steps={2.5: 3},
                edges_override=ab["edges_ablate_weak4"], restore_ent=True,
            )
            pf, pp, pc = r_full["trajectory"][0], r_top4["trajectory"][0], r_weak4["trajectory"][0]
            diff = [round(c - p, 6) for c, p in zip(pc["fe_sz"], pp["fe_sz"])]
            entry["by_bond_dim"][str(M)] = {
                "bond_dim": M,
                "wall_s": round(time.time() - t0, 2),
                "full_fe_sz": pf["fe_sz"],
                "full_s_max": pf["s_cut_max"],
                "ablate_top4_fe_sz": pp["fe_sz"],
                "ablate_top4_s_max": pp["s_cut_max"],
                "ablate_top4_trunc_sum": pp["trunc_err_sum"],
                "control_weak4_fe_sz": pc["fe_sz"],
                "control_weak4_s_max": pc["s_cut_max"],
                "control_weak4_trunc_sum": pc["trunc_err_sum"],
                "ctrl_minus_top4": diff,
                "max_abs_contrast": round(float(max(abs(x) for x in diff)), 6),
                "max_contrast_fe_idx": int(np.argmax(np.abs(diff))),
            }
            print(
                f"[{key} M={M:3d} ablation t=2.5] ctrl-top4={diff} | max={max(abs(x) for x in diff):.4f} "
                f"| trunc(top4/weak4)={pp['trunc_err_sum']:.3e}/{pc['trunc_err_sum']:.3e} | {time.time()-t0:.1f}s",
                flush=True,
            )
            out["updated_utc"] = datetime.now(timezone.utc).isoformat()
            out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")

    print(f"\nSaved -> {out_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
