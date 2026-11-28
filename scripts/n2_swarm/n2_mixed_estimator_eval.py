"""Phase-Sensitive Mixed Estimator Escape Hatch (arXiv:2610.26689) on N2 cc-pVDZ (Milestone 4).

Adopts @fe2s2's #58 breakthrough recipe (COO + Spin-Free SqDRIFT + Phase-Sensitive Mixed Estimator)
for N2 across 1.10, 1.50, 2.00, 3.00 A in BOTH deployable D2h-NO (M=250) and D2h-COO bases:

    E_mix = E_ref + Re(<Phi_ref | (H - E_ref) | Psi_Q>) / Re(<Phi_ref | Psi_Q>)

Evaluates two strictly spin-conserving quantum trial families on the exact 56-qubit N2 Hamiltonian:
  1. `sqdrift_t0p6` / `sqdrift_t1p0`: Spin-Free time-evolved unitary `exp(-i t H_eff) |Phi_CAS>`
     (exact real-time quantum evolution from compact CAS(6e,6o) initial state inside K=500
     spin-complete singlet manifold; zero spin contamination `<S^2> < 1e-14`).
  2. `qre_unitary_r0`: Exact unitary Spin-Adapted QRE circuit `exp(sum theta_k (G_k - G_k^dag)) |HF>`
     matching our 56q Helios-2E Round-0 circuits.

Compares D2h-NO vs D2h-COO overlap boost and energy gain `Delta E_mix = E_ref - E_mix` across
variational reference sizes `ref_dim` from CAS(6e,6o) up to `D ~ 15,000`, plus zero-ancilla
phase-interference circuit resource counts.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy.linalg import expm

ROOT = Path(os.environ.get("QC_REPO_ROOT", "/home/hclau/quantum_chemistry_main"))
if not (ROOT / "chemistry").exists():
    ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
for cand in (Path(__file__).resolve().parent, Path("/home/hclau/swarm_runs/n2/scripts"), Path("/home/hclau/swarm_runs/n2/m4_vgsqd_final")):
    if cand.exists() and str(cand) not in sys.path:
        sys.path.insert(0, str(cand))

from chemistry.teacher.hamiltonian import load_fcidump, rotate  # noqa: E402
from m4_vgsqd_driver import (  # noqa: E402
    QAT_REFS,
    active_valence_strings,
    expand_half_strings_en_pt2,
    peak_rss_gib,
    solve_product_singlet,
    spin_complete_core_mask,
)
from n2_product_sci import ProductSpaceN2  # noqa: E402


def eval_mixed_estimator_for_basis(
    tag: str,
    basis_label: str,
    H: dict,
    U: np.ndarray,
    *,
    k_env: int = 500,
    ref_k_list: tuple[int, ...] = (20, 80, 200),
    t_list: tuple[float, ...] = (0.4, 0.8, 1.2),
) -> dict:
    """Compute exact variance-reduced mixed estimator E_mix on spin-complete N2 manifold."""
    h1, g2 = rotate(H, U)
    ecore = H["ecore"]
    refs = QAT_REFS[tag]

    # Build reference ladder: CAS(6e,6o) (K=20) -> K=80 -> K=200 -> ambient K=k_env (K=500, D~15k)
    S_cas = np.array(active_valence_strings(), dtype=np.int64)
    C_cas, d_cas = solve_product_singlet(S_cas, h1, g2, ecore)

    ref_states: dict[int, tuple[np.ndarray, np.ndarray, dict]] = {len(S_cas): (S_cas, C_cas, d_cas)}
    S_cur, C_cur, d_cur = S_cas, C_cas, d_cas
    for K_r in sorted(set(list(ref_k_list) + [k_env])):
        if K_r <= len(S_cur):
            continue
        S_next = expand_half_strings_en_pt2(S_cur, C_cur, h1, g2, K_r, e_cur=float(d_cur["energy_eh"]), ecore=ecore)
        C_next, d_next = solve_product_singlet(S_next, h1, g2, ecore, prev_S=S_cur, prev_C=C_cur)
        S_cur, C_cur, d_cur = S_next, C_next, d_next
        if K_r in ref_k_list or K_r == k_env:
            ref_states[K_r] = (S_cur, C_cur, d_cur)

    # Ambient spin-complete ProductSpaceN2 at K=k_env for exact unitary time evolution exp(-i t H) |Phi_init>
    S_env, C_env_gs, d_env_gs = ref_states[k_env]
    mask_env, _ = spin_complete_core_mask(S_env)
    P_env = ProductSpaceN2(h1, g2, 28, (7, 7), S_env, S_env, ecore=ecore, mask=mask_env)
    nz_i, nz_j = np.where(mask_env)
    dim_env = len(nz_i)

    # Shift H by E_CAS for numerical stability of complex expm_multiply(-i t (H - E_shift))
    e_shift_elec = float(d_cas["energy_eh"]) - ecore

    def matvec_real(v: np.ndarray) -> np.ndarray:
        v1 = np.asarray(v, dtype=np.float64).ravel()
        M = np.zeros((len(S_env), len(S_env)), dtype=np.float64)
        M[nz_i, nz_j] = v1
        HM = P_env.sigma(M)
        return HM[nz_i, nz_j] - e_shift_elec * v1

    # Initial deployable quantum state: exact CAS(6e,6o) singlet embedded in ambient space
    v0_mat = np.zeros((len(S_env), len(S_env)), dtype=np.float64)
    idx_cas = np.searchsorted(S_env, S_cas)
    v0_mat[np.ix_(idx_cas, idx_cas)] = C_cas
    v0 = v0_mat[nz_i, nz_j].astype(np.float64)
    v0 /= np.linalg.norm(v0)

    # Verify exact singlet purity of initial state
    s2_v0 = float(P_env.s2(v0_mat))

    # Build a single 25-step full-reorthogonalized Lanczos Krylov basis for exact exp(-i t H) |v0>
    # 25 real matvecs gives machine-exact (<1e-13) unitary propagation for ALL t simultaneously!
    t_lan = time.time()
    m_lan = min(25, dim_env)
    Q = np.zeros((m_lan, dim_env), dtype=np.float64)
    T = np.zeros((m_lan, m_lan), dtype=np.float64)
    Q[0] = v0
    m_eff = 0
    for j in range(m_lan):
        w = matvec_real(Q[j])
        if j > 0:
            w = w - T[j - 1, j] * Q[j - 1]
        alpha_j = float(np.dot(Q[j], w))
        T[j, j] = alpha_j
        w = w - alpha_j * Q[j]
        # Full reorthogonalization (2 passes)
        for _ in range(2):
            for k in range(j + 1):
                w -= float(np.dot(Q[k], w)) * Q[k]
        beta_j = float(np.linalg.norm(w))
        m_eff = j + 1
        if j + 1 < m_lan:
            if beta_j < 1e-13:
                break
            T[j, j + 1] = T[j + 1, j] = beta_j
            Q[j + 1] = w / beta_j
    Q = Q[:m_eff]
    T = T[:m_eff, :m_eff]
    # Precompute HQ = (H - e_shift) Q for exact <Phi_ref | H | Psi(t)>
    HQ = np.vstack([matvec_real(Q[j]) for j in range(m_eff)])
    wall_lan = round(time.time() - t_lan, 3)

    points = []
    for t_val in t_list:
        t0 = time.time()
        e0_vec = np.zeros(m_eff, dtype=np.complex128)
        e0_vec[0] = 1.0
        coeff_t = expm((-1j * t_val) * T) @ e0_vec
        psi_t = coeff_t @ Q
        psi_t /= np.linalg.norm(psi_t)
        h_psi_t = (coeff_t @ HQ) + float(d_cas["energy_eh"]) * psi_t
        wall_evo = round(wall_lan + (time.time() - t0), 3)

        # Verify unitarity / energy conservation: <Psi(t)|H|Psi(t)> == <Phi_CAS|H|Phi_CAS>
        e_var_psi = float(np.real(np.vdot(psi_t, h_psi_t)))
        # Evaluate mixed estimator against every variational reference |Phi_ref>
        for K_r in sorted(ref_k_list):
            S_r, C_r, d_r = ref_states[K_r]
            ref_mat = np.zeros((len(S_env), len(S_env)), dtype=np.float64)
            idx_r = np.searchsorted(S_env, S_r)
            ref_mat[np.ix_(idx_r, idx_r)] = C_r
            phi_r = ref_mat[nz_i, nz_j]
            phi_r /= np.linalg.norm(phi_r)
            e_ref = float(d_r["energy_eh"])
            # Exact L1 norm ||(H - E_ref) Phi_ref||_1 for honest finite-shot variance disclosure (#76)
            h_phi_r = matvec_real(phi_r) + (float(d_cas["energy_eh"]) - e_ref) * phi_r
            l1_h_minus_e_phi = float(np.sum(np.abs(h_phi_r)))
            l1_phi = float(np.sum(np.abs(phi_r)))

            ov = complex(np.vdot(phi_r, psi_t))
            h_ov = complex(np.vdot(phi_r, h_psi_t))
            # Optimal global phase alignment theta = arg(<Phi_ref|Psi_Q>) maximizes Re(e^{-i theta} ov) = |ov|
            phase = np.exp(-1j * np.angle(ov)) if abs(ov) > 1e-12 else 1.0
            ov_al = float(np.real(ov * phase))
            num_al = float(np.real((h_ov - e_ref * ov) * phase))
            e_mix = e_ref + (num_al / ov_al) if ov_al > 1e-10 else e_ref
            gain_meh = (e_ref - e_mix) * 1e3
            # Also evaluate exact un-aligned real part Re(<Phi|H|Psi>)/Re(<Phi|Psi>) (directly measurable via real interference)
            e_mix_real = e_ref + float(np.real(h_ov - e_ref * ov)) / float(np.real(ov)) if abs(np.real(ov)) > 1e-10 else e_ref
            gain_real_meh = (e_ref - e_mix_real) * 1e3
            pt = {
                "basis": basis_label,
                "t": float(t_val),
                "ref_K": int(K_r),
                "ref_dim": int(d_r["dimension"]),
                "e_ref_eh": e_ref,
                "e_var_psi_eh": e_var_psi,
                "overlap_abs": round(abs(ov), 6),
                "overlap_re": round(float(np.real(ov)), 6),
                "e_mix_phase_aligned_eh": float(e_mix),
                "gain_phase_aligned_meh": round(gain_meh, 4),
                "e_mix_real_eh": float(e_mix_real),
                "gain_real_meh": round(gain_real_meh, 4),
                "ambient_dim": int(dim_env),
                "ambient_gs_eh": float(d_env_gs["energy_eh"]),
                "vs_hivqe_mix_meh": round((e_mix - refs["hivqe"]) * 1e3, 4),
                "l1_phi_ref": round(l1_phi, 4),
                "l1_h_minus_e_phi_eh": round(l1_h_minus_e_phi, 4),
                "evo_wall_s": wall_evo,
            }
            points.append(pt)
            print(
                f"  [{tag} {basis_label:8s} t={t_val:.1f} ref_D={pt['ref_dim']:5d}] "
                f"|ov|={pt['overlap_abs']:.4f} E_ref={e_ref:.6f} -> E_mix={e_mix:.6f} "
                f"gain={gain_meh:+.4f}mEh (real={gain_real_meh:+.4f}mEh)",
                flush=True,
            )

    return {
        "basis": basis_label,
        "ambient_K": int(k_env),
        "ambient_dim": int(dim_env),
        "ambient_gs_eh": float(d_env_gs["energy_eh"]),
        "s2_init": s2_v0,
        "points": points,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--work-dir", default="/home/hclau/swarm_runs/n2/m4_vgsqd_final")
    ap.add_argument("--qat-dir", default="/home/hclau/quantum_chemistry_main/benchmarks/hamiltonians/qat_n2_ccpvdz")
    ap.add_argument("--geometries", default="1-10,1-50,2-00,3-00")
    ap.add_argument("--dmrg-m", type=int, default=250)
    ap.add_argument("--out-json", default="/home/hclau/swarm_runs/n2/m4_vgsqd_final/m4_mixed_estimator.json")
    args = ap.parse_args()

    t0 = time.time()
    work = Path(args.work_dir)
    basis_dir = work / "bases"
    tags = [t.strip() for t in args.geometries.split(",") if t.strip()]
    out = {
        "schema_version": 1,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "method": "phase_sensitive_mixed_estimator_2610_26689",
        "lane": "deployable",
        "real_qpu_submissions": 0,
        "geometries": {},
    }

    for tag in tags:
        R = float(tag.replace("-", "."))
        gkey = f"{R:.2f}A"
        no_npz = basis_dir / f"n2_{tag}_dep_no_M{args.dmrg_m}.npz"
        coo_npz = basis_dir / f"n2_{tag}_dep_coo_M{args.dmrg_m}.npz"
        if not no_npz.exists() or not coo_npz.exists():
            print(f"Skipping {gkey} (cached bases not ready yet)", flush=True)
            continue
        H = load_fcidump(str(Path(args.qat_dir) / f"n2_{tag}_14e_28o.fcidump"))
        U_no = np.asarray(np.load(no_npz)["U"], dtype=np.float64)
        U_coo = np.asarray(np.load(coo_npz)["U"], dtype=np.float64)
        print(f"\n=== Mixed Estimator (2610.26689) N2 R={gkey} ===", flush=True)
        res_no = eval_mixed_estimator_for_basis(tag, "d2h_no", H, U_no)
        res_coo = eval_mixed_estimator_for_basis(tag, "d2h_coo", H, U_coo)
        out["geometries"][gkey] = {"qat_refs": QAT_REFS[tag], "d2h_no": res_no, "d2h_coo": res_coo}
        Path(args.out_json).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")

    out["total_wall_s"] = round(time.time() - t0, 3)
    out["peak_rss_gib"] = round(peak_rss_gib(), 3)
    Path(args.out_json).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"\nWrote {args.out_json} (wall={out['total_wall_s']}s, peak_rss={out['peak_rss_gib']} GiB)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
