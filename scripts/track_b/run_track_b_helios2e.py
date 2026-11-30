"""Track B (Stage 2): 20-Qubit [4Fe-4S] All-to-All Real-Time Spin Quench on Quantinuum Helios-2E.

Strictly emulator-only (`Helios-2SC` + `Helios-2E`, `0` real QPU HQC).
Compiles exact Heisenberg interaction gates exp(-i * theta * S_i . S_j) directly to 3 native
ZZPhase gates on Quantinuum's all-to-all QCCD architecture (ZERO SWAP routing overhead!):
  exp(-i * theta * (X_i X_j + Y_i Y_j + Z_i Z_j) / 4)
    = (H x H) ZZPhase(a) (H x H) @ (Sdg H x Sdg H) ZZPhase(a) (H S x H S) @ ZZPhase(a)
  where pytket ZZPhase(a) = exp(-i * pi/2 * a * Z_i Z_j), so a = theta / (2 * pi).

Runs a 4-point real-time trajectory t in {0.8, 1.6, 2.5, 4.0} with 200 shots each under
Quantinuum `QSystemErrorModel` (Helios-2E) and verifies:
  1. Exact 2-qubit unitary identity check for the 3-ZZPhase Heisenberg block (< 1e-15).
  2. Exact total-Sz (N_up = 10) symmetry survival under realistic trapped-ion noise.
  3. Noisy Helios-2E <Sz_Fe_k(t)> and inter-Fe <Sz_A(t) Sz_B(t)> vs exact & Trotter curves.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from pytket import Circuit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/fe2s2_swarm"))
sys.path.insert(0, str(ROOT / "scripts/track_b"))

from exact_20q_fe4s4_spin_quench import (  # noqa: E402
    build_ab_initio_20q_heisenberg,
    build_heisenberg_sparse,
    enumerate_sector_basis,
    simulate_trotter_compressed,
    site_observables,
)
from helios2e_runner import (  # noqa: E402
    parse_qir_labeled_results,
    pytket_to_clean_qir_bitcode,
    run_helios2e_job,
    run_helios2sc_syntax_check,
)

DEFAULT_PROJECT = "qchem-track-b-spin-dynamics"


def add_heisenberg_3zz(circ: Circuit, q0: int, q1: int, theta: float) -> None:
    """Exact exp(-i * theta * S_q0 . S_q1) using ONLY 3 native ZZPhase gates (zero SWAPs!)."""
    if abs(theta) < 1e-12:
        return
    a = float(theta / (2.0 * math.pi))
    # Z Z term
    circ.ZZPhase(a, q0, q1)
    # X X term
    circ.H(q0).H(q1)
    circ.ZZPhase(a, q0, q1)
    circ.H(q0).H(q1)
    # Y Y term
    circ.Sdg(q0).Sdg(q1).H(q0).H(q1)
    circ.ZZPhase(a, q0, q1)
    circ.H(q0).H(q1).S(q0).S(q1)


def verify_heisenberg_3zz_identity() -> float:
    """Exact 2-qubit unitary check that add_heisenberg_3zz == exp(-i * theta * S0 . S1) up to global phase."""
    theta = 0.731
    c = Circuit(2)
    add_heisenberg_3zz(c, 0, 1, theta)
    U_circ = c.get_unitary()
    # Exact S0 . S1 = (XX + YY + ZZ)/4
    X = np.array([[0, 1], [1, 0]], complex)
    Y = np.array([[0, -1j], [1j, 0]], complex)
    Z = np.array([[1, 0], [0, -1]], complex)
    H = 0.25 * (np.kron(X, X) + np.kron(Y, Y) + np.kron(Z, Z))
    from scipy.linalg import expm

    U_exact = expm(-1j * theta * H)
    # Global phase alignment
    ph = np.vdot(U_exact, U_circ) / abs(np.vdot(U_exact, U_circ))
    err = float(np.max(np.abs(U_circ - ph * U_exact)))
    assert err < 1e-14, f"Heisenberg 3-ZZ identity failed: {err}"
    return err


def build_quench_trotter_circuit(
    init_bits: list[int],
    edges: list[tuple[int, int, float]],
    t: float,
    n_steps: int,
    order: int = 1,
) -> Circuit:
    """Build 20-qubit all-to-all Trotter circuit for exp(-i H t)|init_bits>."""
    c = Circuit(20, 20)
    for q, b in enumerate(init_bits):
        if int(b) == 1:
            c.X(q)
    if t > 0.0 and n_steps > 0:
        dt = t / n_steps
        for _ in range(n_steps):
            if order == 1:
                for i, j, jij in edges:
                    add_heisenberg_3zz(c, i, j, dt * jij)
            else:
                for i, j, jij in edges:
                    add_heisenberg_3zz(c, i, j, 0.5 * dt * jij)
                for i, j, jij in reversed(edges):
                    add_heisenberg_3zz(c, i, j, 0.5 * dt * jij)
    c.measure_all()
    return c


def analyze_20q_shots(shots: np.ndarray) -> dict:
    """Compute Sz=0 sector survival, <Sz_Fe_k> with SE, and <Sz_A Sz_B> (raw & Sz-postselected)."""
    n_tot = len(shots)
    pop_tot = shots.sum(axis=1)
    in_sec = (pop_tot == 10)
    surv = float(np.mean(in_sec))

    def _stats(arr: np.ndarray) -> dict:
        if len(arr) == 0:
            return dict(n=0, fe_sz=[0.0] * 4, fe_sz_se=[0.0] * 4, fe_sz_corr=[[0.0] * 4 for _ in range(4)])
        sz_fe = np.zeros((len(arr), 4), dtype=float)
        for k in range(4):
            sz_fe[:, k] = arr[:, 5 * k : 5 * k + 5].sum(axis=1) - 2.5
        mean_sz = sz_fe.mean(axis=0)
        se_sz = sz_fe.std(axis=0, ddof=1) / math.sqrt(len(arr)) if len(arr) > 1 else np.zeros(4)
        corr = (sz_fe.T @ sz_fe) / len(arr)
        return dict(
            n=int(len(arr)),
            fe_sz=[round(float(x), 5) for x in mean_sz],
            fe_sz_se=[round(float(x), 5) for x in se_sz],
            fe_sz_corr=[[round(float(v), 5) for v in row] for row in corr],
        )

    return dict(
        total_shots=int(n_tot),
        sz0_survival_frac=round(surv, 5),
        raw=_stats(shots),
        postselected_sz0=_stats(shots[in_sec]),
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", type=int, default=200)
    ap.add_argument("--chi", type=int, default=256)
    ap.add_argument("--max-cost", type=float, default=160.0)
    ap.add_argument("--project", default=DEFAULT_PROJECT)
    ap.add_argument("--dry-run", action="store_true", help="Syntax check only (0 HQC)")
    args = ap.parse_args()

    err_id = verify_heisenberg_3zz_identity()
    print(f"[Self-Test] 3-ZZPhase Heisenberg unitary identity PASS (err={err_id:.2e})", flush=True)

    out_dir = ROOT / "results/track_b_spin_dynamics"
    ref = json.loads((out_dir / "exact_20q_quench_reference.json").read_text(encoding="utf-8"))
    init_bits = ref["quench_init_bits"]
    edges = [(int(i), int(j), float(v)) for i, j, v in ref["compressed_24_edges"]]

    # Exact 1st-order Trotter reference for each chosen time point (ultra-shallow: 72 ZZPhase/step!)
    # Schedule: (t, n_steps, order) -> keeps 2Q gates in 72..288 (ideal Helios fidelity window!)
    schedule = [
        (0.8, 1, 1),   # 72 ZZPhase
        (1.6, 2, 1),   # 144 ZZPhase
        (2.5, 3, 1),   # 216 ZZPhase
        (4.0, 4, 1),   # 288 ZZPhase
    ]

    states, idx_map = enumerate_sector_basis(20, 10)
    init_int = sum(int(b) << q for q, b in enumerate(init_bits))
    psi0 = np.zeros(len(states), dtype=np.complex128)
    psi0[idx_map[init_int]] = 1.0

    # Compute exact statevector of our 1st-order circuits to compare directly against noisy Helios-2E!
    from exact_20q_fe4s4_spin_quench import apply_heisenberg_edge_vec

    import qnexus as qnx

    project = qnx.projects.get_or_create(name=args.project)
    qnx.context.set_active_project(project)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    results = dict(
        schema="track-b-fe4s4-20q-helios2e/1",
        timestamp_utc=datetime.now(timezone.utc).isoformat(),
        device="Helios-2E",
        real_qpu_submissions=0,
        error_model="QSystemErrorModel(alpha)",
        chi=args.chi,
        shots_per_point=args.shots,
        heisenberg_3zz_unitary_err=err_id,
        points=[],
    )

    total_hqc = 0.0
    for t_val, n_st, ord_tr in schedule:
        print(f"\n=== Track B Point: t={t_val:.1f} (n_steps={n_st}, order={ord_tr}) ===", flush=True)
        # Exact ideal circuit expectation
        psi_c = psi0.copy()
        dt = t_val / n_st
        for _ in range(n_st):
            for i, j, jij in edges:
                psi_c = apply_heisenberg_edge_vec(psi_c, states, i, j, dt * jij)
        obs_ideal = site_observables(psi_c, states)

        circ = build_quench_trotter_circuit(init_bits, edges, t_val, n_st, order=ord_tr)
        qir_bc, _, qstats = pytket_to_clean_qir_bitcode(circ, name=f"track_b_t{t_val:.1f}")
        print(
            f"  Compiled: nq={qstats['n_qubits']} 2q={qstats['n_2qb_gates']} "
            f"(rzz={qstats['n_rzz']}, cx={qstats['n_cx']}) depth2q={qstats['depth_2qb']}",
            flush=True,
        )
        qir_ref = qnx.qir.upload(qir=qir_bc, name=f"track_b_20q_t{t_val:.1f}_{ts}", project=project)
        sc = run_helios2sc_syntax_check(qir_ref, n_qubits=20, project=project, name=f"track_b_sc_t{t_val:.1f}_{ts}")
        print(f"  [Helios-2SC] status={sc['status']} cost10={sc['cost_10_shots']}", flush=True)
        assert "COMPLETED" in str(sc["status"]), f"Helios-2SC failed at t={t_val}: {sc}"

        pt_rec = dict(
            t=t_val,
            n_steps=n_st,
            trotter_order=ord_tr,
            qir_stats=qstats,
            helios2sc=sc,
            ideal_circuit_obs=obs_ideal,
        )

        if not args.dry_run:
            shots_arr, meta = run_helios2e_job(
                qir_ref,
                n_qubits=20,
                n_shots=args.shots,
                max_cost=args.max_cost,
                project=project,
                name=f"track_b_20q_noisy_t{t_val:.1f}_{ts}",
                chi=args.chi,
                precision=64,
                noisy=True,
            )
            npz_path = out_dir / f"helios2e_noisy_t{str(t_val).replace('.', 'p')}_{ts}.npz"
            np.savez_compressed(npz_path, shots=shots_arr)
            meas = analyze_20q_shots(shots_arr)
            mae_raw = float(np.mean(np.abs(np.array(meas["raw"]["fe_sz"]) - np.array(obs_ideal["fe_sz"]))))
            mae_ps = float(np.mean(np.abs(np.array(meas["postselected_sz0"]["fe_sz"]) - np.array(obs_ideal["fe_sz"]))))
            total_hqc += float(meta["cost_hqc"] or 0.0)
            pt_rec["helios2e_noisy"] = dict(
                job_id=meta["job_id"],
                status=meta["status"],
                cost_hqc=meta["cost_hqc"],
                wall_s=meta["wall_s"],
                raw_shots_npz=str(npz_path),
                measured=meas,
                mae_fe_sz_raw_vs_ideal=round(mae_raw, 5),
                mae_fe_sz_postselected_vs_ideal=round(mae_ps, 5),
            )
            print(
                f"  [Helios-2E NOISY t={t_val:.1f}] Sz=0 survival={meas['sz0_survival_frac']*100:.1f}% | "
                f"Fe_Sz(ps)={meas['postselected_sz0']['fe_sz']} vs ideal={obs_ideal['fe_sz']} | "
                f"MAE_ps={mae_ps:.4f} | cost={meta['cost_hqc']} HQC",
                flush=True,
            )
        results["points"].append(pt_rec)

    results["total_emulator_hqc"] = round(total_hqc, 3)
    out_json = out_dir / "track_b_helios2e_noisy_results.json"
    out_json.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(f"\n[Track B Stage 2 DONE] total_emulator_hqc={total_hqc:.2f} (0 real QPU) -> {out_json}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
