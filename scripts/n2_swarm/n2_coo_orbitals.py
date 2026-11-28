"""D2h-preserving Core-Optimized Orbitals (COO, arXiv:2605.22977) for N2 cc-pVDZ (Milestone 4).

Optimizes a strictly D2h-block-diagonal orthogonal orbital rotation `U = U0 @ exp(kappa)`
to minimize the variational energy of a compact spin-complete core subspace `C` (`D ~ 1k-4k` dets),
preserving N2's universal 8-irrep orbital ordering (`UNIVERSAL_ORBSYM`) so VGSQD cross-geometry
sample reuse (`arXiv:2610.38701`) remains 1-to-1 aligned across all 9 geometries!

Uses exact analytical generalized-Fock orbital gradients:
    F[p, q] = sum_r D1[p, r] h1[q, r] + sum_{r,s,t} D2[p, r, s, t] g2[q, r, s, t]
    dE / d kappa[p, q] = 2 * (F[q, p] - F[p, q])   for p < q in the same D2h irrep
with BFGS/L-BFGS-B line search and finite-difference gradient verification.
Strictly deployable (`lane = "deployable"`, uses ONLY Hamiltonian integrals + compact SCI core).
"""
from __future__ import annotations

import numpy as np
from scipy.linalg import expm
from scipy.optimize import minimize


def d2h_kappa_pairs(orbsym: list[int], freeze_core: tuple[int, ...] = ()) -> list[tuple[int, int]]:
    """Return all (p < q) orbital pairs sharing the same D2h irrep (excluding frozen core)."""
    frozen = set(freeze_core)
    pairs: list[tuple[int, int]] = []
    n = len(orbsym)
    for p in range(n):
        if p in frozen:
            continue
        for q in range(p + 1, n):
            if q in frozen:
                continue
            if orbsym[p] == orbsym[q]:
                pairs.append((p, q))
    return pairs


def unpack_kappa(theta: np.ndarray, pairs: list[tuple[int, int]], norb: int) -> np.ndarray:
    K = np.zeros((norb, norb), dtype=np.float64)
    for k, (p, q) in enumerate(pairs):
        K[p, q] = theta[k]
        K[q, p] = -theta[k]
    return K


def rotate_integrals(h1: np.ndarray, g2: np.ndarray, U: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Transform (h1, g2) in chemist notation by orthogonal U: h1' = U^T h1 U, g2' = U^4 g2."""
    h1_r = U.T @ h1 @ U
    t1 = np.tensordot(g2, U, axes=([0], [0]))
    t2 = np.tensordot(t1, U, axes=([0], [0]))
    t3 = np.tensordot(t2, U, axes=([0], [0]))
    g2_r = np.tensordot(t3, U, axes=([0], [0]))
    return h1_r, g2_r


def orbital_energy_and_grad(
    h1: np.ndarray,
    g2: np.ndarray,
    ecore: float,
    rdm1: np.ndarray,
    rdm2: np.ndarray,
    pairs: list[tuple[int, int]],
) -> tuple[float, np.ndarray]:
    """Compute exact CI energy and analytical gradient dE / d kappa_{pq} at kappa = 0.

    Conventions (chemist notation, spin-summed):
      E = ecore + sum_{p,q} h1[p,q] rdm1[p,q] + 0.5 * sum_{p,q,r,s} g2[p,q,r,s] rdm2[p,q,r,s]
      U(kappa) = exp(kappa) with kappa^T = -kappa, h1' = U^T h1 U.
    """
    # Generalized Fock matrix F[p, q] = sum_r rdm1[p, r] h1[q, r] + sum_{r,s,t} rdm2[p, r, s, t] g2[q, r, s, t]
    F = rdm1 @ h1.T + np.einsum("prst,qrst->pq", rdm2, g2, optimize=True)
    # Using symmetry of rdm1/h1 and rdm2/g2:
    # E = ecore + tr(rdm1 h1) + 0.5 sum g2*rdm2
    e_val = float(ecore + np.sum(h1 * rdm1) + 0.5 * np.sum(g2 * rdm2))
    # First-order variation under h1' = (I - kappa) h1 (I + kappa):
    # dE = 2 * sum_{p<q} kappa_{pq} * (F[q, p] - F[p, q])
    grad = np.array([2.0 * (F[q, p] - F[p, q]) for p, q in pairs], dtype=np.float64)
    return e_val, grad


def verify_orbital_gradient_fd(
    h1: np.ndarray,
    g2: np.ndarray,
    ecore: float,
    rdm1: np.ndarray,
    rdm2: np.ndarray,
    pairs: list[tuple[int, int]],
    eps: float = 1e-6,
) -> float:
    """Verify analytical orbital gradient against central finite differences (Gate check)."""
    norb = h1.shape[0]
    _, g_ana = orbital_energy_and_grad(h1, g2, ecore, rdm1, rdm2, pairs)
    g_fd = np.zeros_like(g_ana)
    for k in range(len(pairs)):
        th_p = np.zeros(len(pairs), dtype=np.float64)
        th_p[k] = eps
        Up = expm(unpack_kappa(th_p, pairs, norb))
        h1p, g2p = rotate_integrals(h1, g2, Up)
        ep = float(ecore + np.sum(h1p * rdm1) + 0.5 * np.sum(g2p * rdm2))

        th_m = np.zeros(len(pairs), dtype=np.float64)
        th_m[k] = -eps
        Um = expm(unpack_kappa(th_m, pairs, norb))
        h1m, g2m = rotate_integrals(h1, g2, Um)
        em = float(ecore + np.sum(h1m * rdm1) + 0.5 * np.sum(g2m * rdm2))
        g_fd[k] = (ep - em) / (2.0 * eps)
    return float(np.max(np.abs(g_ana - g_fd)))


def compute_spin_summed_rdm12_from_product_ci(
    S: np.ndarray,
    C: np.ndarray,
    norb: int,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute exact spin-summed 1-RDM and chemist-notation 2-RDM from a compact K x K CI matrix C.

    Intended for compact core subspaces (K <= 120, D <= 14,400) inside COO macro-iterations.
    Uses PySCF `fci.direct_spin1.make_rdm12s` via exact sparse-to-selected contraction or
    direct Slater-Condon evaluation on non-zero determinants `|c| > 1e-12`.
    """
    from pyscf.fci import cistring

    # Exact Slater-Condon 1-RDM & 2-RDM for general CI vector on compact core subspace
    # Use PySCF's exact selected-CI rdm12 (`pyscf.fci.selected_ci.make_rdm12`)!
    from pyscf.fci import selected_ci

    nz_i, nz_j = np.where(np.abs(C) > 1e-13)
    # Build compressed unique alpha/beta lists & CI matrix for selected_ci
    ua_idx, inv_a = np.unique(nz_i, return_inverse=True)
    ub_idx, inv_b = np.unique(nz_j, return_inverse=True)
    strs_a = np.asarray(S[ua_idx], dtype=np.int64)
    strs_b = np.asarray(S[ub_idx], dtype=np.int64)
    ci_sub = np.zeros((len(strs_a), len(strs_b)), dtype=np.float64)
    ci_sub[inv_a, inv_b] = C[nz_i, nz_j]
    ci_sub /= np.linalg.norm(ci_sub)
    # Attach `_strs` tuple expected by PySCF `selected_ci`
    ci_obj = selected_ci._as_SCIvector(ci_sub, (strs_a, strs_b))
    nelec = (int(bin(int(strs_a[0])).count("1")), int(bin(int(strs_b[0])).count("1")))
    rdm1, rdm2 = selected_ci.SelectedCI().make_rdm12(ci_obj, norb, nelec)
    return np.asarray(rdm1, dtype=np.float64), np.asarray(rdm2, dtype=np.float64)


def optimize_orbitals_for_fixed_rdms(
    h1: np.ndarray,
    g2: np.ndarray,
    ecore: float,
    rdm1: np.ndarray,
    rdm2: np.ndarray,
    orbsym: list[int],
    *,
    freeze_core: tuple[int, ...] = (0, 15),
    maxiter: int = 25,
    max_step: float = 0.25,
) -> tuple[np.ndarray, float, dict]:
    """One COO micro-optimization step: minimize E(U^T H U; fixed rdm1, rdm2) over D2h-block U = exp(kappa)."""
    norb = h1.shape[0]
    pairs = d2h_kappa_pairs(orbsym, freeze_core=freeze_core)
    e0, g0 = orbital_energy_and_grad(h1, g2, ecore, rdm1, rdm2, pairs)

    def fun_and_grad(theta: np.ndarray) -> tuple[float, np.ndarray]:
        U = expm(unpack_kappa(theta, pairs, norb))
        h1_r, g2_r = rotate_integrals(h1, g2, U)
        e_r, g_loc = orbital_energy_and_grad(h1_r, g2_r, ecore, rdm1, rdm2, pairs)
        # Note: g_loc is exact gradient at U in tangent coordinates; very accurate near theta=0
        return e_r, g_loc

    bounds = [(-max_step, max_step)] * len(pairs)
    res = minimize(
        fun_and_grad,
        np.zeros(len(pairs), dtype=np.float64),
        method="L-BFGS-B",
        jac=True,
        bounds=bounds,
        options={"maxiter": maxiter, "ftol": 1e-11, "gtol": 1e-7},
    )
    U_step = expm(unpack_kappa(res.x, pairs, norb))
    # Polar re-orthogonalize to machine precision
    u_s, _, vt_s = np.linalg.svd(U_step)
    U_step = u_s @ vt_s
    h1_f, g2_f = rotate_integrals(h1, g2, U_step)
    e_final = float(ecore + np.sum(h1_f * rdm1) + 0.5 * np.sum(g2_f * rdm2))
    if e_final > e0:
        return np.eye(norb, dtype=np.float64), e0, {
            "accepted": False,
            "e_before": e0,
            "e_after": e0,
            "grad_norm_0": float(np.linalg.norm(g0)),
            "n_params": len(pairs),
        }
    return U_step, e_final, {
        "accepted": True,
        "e_before": e0,
        "e_after": e_final,
        "delta_eh": e_final - e0,
        "grad_norm_0": float(np.linalg.norm(g0)),
        "max_theta": float(np.max(np.abs(res.x))) if len(res.x) else 0.0,
        "nit": int(res.nit),
        "n_params": len(pairs),
    }
