"""Milestone 4: Spin-Adapted QRE (arXiv:2611.12672 + 2611.18071 + Arm A) on 2Fe-2S.

Implements:
  1. Deployable spin-free all-to-all quantum circuit families for Helios-2E (40 qubits):
     - ucj_L2, ucj_L3: >=2-layer spin-free all-to-all UCJ (NOT dequantized 1-layer LUCJ)
     - sqdrift_t0p8, sqdrift_t1p6: Spin-Adapted SqDRIFT randomized time evolution (2611.18071)
       using exact spin-free generators (adjacent Givens E^+_{pq} + all-to-all N_{pq} RZZ).
     - control_lucj_L1: 1-layer dequantized LUCJ baseline (2607.21337, Arm D1 control ONLY).
  2. Lightweight particle-number + frozen-core parity error detection for Helios-2E QSystemErrorModel.
  3. Exact spin-completion (2611.18071) guaranteeing <S^2> < 1e-12 and physical residual < 1e-7.
  4. Strictly matched 4-Arm (A, B, C, D) QRE attribution experiment across 5 seeds measuring:
       X_Q(D) = E_ArmA(D) - E_ArmC(D)  (positive => Spin-Adapted QRE beats classical Arm A).

Zero oracle leakage: every circuit parameter and core is derived solely from the pinned Hamiltonian.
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
from chemistry.spinsafe.expansion import FullSpace, grow, score_outside
from chemistry.spinsafe.solver import solve
from chemistry.spinsafe.workflow import gate, write_json
from chemistry.teacher.basis import basis_identity
from chemistry.teacher.hamiltonian import load_fcidump, rotate
from chemistry.teacher.package import sha256_file
try:
    from scripts.fe2s2_swarm.calib_40q_fast import (
        _apply_sparse_ucj_ffsim,
        _build_hamiltonian_seeded_layers,
        _build_sparse_ucj_qiskit,
        _givens_matrix,
    )
except ImportError:
    from calib_40q_fast import (
        _apply_sparse_ucj_ffsim,
        _build_hamiltonian_seeded_layers,
        _build_sparse_ucj_qiskit,
        _givens_matrix,
    )

E_EXACT_2FE2S = -116.60560912042881


def _build_spinfree_sqdrift_layers(h1: np.ndarray, eri: np.ndarray, active_orbs: list[int],
                                   n_occ_act: int, evo_time: float, n_steps: int = 24,
                                   seed: int = 101) -> list[dict]:
    """Build a Spin-Adapted SqDRIFT (arXiv:2611.18071) randomized product-formula circuit.

    Decomposes the active-space spin-free Hamiltonian into two exact [H_l, S^2]=0 families:
      - Adjacent spin-free hopping E^+_{p,p+1} = sum_s (a^+_{ps} a_{p+1,s} + h.c.)
        weighted by |F_act[p, p+1]| + 0.5 * |K_act[p, p+1]|
      - All-to-all spin-free density-density N_{pq} = (n_{pa}+n_{pb})(n_{qa}+n_{qb})
        weighted by |J_act[p, q]| + |K_act[p, q]|
    Randomly samples `n_steps` blocks with probability proportional to |lambda_l| (qDRIFT rule)
    and groups them into alternating Givens + all-to-all diagonal-Coulomb layers so the exact
    same operator runs cleanly in both ffsim AND Helios-2E QIR (native RZZ)!
    """
    rng = np.random.default_rng(seed)
    n_act = len(active_orbs)
    h_act = h1[np.ix_(active_orbs, active_orbs)]
    g_act = eri[np.ix_(active_orbs, active_orbs, active_orbs, active_orbs)]
    K_mat = np.einsum("pqqp->pq", g_act)
    J_mat = np.einsum("ppqq->pq", g_act)
    F_act = h_act + np.einsum("pqrr->pq", 2.0 * g_act[:, :, :n_occ_act, :n_occ_act]) - np.einsum(
        "prrq->pq", g_act[:, :n_occ_act, :n_occ_act, :]
    )

    # Candidate spin-free hopping terms (adjacent bonds p, p+1)
    hop_terms = []
    for p in range(n_act - 1):
        w = abs(float(F_act[p, p + 1])) + 0.35 * abs(float(K_mat[p, p + 1])) + 0.05
        sgn = 1.0 if float(F_act[p, p + 1]) >= 0 else -1.0
        hop_terms.append((p, p + 1, w, sgn))
    hop_w = np.array([t[2] for t in hop_terms], dtype=np.float64)
    hop_probs = hop_w / hop_w.sum()

    # Candidate all-to-all SPIN-FREE diagonal Coulomb terms N_p N_q = (n_{pa}+n_{pb})(n_{qa}+n_{qb})
    # Exact [N_p N_q, S^2] == 0 because J_aa[p,q] == J_ab[p,q] for p < q!
    dc_terms = []
    for p in range(n_act):
        dc_terms.append(("onsite", p, p, abs(float(g_act[p, p, p, p])), 1.0))
        for q in range(p + 1, n_act):
            w_pq = abs(float(K_mat[p, q])) + 0.25 * abs(float(J_mat[p, q]))
            sgn = 1.0 if float(K_mat[p, q]) >= 0 else -1.0
            dc_terms.append(("pair", p, q, w_pq, sgn))
    dc_w = np.array([t[3] for t in dc_terms], dtype=np.float64)
    dc_probs = dc_w / dc_w.sum()

    # Group into 3 Trotter/qDRIFT macro-layers with Fermi-propagating brickwork sweeps
    # so electrons actually cross the Fermi boundary (n_occ_act-1, n_occ_act) and spread
    # across all 10 Fe-3d orbitals via randomized Hamiltonian-weighted time evolution!
    n_macro = 3
    dcs_per_macro = max(8, n_steps // n_macro)
    lam_hop = float(hop_w.sum())
    lam_dc = float(dc_w.sum())
    tau_hop = float(np.clip(0.55 * evo_time * lam_hop / max(n_macro * 5, 1), 0.25, 0.72))
    tau_dc = float(np.clip(0.85 * evo_time * lam_dc / max(n_macro * dcs_per_macro, 1), 0.25, 1.35))

    # Build Fermi-outward propagation order: (4,5), (3,4), (5,6), (2,3), (6,7), (1,2), (7,8), (0,1), (8,9)
    fermi_order = sorted(range(n_act - 1), key=lambda p: abs(p + 0.5 - n_occ_act))

    layers = []
    for m_idx in range(n_macro):
        # Mix deterministic Fermi-outward cascade (weighted by Hamiltonian F_act/K_mat)
        # with qDRIFT-sampled extra hopping steps so multi-excitation paths open cleanly!
        givens = []
        cascade_len = min(len(fermi_order), 5 + 2 * m_idx)
        for p in fermi_order[:cascade_len]:
            _, _, w_p, sgn = hop_terms[p]
            # Scale angle by sqrt(weight/mean_weight) with qDRIFT jitter
            rel = np.sqrt(w_p / max(float(np.mean(hop_w)), 1e-6))
            jitter = float(rng.uniform(0.7, 1.3))
            ang = float(np.clip(tau_hop * rel * jitter, 0.18, 0.85))
            givens.append((p, p + 1, float(sgn * ang)))

        dc_idx = rng.choice(len(dc_terms), size=dcs_per_macro, p=dc_probs)
        aa_accum: dict[tuple[int, int], float] = {}
        ab_accum: dict[tuple[int, int], float] = {}
        for idx in dc_idx:
            kind, p, q, _, sgn = dc_terms[int(idx)]
            val = float(sgn * tau_dc)
            if kind == "onsite":
                ab_accum[(p, p)] = ab_accum.get((p, p), 0.0) + val
            else:
                aa_accum[(p, q)] = aa_accum.get((p, q), 0.0) + val
                ab_accum[(p, q)] = ab_accum.get((p, q), 0.0) + val
        pairs_aa = [(p, q, J) for (p, q), J in sorted(aa_accum.items()) if abs(J) > 1e-8]
        pairs_ab = [(p, q, J) for (p, q), J in sorted(ab_accum.items()) if abs(J) > 1e-8]
        layers.append({"givens": givens, "pairs_aa": pairs_aa, "pairs_ab": pairs_ab, "undo_givens": False})
    return layers


def build_circuit_suite(H: dict, U: np.ndarray, active_orbs: list[int], out_dir: Path) -> dict:
    """Build the 40-qubit QRE circuit suite, simulate each exactly via ffsim, and export QASM2."""
    import ffsim
    from qiskit import qasm2

    out_dir.mkdir(parents=True, exist_ok=True)
    norb = int(H["norb"])
    nelec = tuple(int(x) for x in H["nelec"])
    h1, eri = rotate(H, U)
    n_act = len(active_orbs)
    n_core = active_orbs[0]
    nelec_act = (nelec[0] - n_core, nelec[1] - n_core)
    A_act, B_act = completion.full_strings(n_act, nelec_act)
    nA, nB = len(A_act), len(B_act)
    core_mask = int((1 << n_core) - 1)
    A_full = core_mask | (A_act << n_core)
    B_full = core_mask | (B_act << n_core)

    specs = {
        "ucj_L2": _build_hamiltonian_seeded_layers(
            h1, eri, active_orbs, nelec_act[0], n_reps=2, scale=2.4, max_pairs_aa=8, max_pairs_ab=14
        ),
        "ucj_L3": _build_hamiltonian_seeded_layers(
            h1, eri, active_orbs, nelec_act[0], n_reps=3, scale=2.1, max_pairs_aa=6, max_pairs_ab=12
        ),
        "sqdrift_t0p8": _build_spinfree_sqdrift_layers(
            h1, eri, active_orbs, nelec_act[0], evo_time=0.8, n_steps=24, seed=101
        ),
        "sqdrift_t1p6": _build_spinfree_sqdrift_layers(
            h1, eri, active_orbs, nelec_act[0], evo_time=1.6, n_steps=24, seed=202
        ),
        # Dequantized 1-layer LUCJ baseline (arXiv:2607.21337) -> Arm D1 control ONLY!
        "control_lucj_L1": _build_hamiltonian_seeded_layers(
            h1, eri, active_orbs, nelec_act[0], n_reps=1, scale=2.4, max_pairs_aa=8, max_pairs_ab=14
        ),
    }

    suite_info = {}
    for name, layers in specs.items():
        tqc, _ = _build_sparse_ucj_qiskit(norb, nelec, active_orbs, layers)
        qasm_path = out_dir / f"{name}.qasm"
        qasm_path.write_text(qasm2.dumps(tqc), encoding="utf-8")

        v_act = ffsim.hartree_fock_state(n_act, nelec_act)
        v_act = _apply_sparse_ucj_ffsim(v_act, n_act, nelec_act, layers)
        probs = (v_act.real ** 2 + v_act.imag ** 2)
        probs /= probs.sum()
        np.savez_compressed(
            out_dir / f"{name}_exact_probs.npz",
            probs=probs.reshape(nA, nB),
            A_full=A_full,
            B_full=B_full,
        )
        ops = {str(k): int(v) for k, v in tqc.count_ops().items()}
        nz = probs[probs > 1e-30]
        suite_info[name] = {
            "qasm_path": str(qasm_path),
            "qasm_sha256": sha256_file(qasm_path),
            "ops": ops,
            "n_2qb": int(ops.get("rzz", 0) + ops.get("cx", 0)),
            "depth": int(tqc.depth()),
            "entropy_nats": float(-np.sum(nz * np.log(nz))),
            "support_gt_1e4": int(np.sum(probs > 1e-4)),
            "support_gt_1e5": int(np.sum(probs > 1e-5)),
        }
        print(
            f"  [suite] {name:16s} 2q={suite_info[name]['n_2qb']:4d} "
            f"depth={suite_info[name]['depth']:3d} H={suite_info[name]['entropy_nats']:.2f} "
            f"supp(>1e-4)={suite_info[name]['support_gt_1e4']}",
            flush=True,
        )
    return suite_info


def filter_shots_with_error_detection(
    shots: np.ndarray, norb: int, nelec: tuple[int, int], frozen_core_orbs: int = 0
) -> tuple[np.ndarray, np.ndarray, dict]:
    """Lightweight particle-number + frozen-core parity error detection (zero extra ancillas)."""
    n_raw = len(shots)
    na = shots[:, :norb].sum(axis=1)
    nb = shots[:, norb : 2 * norb].sum(axis=1)
    sector_ok = (na == nelec[0]) & (nb == nelec[1])
    if frozen_core_orbs > 0:
        core_a_ok = shots[:, :frozen_core_orbs].sum(axis=1) == frozen_core_orbs
        core_b_ok = shots[:, norb : norb + frozen_core_orbs].sum(axis=1) == frozen_core_orbs
        keep = sector_ok & core_a_ok & core_b_ok
    else:
        keep = sector_ok
    kept = shots[keep]
    bits = np.int64(1) << np.arange(norb, dtype=np.int64)
    alpha = kept[:, :norb].astype(np.int64) @ bits
    beta = kept[:, norb : 2 * norb].astype(np.int64) @ bits
    stats = {
        "raw_shots": int(n_raw),
        "sector_valid_shots": int(sector_ok.sum()),
        "error_detected_valid_shots": int(keep.sum()),
        "survival_rate": float(keep.sum() / max(n_raw, 1)),
        "unique_valid_dets": int(len(set(zip(alpha.tolist(), beta.tolist())))),
    }
    return alpha, beta, stats


def _qre_select_from_pool(
    fs: FullSpace,
    core_mask: np.ndarray,
    core_x_full: np.ndarray,
    core_e: float,
    extra_alpha: np.ndarray,
    extra_beta: np.ndarray,
    target_dim: int,
    *,
    include_classical_en: bool = True,
    quantum_first_cap: int = 0,
) -> tuple[np.ndarray, dict]:
    """Spin-Adapted QRE (arXiv:2611.12672):
    Pools quantum-sampled spatial patterns with classical EN-PT2 residual candidates,
    scores all candidates on the physical Hamiltonian residual (and optionally seeds a
    bounded spin-complete quantum proposal tier before EN-PT2 scoring so higher-order
    multi-step excitations coupled through the quantum proposals enter the residual!).
    """
    pid, size, _ = fs.patterns()
    flat_core = core_mask.ravel()

    # Build spin-complete mask of quantum-sampled novel patterns
    if len(extra_alpha) > 0:
        q_raw = completion.mask_from_determinants(extra_alpha, extra_beta, fs.A, fs.B)
        q_closed, _ = completion.complete_mask(q_raw, fs.A, fs.B)
        q_novel_flat = q_closed.ravel() & (~flat_core)
    else:
        q_novel_flat = np.zeros_like(flat_core)

    # Exact EN-PT2 residual scores from core wavefunction
    idx_c = np.flatnonzero(flat_core)
    s_core, pt2_core = score_outside(fs, core_mask, core_x_full[idx_c], idx_c, core_e)

    if not include_classical_en:
        # Arm B (quantum-only): select ONLY from quantum-sampled novel patterns ranked by EN score
        # (with diagonal energy fallback for disconnected >2-excitation quantum patterns!)
        s_q = np.where(q_novel_flat, s_core + 1e-18 / np.maximum(fs.hdiag - (core_e - fs.ecore), 0.1), 0.0)
        new_mask, info = grow(fs, core_mask, s_q, target_dim)
        info["quantum_novel_dets_available"] = int(q_novel_flat.sum())
        return new_mask, info

    # Arm C (Spin-Adapted QRE hybrid):
    # Stage 1: Include top quantum-sampled novel patterns (up to quantum_first_cap) ranked by
    #   (EN score + diagonal proximity) into an intermediate augmented core C_aug, solve C_aug,
    #   and compute the NEW residual H|psi_aug> — this lets quantum multi-step excitations
    #   (triples/quadruples) unlock NEW 2-step excitation pathways that 1-step EN-PT2 from C0
    #   cannot see!
    # Stage 2: From C_aug (or from C0 if quantum_first_cap==0), fill remaining budget up to
    #   exact target_dim by physical Hamiltonian EN-PT2 scoring!
    if quantum_first_cap > 0 and np.any(q_novel_flat):
        q_budget = min(int(flat_core.sum()) + quantum_first_cap, target_dim)
        # Rank quantum novel patterns by EN score from core (breaking ties by diagonal energy)
        q_scores = np.where(
            q_novel_flat,
            s_core + 1e-16 / np.maximum(np.abs(fs.hdiag - (core_e - fs.ecore)), 0.05),
            0.0,
        )
        aug_mask, q_info = grow(fs, core_mask, q_scores, q_budget)
        # Solve augmented core to get updated multi-step wavefunction & residual!
        x_aug, op_aug, rec_aug = solve(
            fs.h1, fs.eri, fs.norb, fs.nelec, aug_mask, fs.ecore,
            spin_closed=True, penalty=0.05, x0_full=core_x_full, tol=1e-8, maxsub=30, keep=8,
            max_bytes=16 * 2**30,
        )
        idx_a = op_aug.idx
        del op_aug
        s_aug, _ = score_outside(fs, aug_mask, x_aug, idx_a, rec_aug["energy_eh"])
        if int(aug_mask.sum()) < target_dim:
            final_mask, f_info = grow(fs, aug_mask, s_aug, target_dim)
        else:
            final_mask, f_info = aug_mask, {"determinants_added": 0}
        return final_mask, {
            "quantum_novel_dets_available": int(q_novel_flat.sum()),
            "quantum_stage_added_dets": int(q_info["determinants_added"]),
            "aug_dim": int(aug_mask.sum()),
            "aug_energy_eh": float(rec_aug["energy_eh"]),
            "en_stage_added_dets": int(f_info["determinants_added"]),
        }
    else:
        new_mask, info = grow(fs, core_mask, s_core, target_dim)
        return new_mask, info


def run_4arm_attribution(
    H: dict,
    U: np.ndarray,
    suite_dir: Path,
    helios_shots_npz: Path | None,
    *,
    core_dim: int = 1000,
    budgets: list[int] = (10_000, 30_000),
    n_seeds: int = 5,
    shots_per_circuit: int = 250,
    active_orbs: list[int] = tuple(range(10, 20)),
    out_path: Path,
) -> dict:
    """Execute clean 4-arm (A, B, C, D1, D2) Spin-Adapted QRE attribution benchmark across 5 seeds."""
    t0 = time.time()
    norb = int(H["norb"])
    nelec = tuple(int(x) for x in H["nelec"])
    ecore = float(H["ecore"])
    bid = basis_identity(H["sha256"], U, norb, nelec)
    h1, eri = rotate(H, U)
    fs = FullSpace(h1, eri, norb, nelec, ecore)

    # Frozen deployable starting core C0 (purely Hamiltonian-driven from HF)
    core_mask = fs.hf_mask()
    if int(core_mask.sum()) < core_dim:
        from chemistry.spinsafe.expansion import expand

        c_steps, core_mask, core_x_full = expand(
            fs, core_mask, [core_dim], growth=2.0, penalty=0.05, tol=1e-8, max_bytes=16 * 2**30
        )
        core_rec = c_steps[-1]
    else:
        x_c, op_c, core_rec = solve(
            h1, eri, norb, nelec, core_mask, ecore, spin_closed=True, penalty=0.05, tol=1e-8, max_bytes=16 * 2**30
        )
        core_x_full = np.zeros(core_mask.size)
        core_x_full[op_c.idx] = x_c
    core_e = float(core_rec["energy_eh"])
    actual_core_dim = int(core_mask.sum())
    print(f"[Core C0] dim={actual_core_dim} E={core_e:.8f} (gap={1e3*(core_e-E_EXACT_2FE2S):.3f} mEh)", flush=True)

    # Pre-solve Arm A (deterministic classical EN-PT2 continuation from C0 for each budget!)
    # Note: to make Arm A strictly matched in multi-step capability (2-step classical vs 2-step QRE!),
    # we evaluate BOTH 1-step Arm A (direct C0 -> D) AND 2-step Arm A (C0 -> C0+q_cap -> D)!
    arm_a_1step = {}
    arm_a_2step = {}
    idx_c = np.flatnonzero(core_mask.ravel())
    s_core, _ = score_outside(fs, core_mask, core_x_full[idx_c], idx_c, core_e)
    for D in budgets:
        # 1-step Arm A
        m1, _ = grow(fs, core_mask, s_core, D)
        x1, op1, r1 = solve(
            h1, eri, norb, nelec, m1, ecore, spin_closed=True, penalty=0.05, x0_full=core_x_full,
            tol=1e-8, maxsub=30, keep=8, max_bytes=16 * 2**30
        )
        r1["gate"] = gate(r1)
        arm_a_1step[D] = {
            "dimension": int(r1["dimension"]),
            "energy_eh": float(r1["energy_eh"]),
            "gap_to_exact_meh": float(1e3 * (r1["energy_eh"] - E_EXACT_2FE2S)),
            "s2": float(r1["s2"]),
            "physical_residual_eh": float(r1["physical_residual_eh"]),
            "gate_passed": bool(r1["gate"]["passed"]),
        }
        # 2-step matched Arm A (same intermediate solve size as QRE stage 1!)
        mid = min(actual_core_dim + max(2000, (D - actual_core_dim) // 3), D)
        mm, _ = grow(fs, core_mask, s_core, mid)
        xm, opm, rm = solve(
            h1, eri, norb, nelec, mm, ecore, spin_closed=True, penalty=0.05, x0_full=core_x_full,
            tol=1e-8, maxsub=30, keep=8, max_bytes=16 * 2**30
        )
        sm, _ = score_outside(fs, mm, xm, opm.idx, rm["energy_eh"])
        xm_full = np.zeros(mm.size); xm_full[opm.idx] = xm
        m2, _ = grow(fs, mm, sm, D)
        x2, op2, r2 = solve(
            h1, eri, norb, nelec, m2, ecore, spin_closed=True, penalty=0.05, x0_full=xm_full,
            tol=1e-8, maxsub=30, keep=8, max_bytes=16 * 2**30
        )
        r2["gate"] = gate(r2)
        arm_a_2step[D] = {
            "dimension": int(r2["dimension"]),
            "energy_eh": float(r2["energy_eh"]),
            "gap_to_exact_meh": float(1e3 * (r2["energy_eh"] - E_EXACT_2FE2S)),
            "s2": float(r2["s2"]),
            "physical_residual_eh": float(r2["physical_residual_eh"]),
            "gate_passed": bool(r2["gate"]["passed"]),
        }
        print(
            f"[Arm A D={D}] 1-step E={arm_a_1step[D]['energy_eh']:.8f} ({arm_a_1step[D]['gap_to_exact_meh']:.3f} mEh) | "
            f"2-step E={arm_a_2step[D]['energy_eh']:.8f} ({arm_a_2step[D]['gap_to_exact_meh']:.3f} mEh)",
            flush=True,
        )

    # Load exact probability tables for 5-seed ideal sampling (and optional real Helios-2E shots!)
    exact_tables = {}
    for cname in ("ucj_L2", "ucj_L3", "sqdrift_t0p8", "sqdrift_t1p6", "control_lucj_L1"):
        z = np.load(suite_dir / f"{cname}_exact_probs.npz")
        p = z["probs"].ravel()
        cdf = np.cumsum(p); cdf[-1] = 1.0
        exact_tables[cname] = (cdf, z["A_full"], z["B_full"], len(z["B_full"]))

    def _draw_from_exact(names: list[str], n_each: int, rng: np.random.Generator):
        aa, bb = [], []
        for nm in names:
            cdf, Af, Bf, nB = exact_tables[nm]
            draws = np.searchsorted(cdf, rng.random(n_each))
            aa.append(Af[draws // nB])
            bb.append(Bf[draws % nB])
        return np.concatenate(aa), np.concatenate(bb)

    def _draw_marginal_shuffled(alpha: np.ndarray, beta: np.ndarray, rng: np.random.Generator):
        # Random valid (15a, 15b) in active window with orbitals 0..9 frozen (matched marginal control D2)
        n_core = active_orbs[0]
        n_act = len(active_orbs)
        k_act = nelec[0] - n_core
        core_mask_bits = int((1 << n_core) - 1)
        n_draw = len(alpha)
        out_a = np.empty(n_draw, dtype=np.int64)
        out_b = np.empty(n_draw, dtype=np.int64)
        for i in range(n_draw):
            ca = rng.choice(n_act, size=k_act, replace=False)
            cb = rng.choice(n_act, size=k_act, replace=False)
            out_a[i] = core_mask_bits | int(sum(1 << (n_core + int(p)) for p in ca))
            out_b[i] = core_mask_bits | int(sum(1 << (n_core + int(p)) for p in cb))
        return out_a, out_b

    # Evaluate 5 seeds for ideal QRE ensemble + D1 (1-layer LUCJ) + D2 (random active)
    seed_results = []
    for seed in range(n_seeds):
        rng = np.random.default_rng(7000 + seed)
        qa, qb = _draw_from_exact(["ucj_L2", "ucj_L3", "sqdrift_t0p8", "sqdrift_t1p6"], shots_per_circuit, rng)
        d1a, d1b = _draw_from_exact(["control_lucj_L1"], shots_per_circuit * 4, rng)
        d2a, d2b = _draw_marginal_shuffled(qa, qb, rng)

        s_rec = {"seed": seed, "budgets": {}}
        for D in budgets:
            q_cap = max(2000, (D - actual_core_dim) // 3)
            b_rec = {}
            for arm_label, ea, eb, inc_en, qcap in [
                ("Arm_B_quantum_only", qa, qb, False, 0),
                ("Arm_C_spin_adapted_QRE", qa, qb, True, q_cap),
                ("Arm_D1_lucj_L1_control", d1a, d1b, True, q_cap),
                ("Arm_D2_random_active_control", d2a, d2b, True, q_cap),
            ]:
                m_arm, sel_info = _qre_select_from_pool(
                    fs, core_mask, core_x_full, core_e, ea, eb, D,
                    include_classical_en=inc_en, quantum_first_cap=qcap,
                )
                _, _, sol = solve(
                    h1, eri, norb, nelec, m_arm, ecore, spin_closed=True, penalty=0.05,
                    x0_full=core_x_full, tol=1e-8, maxsub=30, keep=8, max_bytes=16 * 2**30
                )
                sol["gate"] = gate(sol)
                b_rec[arm_label] = {
                    "dimension": int(sol["dimension"]),
                    "energy_eh": float(sol["energy_eh"]),
                    "gap_to_exact_meh": float(1e3 * (sol["energy_eh"] - E_EXACT_2FE2S)),
                    "s2": float(sol["s2"]),
                    "physical_residual_eh": float(sol["physical_residual_eh"]),
                    "gate_passed": bool(sol["gate"]["passed"]),
                    "selection_info": sel_info,
                }
            # Compute X_Q = E_ArmA - E_ArmC (positive means Arm C beats Arm A!)
            e_c = b_rec["Arm_C_spin_adapted_QRE"]["energy_eh"]
            b_rec["X_Q_vs_ArmA_1step_meh"] = float(1e3 * (arm_a_1step[D]["energy_eh"] - e_c))
            b_rec["X_Q_vs_ArmA_2step_meh"] = float(1e3 * (arm_a_2step[D]["energy_eh"] - e_c))
            b_rec["X_Q_vs_ArmD1_lucjL1_meh"] = float(1e3 * (b_rec["Arm_D1_lucj_L1_control"]["energy_eh"] - e_c))
            b_rec["X_Q_vs_ArmD2_random_meh"] = float(1e3 * (b_rec["Arm_D2_random_active_control"]["energy_eh"] - e_c))
            s_rec["budgets"][str(D)] = b_rec
        seed_results.append(s_rec)

    # Also evaluate real Helios-2E shots (noiseless & QSystemErrorModel noisy) if provided!
    helios_eval = {}
    if helios_shots_npz is not None and helios_shots_npz.exists():
        hz = np.load(helios_shots_npz)
        for key in hz.files:
            shots = hz[key]
            fa, fb, fstats = filter_shots_with_error_detection(
                shots, norb, nelec, frozen_core_orbs=active_orbs[0]
            )
            h_budgets = {}
            for D in budgets:
                q_cap = max(2000, (D - actual_core_dim) // 3)
                sub = {}
                for arm_label, inc_en, qcap in [
                    ("Arm_B_quantum_only", False, 0),
                    ("Arm_C_spin_adapted_QRE", True, q_cap),
                ]:
                    m_arm, sel_info = _qre_select_from_pool(
                        fs, core_mask, core_x_full, core_e, fa, fb, D,
                        include_classical_en=inc_en, quantum_first_cap=qcap,
                    )
                    _, _, sol = solve(
                        h1, eri, norb, nelec, m_arm, ecore, spin_closed=True, penalty=0.05,
                        x0_full=core_x_full, tol=1e-8, maxsub=30, keep=8, max_bytes=16 * 2**30
                    )
                    sol["gate"] = gate(sol)
                    sub[arm_label] = {
                        "dimension": int(sol["dimension"]),
                        "energy_eh": float(sol["energy_eh"]),
                        "gap_to_exact_meh": float(1e3 * (sol["energy_eh"] - E_EXACT_2FE2S)),
                        "s2": float(sol["s2"]),
                        "physical_residual_eh": float(sol["physical_residual_eh"]),
                        "gate_passed": bool(sol["gate"]["passed"]),
                        "selection_info": sel_info,
                    }
                e_c = sub["Arm_C_spin_adapted_QRE"]["energy_eh"]
                sub["X_Q_vs_ArmA_1step_meh"] = float(1e3 * (arm_a_1step[D]["energy_eh"] - e_c))
                sub["X_Q_vs_ArmA_2step_meh"] = float(1e3 * (arm_a_2step[D]["energy_eh"] - e_c))
                h_budgets[str(D)] = sub
            helios_eval[key] = {"error_detection": fstats, "budgets": h_budgets}

    # Aggregate 5-seed summary
    summary = {}
    for D in budgets:
        key = str(D)
        x1 = [s["budgets"][key]["X_Q_vs_ArmA_1step_meh"] for s in seed_results]
        x2 = [s["budgets"][key]["X_Q_vs_ArmA_2step_meh"] for s in seed_results]
        xd1 = [s["budgets"][key]["X_Q_vs_ArmD1_lucjL1_meh"] for s in seed_results]
        xd2 = [s["budgets"][key]["X_Q_vs_ArmD2_random_meh"] for s in seed_results]
        eb = [s["budgets"][key]["Arm_B_quantum_only"]["energy_eh"] for s in seed_results]
        ec = [s["budgets"][key]["Arm_C_spin_adapted_QRE"]["energy_eh"] for s in seed_results]
        summary[key] = {
            "Arm_A_1step_eh": arm_a_1step[D]["energy_eh"],
            "Arm_A_2step_eh": arm_a_2step[D]["energy_eh"],
            "Arm_B_mean_eh": float(np.mean(eb)),
            "Arm_C_mean_eh": float(np.mean(ec)),
            "X_Q_vs_ArmA_1step_mean_meh": float(np.mean(x1)),
            "X_Q_vs_ArmA_1step_se_meh": float(np.std(x1, ddof=1) / np.sqrt(len(x1))),
            "X_Q_vs_ArmA_2step_mean_meh": float(np.mean(x2)),
            "X_Q_vs_ArmA_2step_se_meh": float(np.std(x2, ddof=1) / np.sqrt(len(x2))),
            "X_Q_vs_ArmD1_mean_meh": float(np.mean(xd1)),
            "X_Q_vs_ArmD2_mean_meh": float(np.mean(xd2)),
        }

    report = {
        "schema": "fe2s2-spin-adapted-qre-4arm/1",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "lane": "deployable",
        "fcidump_sha256": H["sha256"],
        "basis_identity": bid,
        "core_c0": {"dimension": actual_core_dim, "energy_eh": core_e},
        "arm_a_1step": {str(k): v for k, v in arm_a_1step.items()},
        "arm_a_2step": {str(k): v for k, v in arm_a_2step.items()},
        "summary_5seed": summary,
        "seed_results": seed_results,
        "helios2e_eval": helios_eval,
        "total_wall_s": time.time() - t0,
        "peak_rss_gib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20,
    }
    write_json(str(out_path), report)
    print(json.dumps(summary, indent=2), flush=True)
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fcidump")
    ap.add_argument("--basis", required=True)
    ap.add_argument("--active-orbs", default="10,11,12,13,14,15,16,17,18,19")
    ap.add_argument("--out", required=True)
    ap.add_argument("--build-suite", action="store_true")
    ap.add_argument("--evaluate-4arm", action="store_true")
    ap.add_argument("--helios-shots-npz", default=None)
    ap.add_argument("--core-dim", type=int, default=1000)
    ap.add_argument("--budgets", default="10000,30000")
    ap.add_argument("--n-seeds", type=int, default=5)
    ap.add_argument("--shots-per-circuit", type=int, default=250)
    args = ap.parse_args()

    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    H = load_fcidump(args.fcidump)
    U = np.asarray(np.load(args.basis)["U"], dtype=np.float64)
    active_orbs = [int(x) for x in args.active_orbs.split(",")]
    suite_dir = out / "circuit_suite"

    if args.build_suite:
        info = build_circuit_suite(H, U, active_orbs, suite_dir)
        write_json(str(out / "circuit_suite.json"), info)

    if args.evaluate_4arm:
        budgets = [int(x) for x in args.budgets.split(",")]
        h_npz = Path(args.helios_shots_npz) if args.helios_shots_npz else None
        run_4arm_attribution(
            H, U, suite_dir, h_npz,
            core_dim=args.core_dim, budgets=budgets, n_seeds=args.n_seeds,
            shots_per_circuit=args.shots_per_circuit, active_orbs=active_orbs,
            out_path=out / "qre_4arm_attribution.json",
        )


if __name__ == "__main__":
    main()
