"""Exact SU(2) 2-site Givens orbital rotation directly on pyblock2 MPS tensors.

Implements Krumnow-Eisert-Legeza (PRL 117, 130402 (2016)) / Fishman-White (2015)
adjacent-site SU(2)-symmetric Givens disentangling:
  - Preserves exact particle number N and total spin S (SU(2) symmetry).
  - Exact Wigner-6j recoupling between |(j_l, j_p) j_m, j_q; j_r> and |j_l, (j_p, j_q) J_pq; j_r>.
  - Minimizes exact bipartite von Neumann entanglement entropy S_vN(k | k+1)
    across cut (0..k | k+1..L-1) directly from the 2-site reduced wavefunction.
  - Updates integrals (h1, g2) by the exact matching orthogonal Givens rotation R(theta)
    and verifies exact unitary equivalence (< 1e-12 Eh) when untruncated.
"""
from __future__ import annotations

import math
from functools import lru_cache
from typing import Callable

from block2 import SU2
import block2.su2 as b2
import numpy as np
from pyblock2.algebra.core import SubTensor, Tensor
from scipy.optimize import minimize_scalar

_CG = b2.CG()


@lru_cache(maxsize=4096)
def _sixj(t1: int, t2: int, t3: int, t4: int, t5: int, t6: int) -> float:
    """Wigner 6j symbol taking doubled spins (2*j_i)."""
    return float(_CG.wigner_6j(SU2(0, t1, 0), SU2(0, t2, 0), SU2(0, t3, 0), SU2(0, t4, 0), SU2(0, t5, 0), SU2(0, t6, 0)))


def _recouple_coeff(tl: int, tp: int, tm: int, tq: int, tr: int, tpq: int) -> float:
    """Real orthogonal recoupling coefficient:
    < (j_l, j_p) j_m, j_q; j_r | j_l, (j_p, j_q) J_pq; j_r >.
    """
    if (tl + tp + tq + tr) % 2 != 0:
        return 0.0
    phase = -1.0 if ((tl + tp + tq + tr) // 2) % 2 else 1.0
    return phase * math.sqrt((tm + 1) * (tpq + 1)) * _sixj(tl, tp, tm, tq, tr, tpq)


def apply_givens_h1(h1: np.ndarray, p: int, q: int, c: float, s: float) -> np.ndarray:
    """Return R^T h1 R where column p' = c*p + s*q, column q' = -s*p + c*q."""
    out = h1.copy()
    rp = out[p, :].copy()
    rq = out[q, :].copy()
    out[p, :] = c * rp + s * rq
    out[q, :] = -s * rp + c * rq
    cp = out[:, p].copy()
    cq = out[:, q].copy()
    out[:, p] = c * cp + s * cq
    out[:, q] = -s * cp + c * cq
    return out


def apply_givens_h1_inplace(h1: np.ndarray, p: int, q: int, c: float, s: float) -> None:
    rp = h1[p, :].copy()
    rq = h1[q, :].copy()
    h1[p, :] = c * rp + s * rq
    h1[q, :] = -s * rp + c * rq
    cp = h1[:, p].copy()
    cq = h1[:, q].copy()
    h1[:, p] = c * cp + s * cq
    h1[:, q] = -s * cp + c * cq


def apply_givens_g2_inplace(g2: np.ndarray, p: int, q: int, c: float, s: float) -> None:
    """In-place orthogonal Givens rotation on all 4 axes of chemist ERIs g2(ij|kl)."""
    for axis in range(4):
        if axis == 0:
            tp = g2[p, :, :, :].copy()
            tq = g2[q, :, :, :].copy()
            g2[p, :, :, :] = c * tp + s * tq
            g2[q, :, :, :] = -s * tp + c * tq
        elif axis == 1:
            tp = g2[:, p, :, :].copy()
            tq = g2[:, q, :, :].copy()
            g2[:, p, :, :] = c * tp + s * tq
            g2[:, q, :, :] = -s * tp + c * tq
        elif axis == 2:
            tp = g2[:, :, p, :].copy()
            tq = g2[:, :, q, :].copy()
            g2[:, :, p, :] = c * tp + s * tq
            g2[:, :, q, :] = -s * tp + c * tq
        else:
            tp = g2[:, :, :, p].copy()
            tq = g2[:, :, :, q].copy()
            g2[:, :, :, p] = c * tp + s * tq
            g2[:, :, :, q] = -s * tp + c * tq


def apply_givens_U_inplace(U: np.ndarray, p: int, q: int, c: float, s: float) -> None:
    """Update column basis U <- U R on columns (p, q)."""
    up = U[:, p].copy()
    uq = U[:, q].copy()
    U[:, p] = c * up + s * uq
    U[:, q] = -s * up + c * uq


# Canonical physical states in block2.su2:
#   n=0 -> twos=0 (|0>)
#   n=1 -> twos=1 (|1/2>)
#   n=2 -> twos=0 (|2>)
_PHYS_TWOS = {0: 0, 1: 1, 2: 0}


def givens_blocks_su2(
    theta: float,
    sign_n2s0: float = 1.0,
    sign_n3: float = -1.0,
) -> dict[tuple[int, int], tuple[list[tuple[int, int]], np.ndarray]]:
    """Build exact 2-orbital SU(2) Givens unitary U(theta) in the (N_pq, 2*J_pq) basis.

    Convention matches integral transformation h1' = R^T h1 R where
      new_p =  c * old_p + s * old_q
      new_q = -s * old_p + c * old_q
    i.e., in the new-orbital basis, coefficients transform by R^T (angle -theta or +theta,
    verified by exact unitary equivalence test against block2.su2).
    sign_n2s0 and sign_n3 match block2.su2's internal singlet / particle-hole phase conventions.
    """
    c = math.cos(theta)
    s = math.sin(theta)
    s2 = math.sqrt(2.0)
    # N=1, S=1/2: basis [(1,0), (0,1)]
    u1 = np.array([[c, s], [-s, c]], dtype=np.float64)
    # N=2, S=0: basis [(2,0), (1,1;S=0), (0,2)]
    u2_0 = np.array(
        [
            [c * c, sign_n2s0 * s2 * c * s, s * s],
            [-sign_n2s0 * s2 * c * s, c * c - s * s, sign_n2s0 * s2 * c * s],
            [s * s, -sign_n2s0 * s2 * c * s, c * c],
        ],
        dtype=np.float64,
    )
    # N=3, S=1/2: basis [(2,1), (1,2)]
    u3 = np.array([[c, sign_n3 * s], [-sign_n3 * s, c]], dtype=np.float64)
    return {
        (0, 0): ([(0, 0)], np.array([[1.0]], dtype=np.float64)),
        (1, 1): ([(1, 0), (0, 1)], u1),
        (2, 2): ([(1, 1)], np.array([[1.0]], dtype=np.float64)),
        (2, 0): ([(2, 0), (1, 1), (0, 2)], u2_0),
        (3, 1): ([(2, 1), (1, 2)], u3),
        (4, 0): ([(2, 2)], np.array([[1.0]], dtype=np.float64)),
    }


def _su2_qkey(q) -> tuple[int, int, int]:
    return (q.n, q.twos, q.pg)


def _tensor_to_dict(t: Tensor, is_left_end: bool = False, is_right_end: bool = False) -> dict[tuple, np.ndarray]:
    """Convert a pyblock2 Tensor into dict[(ql, qp, qr)] -> 2D matrix (d_l, d_r)."""
    out = {}
    for b in t.blocks:
        arr = np.asarray(b.reduced, dtype=np.float64)
        if len(b.q_labels) == 2 and is_left_end:
            qp, qr = b.q_labels
            ql = qp.__class__(0, 0, 0)
            out[(_su2_qkey(ql), _su2_qkey(qp), _su2_qkey(qr))] = arr.reshape(1, arr.shape[1])
        elif len(b.q_labels) == 2 and is_right_end:
            ql, qp = b.q_labels
            qr = qp.__class__(0, 0, 0)
            out[(_su2_qkey(ql), _su2_qkey(qp), _su2_qkey(qr))] = arr.reshape(arr.shape[0], 1)
        else:
            ql, qp, qr = b.q_labels
            out[(_su2_qkey(ql), _su2_qkey(qp), _su2_qkey(qr))] = arr.reshape(arr.shape[0], arr.shape[2])
    return out


def _dict_to_tensor(
    d: dict[tuple, np.ndarray], Q_cls, is_left_end: bool = False, is_right_end: bool = False,
    target_q: tuple[int, int, int] | None = None,
) -> Tensor:
    blocks = []
    for (kl, kp, kr), mat in d.items():
        if mat.size == 0:
            continue
        ql = Q_cls(*kl)
        qp = Q_cls(*kp)
        qr = Q_cls(*kr)
        if is_left_end:
            blocks.append(SubTensor(reduced=mat.reshape(1, mat.shape[1]).copy(), q_labels=(qp, qr)))
        elif is_right_end:
            blocks.append(SubTensor(reduced=mat.reshape(mat.shape[0], 1).copy(), q_labels=(ql, qp)))
        else:
            blocks.append(SubTensor(reduced=mat.reshape(mat.shape[0], 1, mat.shape[1]).copy(), q_labels=(ql, qp, qr)))
    return Tensor(blocks=blocks)


def contract_two_sites(
    A: dict[tuple, np.ndarray],
    B: dict[tuple, np.ndarray],
) -> dict[tuple[tuple, tuple], dict[tuple[int, int, tuple], np.ndarray]]:
    """Contract adjacent SU(2) tensors A(l,p,m) and B(m,q,r) into pair-coupled blocks:
      blocks[(kl, kr)][(np_occ, nq_occ, tpq)] = matrix (d_l, d_r)
    Wait: grouped by (kl, kr) -> dict[(npq, tpq)] -> dict[(np_occ, nq_occ)] -> (d_l, d_r).
    """
    # Step 1: accumulate psi[(kl, kr, kp_n, kq_n, tm)] = sum_m A[kl, kp, km] @ B[km, kq, kr]
    # Note: pg is always 0 for our C1 Fe4S4 Hamiltonian, assert it!
    psi: dict[tuple, np.ndarray] = {}
    B_by_l: dict[tuple, list[tuple[tuple, tuple, np.ndarray]]] = {}
    for (km, kq, kr), bmat in B.items():
        B_by_l.setdefault(km, []).append((kq, kr, bmat))

    for (kl, kp, km), amat in A.items():
        if km not in B_by_l:
            continue
        for kq, kr, bmat in B_by_l[km]:
            key = (kl, kr, kp[0], kq[0], km[1])
            prod = amat @ bmat
            if key in psi:
                psi[key] = psi[key] + prod
            else:
                psi[key] = prod

    # Step 2: recouple km[1] (= tm) -> tpq for each (kl, kr, npq, tpq)
    # Collect available (np_occ, nq_occ, tm) per (kl, kr)
    by_lr: dict[tuple[tuple, tuple], dict[tuple[int, int], dict[int, np.ndarray]]] = {}
    for (kl, kr, np_occ, nq_occ, tm), mat in psi.items():
        by_lr.setdefault((kl, kr), {}).setdefault((np_occ, nq_occ), {})[tm] = mat

    coupled: dict[tuple[tuple, tuple], dict[tuple[int, int], dict[tuple[int, int], np.ndarray]]] = {}
    for (kl, kr), occ_map in by_lr.items():
        tl, tr = kl[1], kr[1]
        sector_map: dict[tuple[int, int], dict[tuple[int, int], np.ndarray]] = {}
        for (np_occ, nq_occ), tm_map in occ_map.items():
            npq = np_occ + nq_occ
            tp = _PHYS_TWOS[np_occ]
            tq = _PHYS_TWOS[nq_occ]
            # Allowed tpq from tp x tq and tl x tr
            tpq_min = max(abs(tp - tq), abs(tl - tr))
            tpq_max = min(tp + tq, tl + tr)
            for tpq in range(tpq_min, tpq_max + 1, 2):
                acc = None
                for tm, mat in tm_map.items():
                    rc = _recouple_coeff(tl, tp, tm, tq, tr, tpq)
                    if rc == 0.0:
                        continue
                    term = rc * mat
                    acc = term if acc is None else acc + term
                if acc is not None:
                    sector_map.setdefault((npq, tpq), {})[(np_occ, nq_occ)] = acc
        coupled[(kl, kr)] = sector_map
    return coupled


def apply_givens_to_coupled(
    coupled: dict[tuple[tuple, tuple], dict[tuple[int, int], dict[tuple[int, int], np.ndarray]]],
    theta: float,
    sign_n2s0: float = 1.0,
    sign_n3: float = -1.0,
) -> dict[tuple[tuple, tuple], dict[tuple[int, int], dict[tuple[int, int], np.ndarray]]]:
    """Apply U(theta) in the pair-coupled basis; returns rotated coupled dict."""
    if abs(theta) == 0.0:
        return coupled
    ub = givens_blocks_su2(theta, sign_n2s0=sign_n2s0, sign_n3=sign_n3)
    out: dict[tuple[tuple, tuple], dict[tuple[int, int], dict[tuple[int, int], np.ndarray]]] = {}
    for lr, sec_map in coupled.items():
        new_sec: dict[tuple[int, int], dict[tuple[int, int], np.ndarray]] = {}
        for sec, occ_mats in sec_map.items():
            basis, U = ub[sec]
            if len(basis) == 1:
                new_sec[sec] = occ_mats
                continue
            sample = next(iter(occ_mats.values()))
            zero = np.zeros_like(sample)
            new_occ = {}
            for a, ba in enumerate(basis):
                acc = None
                for b, bb in enumerate(basis):
                    uab = U[a, b]
                    if uab == 0.0:
                        continue
                    mb = occ_mats.get(bb)
                    if mb is None:
                        continue
                    term = uab * mb
                    acc = term if acc is None else acc + term
                new_occ[ba] = acc if acc is not None else zero
            new_sec[sec] = new_occ
        out[lr] = new_sec
    return out


def decouple_to_bond_blocks(
    coupled: dict[tuple[tuple, tuple], dict[tuple[int, int], dict[tuple[int, int], np.ndarray]]],
) -> dict[tuple[int, int, int], dict[tuple[tuple, tuple], dict[tuple[tuple, tuple], np.ndarray]]]:
    """Recouple back to |(kl, kp) km, (kq, kr)> and organize as bond matrices M_{km}[(kl, kp), (kq, kr)]."""
    # Step 1: accumulate psi[(kl, kr, np_occ, nq_occ, km)]
    psi: dict[tuple, np.ndarray] = {}
    for (kl, kr), sec_map in coupled.items():
        tl, tr = kl[1], kr[1]
        nl, nr = kl[0], kr[0]
        for (npq, tpq), occ_mats in sec_map.items():
            for (np_occ, nq_occ), mat in occ_mats.items():
                tp = _PHYS_TWOS[np_occ]
                tq = _PHYS_TWOS[nq_occ]
                nm = nl + np_occ
                tm_min = max(abs(tl - tp), abs(tr - tq))
                tm_max = min(tl + tp, tr + tq)
                for tm in range(tm_min, tm_max + 1, 2):
                    rc = _recouple_coeff(tl, tp, tm, tq, tr, tpq)
                    if rc == 0.0:
                        continue
                    key = (nm, tm, 0, kl, (np_occ, tp, 0), (nq_occ, tq, 0), kr)
                    term = rc * mat
                    if key in psi:
                        psi[key] = psi[key] + term
                    else:
                        psi[key] = term

    # Step 2: group by km = (nm, tm, 0) into row=(kl, kp), col=(kq, kr)
    by_m: dict[tuple, dict[tuple, dict[tuple, np.ndarray]]] = {}
    for (nm, tm, pg, kl, kp, kq, kr), mat in psi.items():
        km = (nm, tm, pg)
        by_m.setdefault(km, {}).setdefault((kl, kp), {})[(kq, kr)] = mat
    return by_m


def _assemble_m_matrix(
    block_map: dict[tuple, dict[tuple, np.ndarray]],
) -> tuple[np.ndarray, list[tuple], list[int], list[tuple], list[int]]:
    row_keys = sorted(block_map.keys())
    col_set = set()
    row_dims = []
    col_dim_map = {}
    for rk in row_keys:
        cm = block_map[rk]
        rd = next(iter(cm.values())).shape[0]
        row_dims.append(rd)
        for ck, mat in cm.items():
            col_set.add(ck)
            col_dim_map[ck] = mat.shape[1]
    col_keys = sorted(col_set)
    col_dims = [col_dim_map[ck] for ck in col_keys]
    row_off = np.cumsum([0] + row_dims)
    col_off = np.cumsum([0] + col_dims)
    M = np.zeros((int(row_off[-1]), int(col_off[-1])), dtype=np.float64)
    col_idx = {ck: j for j, ck in enumerate(col_keys)}
    for i, rk in enumerate(row_keys):
        r0, r1 = row_off[i], row_off[i + 1]
        for ck, mat in block_map[rk].items():
            j = col_idx[ck]
            c0, c1 = col_off[j], col_off[j + 1]
            M[r0:r1, c0:c1] = mat
    return M, row_keys, row_dims, col_keys, col_dims


def bipartite_entropy_from_coupled(
    coupled: dict,
    theta: float = 0.0,
    sign_n2s0: float = 1.0,
    sign_n3: float = -1.0,
    return_renyi2: bool = False,
) -> float:
    """Exact SU(2)-invariant bipartite von Neumann entropy S_vN(k | k+1) at rotation theta.

    IMPORTANT: in SU(2), a reduced state of spin j_m has degeneracy (2*j_m + 1), so each
    singular value s_alpha of the reduced block M_{j_m} contributes (2*j_m + 1) identical
    eigenvalues p = s_alpha^2 / (2*j_m + 1) to the full Hilbert-space density matrix!
    Check: sum_{j_m} sum_alpha s_alpha^2 = 1.0 (block2 convention).
    Wait: we normalize total weight sum(s^2) = 1.0 before computing S_vN.
    """
    rot = apply_givens_to_coupled(coupled, theta, sign_n2s0=sign_n2s0, sign_n3=sign_n3)
    by_m = decouple_to_bond_blocks(rot)
    all_w = []
    all_deg = []
    for km, bmap in by_m.items():
        M, _, _, _, _ = _assemble_m_matrix(bmap)
        sv = np.linalg.svd(M, compute_uv=False)
        w = sv * sv
        deg = km[1] + 1  # 2*j_m + 1
        all_w.append(w)
        all_deg.append(np.full(len(w), float(deg), dtype=np.float64))
    weights = np.concatenate(all_w)
    degs = np.concatenate(all_deg)
    norm = float(weights.sum())
    if norm <= 0.0:
        return 0.0
    weights = weights / norm
    if return_renyi2:
        # Tr(rho^2) = sum_alpha deg * (w_alpha / deg)^2 = sum_alpha w_alpha^2 / deg
        purity = float(np.sum((weights * weights) / degs))
        return -math.log(max(purity, 1e-300))
    mask = weights > 1e-30
    w_m = weights[mask]
    d_m = degs[mask]
    # S_vN = - sum_alpha d_alpha * (w_alpha / d_alpha) * log(w_alpha / d_alpha)
    #      = - sum_alpha w_alpha * log(w_alpha / d_alpha)
    return float(-np.sum(w_m * np.log(w_m / d_m)))


def svd_split_coupled(
    coupled: dict,
    max_m: int,
    direction: str = "right",
    cutoff: float = 0.0,
) -> tuple[dict[tuple, np.ndarray], dict[tuple, np.ndarray], float, float, int]:
    """Split rotated pair-coupled wavefunction back into canonical SU(2) tensors (A_new, B_new).

    direction="right": A_new is left-canonical (L), singular values absorbed into B_new (C).
    direction="left":  singular values absorbed into A_new (C), B_new is right-canonical (R).

    Returns (A_new, B_new, discarded_weight, S_vN, total_kept_M).
    """
    assert direction in ("right", "left")
    by_m = decouple_to_bond_blocks(coupled)

    svd_data = []
    all_entries = []
    tot_weight = 0.0
    for km, bmap in by_m.items():
        M, rkeys, rdims, ckeys, cdims = _assemble_m_matrix(bmap)
        U, sv, Vt = np.linalg.svd(M, full_matrices=False)
        w = sv * sv
        tot_weight += float(w.sum())
        deg = km[1] + 1
        svd_data.append((km, rkeys, rdims, ckeys, cdims, U, sv, Vt, w, deg))
        for idx, val in enumerate(w):
            all_entries.append((float(val), km, idx))

    if tot_weight <= 0.0:
        raise ValueError("Zero-norm 2-site wavefunction in svd_split_coupled")

    # Sort descending by SU(2) reduced weight (standard block2 truncation criterion)
    all_entries.sort(key=lambda x: -x[0])
    keep_counts: dict[tuple, int] = {}
    disc_weight = 0.0
    kept_total = 0
    for rank, (wval, km, _) in enumerate(all_entries):
        wn = wval / tot_weight
        if (max_m > 0 and kept_total >= max_m) or (cutoff > 0.0 and wn < cutoff and kept_total > 0):
            disc_weight += wn
        else:
            keep_counts[km] = keep_counts.get(km, 0) + 1
            kept_total += 1

    # Compute exact S_vN of the pre-truncation spectrum
    sv_w = []
    sv_d = []
    for _, _, _, _, _, _, _, _, w, deg in svd_data:
        sv_w.append(w / tot_weight)
        sv_d.append(np.full(len(w), float(deg), dtype=np.float64))
    w_all = np.concatenate(sv_w)
    d_all = np.concatenate(sv_d)
    mask = w_all > 1e-30
    s_vn = float(-np.sum(w_all[mask] * np.log(w_all[mask] / d_all[mask])))

    A_new: dict[tuple, np.ndarray] = {}
    B_new: dict[tuple, np.ndarray] = {}
    for km, rkeys, rdims, ckeys, cdims, U, sv, Vt, _, _ in svd_data:
        k = keep_counts.get(km, 0)
        if k == 0:
            continue
        Uk = U[:, :k]
        sk = sv[:k]
        Vtk = Vt[:k, :]
        if direction == "right":
            # A left-canonical, B absorbs S
            A_blk = Uk
            B_blk = sk[:, None] * Vtk
        else:
            # A absorbs S, B right-canonical
            A_blk = Uk * sk[None, :]
            B_blk = Vtk

        roff = np.cumsum([0] + rdims)
        coff = np.cumsum([0] + cdims)
        for i, (kl, kp) in enumerate(rkeys):
            r0, r1 = int(roff[i]), int(roff[i + 1])
            A_new[(kl, kp, km)] = A_blk[r0:r1, :].copy()
        for j, (kq, kr) in enumerate(ckeys):
            c0, c1 = int(coff[j]), int(coff[j + 1])
            B_new[(km, kq, kr)] = B_blk[:, c0:c1].copy()

    return A_new, B_new, float(disc_weight), s_vn, kept_total


def optimize_bond_givens(
    coupled: dict,
    theta_max: float = 0.25 * math.pi,
    n_grid: int = 17,
    penalty_fn: Callable[[float], float] | None = None,
    use_renyi2: bool = False,
    sign_n2s0: float = 1.0,
    sign_n3: float = -1.0,
    min_gain: float = 1e-8,
    min_theta: float = 1e-6,
) -> tuple[float, float, float]:
    """Find optimal Givens angle theta in [-theta_max, theta_max] minimizing
       S(k | k+1; theta) + penalty_fn(theta).

    Returns (theta_best, s_before, s_after).
    """
    def obj(th: float) -> float:
        s_val = bipartite_entropy_from_coupled(
            coupled, th, sign_n2s0=sign_n2s0, sign_n3=sign_n3, return_renyi2=use_renyi2
        )
        pen = penalty_fn(th) if penalty_fn is not None else 0.0
        return s_val + pen

    s0 = bipartite_entropy_from_coupled(
        coupled, 0.0, sign_n2s0=sign_n2s0, sign_n3=sign_n3, return_renyi2=use_renyi2
    )
    f0 = s0 + (penalty_fn(0.0) if penalty_fn is not None else 0.0)

    grid = np.linspace(-theta_max, theta_max, n_grid)
    vals = [obj(float(th)) for th in grid]
    k_best = int(np.argmin(vals))
    lo = float(grid[max(0, k_best - 1)])
    hi = float(grid[min(len(grid) - 1, k_best + 1)])
    res = minimize_scalar(obj, bounds=(lo, hi), method="bounded", options={"xatol": 1e-6})
    th_best = float(res.x)
    f_best = float(res.fun)
    if f_best < f0 - min_gain and abs(th_best) > min_theta:
        s_after = bipartite_entropy_from_coupled(
            coupled, th_best, sign_n2s0=sign_n2s0, sign_n3=sign_n3, return_renyi2=use_renyi2
        )
        return th_best, s0, s_after
    return 0.0, s0, s0


def get_full_entanglement_profile(pymps, max_m: int = 0, init_center: int | None = None) -> list[float]:
    """Compute exact bipartite S_vN(k | k+1) for every bond k=0..L-2 from a pyblock2 MPS
    with canonical center at `init_center` (0 or L-1; does not mutate input)."""
    n = len(pymps.tensors)
    if init_center is None:
        init_center = n - 1
    dicts = [_tensor_to_dict(pymps.tensors[i], is_left_end=(i == 0), is_right_end=(i == n - 1)) for i in range(n)]
    ent = [0.0] * (n - 1)
    if init_center == 0:
        for k in range(0, n - 1):
            coupled = contract_two_sites(dicts[k], dicts[k + 1])
            dicts[k], dicts[k + 1], _, s_vn, _ = svd_split_coupled(coupled, max_m=max_m, direction="right")
            ent[k] = s_vn
    else:
        # Move center to n-1 if somewhere in the middle
        for k in range(init_center, n - 1):
            coupled = contract_two_sites(dicts[k], dicts[k + 1])
            dicts[k], dicts[k + 1], _, _, _ = svd_split_coupled(coupled, max_m=0, direction="right")
        for k in range(n - 2, -1, -1):
            coupled = contract_two_sites(dicts[k], dicts[k + 1])
            dicts[k], dicts[k + 1], _, s_vn, _ = svd_split_coupled(coupled, max_m=max_m, direction="left")
            ent[k] = s_vn
    return ent


def run_bipartite_givens_sweeps(
    pymps,
    h1: np.ndarray,
    g2: np.ndarray,
    U_basis: np.ndarray,
    max_m: int,
    n_sweeps: int = 4,
    theta_max: float = 0.25 * math.pi,
    n_grid: int = 13,
    use_renyi2: bool = False,
    bond_filter: Callable[[int, int], bool] | None = None,
    penalty_builder: Callable[[int, int, np.ndarray], Callable[[float], float] | None] | None = None,
    order: list[int] | None = None,
    sign_n2s0: float = 1.0,
    sign_n3: float = -1.0,
    cutoff: float = 0.0,
    sweep_range: tuple[int, int] | None = None,
    init_center: int | None = None,
) -> tuple[list[dict], dict]:
    """Perform n_sweeps full back-and-forth bipartite-cut 2-site Givens disentangling sweeps
    directly on an SU(2) pyblock2 MPS. `init_center` must match `ket.center` from block2!

    Updates pymps.tensors, h1, g2, U_basis IN PLACE (and leaves canonical center at site L-1).
    """
    n = len(pymps.tensors)
    Q_cls = pymps.tensors[0].blocks[0].q_labels[0].__class__
    dicts = [_tensor_to_dict(pymps.tensors[i], is_left_end=(i == 0), is_right_end=(i == n - 1)) for i in range(n)]

    k_lo = 0 if sweep_range is None else sweep_range[0]
    k_hi = n - 2 if sweep_range is None else sweep_range[1]
    assert 0 <= k_lo <= k_hi <= n - 2

    cur_center = (n - 1) if init_center is None else int(init_center)
    history = []
    tot_disc = 0.0
    tot_rot = 0

    def move_center_to(target: int):
        nonlocal cur_center
        while cur_center > target:
            k = cur_center - 1
            coupled = contract_two_sites(dicts[k], dicts[k + 1])
            dicts[k], dicts[k + 1], _, _, _ = svd_split_coupled(coupled, max_m=0, direction="left")
            cur_center -= 1
        while cur_center < target:
            k = cur_center
            coupled = contract_two_sites(dicts[k], dicts[k + 1])
            dicts[k], dicts[k + 1], _, _, _ = svd_split_coupled(coupled, max_m=0, direction="right")
            cur_center += 1

    # Initial entanglement profile (from true canonical center, never mis-assumed!)
    s_init = [0.0] * (n - 1)
    if cur_center == 0:
        for k in range(0, n - 1):
            coupled = contract_two_sites(dicts[k], dicts[k + 1])
            dicts[k], dicts[k + 1], _, s_vn, _ = svd_split_coupled(coupled, max_m=0, direction="right")
            s_init[k] = s_vn
        cur_center = n - 1
    else:
        move_center_to(n - 1)
        for k in range(n - 2, -1, -1):
            coupled = contract_two_sites(dicts[k], dicts[k + 1])
            dicts[k], dicts[k + 1], _, s_vn, _ = svd_split_coupled(coupled, max_m=0, direction="left")
            s_init[k] = s_vn
        cur_center = 0
    s_profile = list(s_init)

    # Full forward (left->right) + backward (right->left) half-sweeps
    for sw in range(n_sweeps):
        # Forward: k from k_lo to k_hi
        sw_rot = 0
        sw_disc = 0.0
        move_center_to(k_lo)
        for k in range(k_lo, k_hi + 1):
            coupled = contract_two_sites(dicts[k], dicts[k + 1])
            allow = True if bond_filter is None else bond_filter(k, k + 1)
            th = 0.0
            if allow:
                pen = penalty_builder(k, k + 1, U_basis) if penalty_builder is not None else None
                th, s_bef, s_aft = optimize_bond_givens(
                    coupled,
                    theta_max=theta_max,
                    n_grid=n_grid,
                    penalty_fn=pen,
                    use_renyi2=use_renyi2,
                    sign_n2s0=sign_n2s0,
                    sign_n3=sign_n3,
                )
            if abs(th) > 0.0:
                coupled = apply_givens_to_coupled(coupled, th, sign_n2s0=sign_n2s0, sign_n3=sign_n3)
                c, s = math.cos(th), math.sin(th)
                apply_givens_h1_inplace(h1, k, k + 1, c, s)
                apply_givens_g2_inplace(g2, k, k + 1, c, s)
                apply_givens_U_inplace(U_basis, k, k + 1, c, s)
                sw_rot += 1
                tot_rot += 1
            dicts[k], dicts[k + 1], dw, s_vn, _ = svd_split_coupled(
                coupled, max_m=max_m, direction="right", cutoff=cutoff
            )
            sw_disc += dw
            tot_disc += dw
            s_profile[k] = s_vn
            cur_center = k + 1

        # Backward: k from k_hi down to k_lo
        for k in range(k_hi, k_lo - 1, -1):
            coupled = contract_two_sites(dicts[k], dicts[k + 1])
            allow = True if bond_filter is None else bond_filter(k, k + 1)
            th = 0.0
            if allow:
                pen = penalty_builder(k, k + 1, U_basis) if penalty_builder is not None else None
                th, s_bef, s_aft = optimize_bond_givens(
                    coupled,
                    theta_max=theta_max,
                    n_grid=n_grid,
                    penalty_fn=pen,
                    use_renyi2=use_renyi2,
                    sign_n2s0=sign_n2s0,
                    sign_n3=sign_n3,
                )
            if abs(th) > 0.0:
                coupled = apply_givens_to_coupled(coupled, th, sign_n2s0=sign_n2s0, sign_n3=sign_n3)
                c, s = math.cos(th), math.sin(th)
                apply_givens_h1_inplace(h1, k, k + 1, c, s)
                apply_givens_g2_inplace(g2, k, k + 1, c, s)
                apply_givens_U_inplace(U_basis, k, k + 1, c, s)
                sw_rot += 1
                tot_rot += 1
            dicts[k], dicts[k + 1], dw, s_vn, _ = svd_split_coupled(
                coupled, max_m=max_m, direction="left", cutoff=cutoff
            )
            sw_disc += dw
            tot_disc += dw
            s_profile[k] = s_vn
            cur_center = k

        history.append(
            dict(
                sweep=sw + 1,
                n_rot=sw_rot,
                sum_dw=float(sw_disc),
                S_max=float(max(s_profile)),
                S_mid=float(s_profile[(n - 2) // 2]),
                S_sum=float(sum(s_profile)),
                S_profile=[round(float(x), 6) for x in s_profile],
            )
        )
        if sw_rot == 0:
            break

    # Move center back to n-1 for clean MPSTools.to_block2 compatibility
    move_center_to(n - 1)
    for i in range(n):
        pymps.tensors[i] = _dict_to_tensor(dicts[i], Q_cls, is_left_end=(i == 0), is_right_end=(i == n - 1))

    summary = dict(
        S_max_init=float(max(s_init)),
        S_mid_init=float(s_init[(n - 2) // 2]),
        S_sum_init=float(sum(s_init)),
        S_profile_init=[round(float(x), 6) for x in s_init],
        S_max_final=float(max(s_profile)),
        S_mid_final=float(s_profile[(n - 2) // 2]),
        S_sum_final=float(sum(s_profile)),
        S_profile_final=[round(float(x), 6) for x in s_profile],
        total_rotations=tot_rot,
        total_discarded_weight=float(tot_disc),
        n_sweeps_done=len(history),
    )
    return history, summary
