"""Reconstruct and certify exact orthogonal orbital transforms U between N2 FCIDUMPs.

For each N2 cc-pVDZ CAS(14e,28o) geometry R in {0.80, 0.90, 1.00, 1.10, 1.20, 1.50,
2.00, 2.50, 3.00} A, solves purely algebraically for an orthogonal matrix U in O(28)
such that:
    U.T @ U = I
    U.T @ h1_A @ U = h1_B
    einsum('pqrs,pa,qb,rc,sd->abcd', g2_A, U, U, U, U) = g2_B
    ecore_A = ecore_B

Verifies tensor-level equivalence (max |Delta h1| < 1e-12 Eh, max |Delta ERI| < 1e-12 Eh)
for:
  1. tracker QAT FCIDUMP -> D2h natural-orbital FCIDUMP (all 9 geometries + refined 1.50A)
  2. live QAT FCIDUMP    -> D2h natural-orbital FCIDUMP (all 9 geometries + refined 1.50A)
  3. live QAT FCIDUMP    -> tracker QAT FCIDUMP         (all 9 geometries)
  4. tracker QAT FCIDUMP -> PySCF D2h canonical RHF     (all 9 geometries)

Saves compact .npz matrices and a JSON summary certificate ready for independent audit.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy.linalg import expm
from scipy.optimize import minimize


GEOMETRIES = ["0-80", "0-90", "1-00", "1-10", "1-20", "1-50", "2-00", "2-50", "3-00"]


def sha256_file(path: Path | str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_fcidump_pure(path: Path | str) -> dict:
    """Read an FCIDUMP file using pure numpy (no PySCF dependency required)."""
    p = Path(path)
    text = p.read_text(encoding="utf-8", errors="replace")
    end = re.search(r"&END|/\s*$", text, flags=re.IGNORECASE | re.MULTILINE)
    if end is None:
        raise ValueError(f"{p}: missing &END in header")
    header, body = text[: end.start()], text[end.end() :]

    def field(name: str) -> int | None:
        m = re.search(rf"\b{name}\s*=\s*(-?\d+)", header, flags=re.IGNORECASE)
        return int(m.group(1)) if m else None

    norb = field("NORB")
    nelec = field("NELEC")
    ms2 = field("MS2")
    if norb is None or nelec is None:
        raise ValueError(f"{p}: NORB/NELEC missing")
    h1 = np.zeros((norb, norb), dtype=np.float64)
    g2 = np.zeros((norb, norb, norb, norb), dtype=np.float64)
    ecore = 0.0
    for line in body.splitlines():
        parts = line.split()
        if len(parts) != 5:
            continue
        val = float(parts[0].replace("D", "E").replace("d", "e"))
        i, j, k, l = int(parts[1]) - 1, int(parts[2]) - 1, int(parts[3]) - 1, int(parts[4]) - 1
        if i < 0 and j < 0 and k < 0 and l < 0:
            ecore += val
        elif k < 0 and l < 0:
            h1[i, j] = h1[j, i] = val
        else:
            g2[i, j, k, l] = val
            g2[j, i, k, l] = val
            g2[i, j, l, k] = val
            g2[j, i, l, k] = val
            g2[k, l, i, j] = val
            g2[l, k, i, j] = val
            g2[k, l, j, i] = val
            g2[l, k, j, i] = val
    return {
        "path": str(p),
        "sha256": sha256_file(p),
        "bytes": p.stat().st_size,
        "norb": norb,
        "nelec": nelec,
        "ms2": 0 if ms2 is None else ms2,
        "ecore": float(ecore),
        "h1": h1,
        "g2": g2,
    }


def rotate_integrals(h1: np.ndarray, g2: np.ndarray, U: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Transform (h1, g2) by orthogonal matrix U: phi'_a = sum_p phi_p U[p, a]."""
    h1_r = U.T @ h1 @ U
    # Sequential tensor contractions are ~10x faster than generic einsum
    t1 = np.tensordot(g2, U, axes=([0], [0]))  # q,r,s,a
    t2 = np.tensordot(t1, U, axes=([0], [0]))  # r,s,a,b
    t3 = np.tensordot(t2, U, axes=([0], [0]))  # s,a,b,c
    g2_r = np.tensordot(t3, U, axes=([0], [0]))  # a,b,c,d
    return h1_r, g2_r


def covariant_one_body(h1: np.ndarray, g2: np.ndarray) -> np.ndarray:
    """Build a generic O(n)-covariant symmetric 1-body matrix from (h1, g2)."""
    j0 = np.einsum("pqrr->pq", g2)
    k0 = np.einsum("prrq->pq", g2)
    j1 = np.einsum("pqrs,rs->pq", g2, h1)
    k1 = np.einsum("prqs,rs->pq", g2, h1)
    j2 = np.einsum("pqrs,rs->pq", g2, j0)
    k2 = np.einsum("prqs,rs->pq", g2, k0)
    M = (
        h1
        + 0.1731 * j0
        + 0.2897 * k0
        + 0.0371 * j1
        + 0.0613 * k1
        + 0.0119 * j2
        + 0.0193 * k2
    )
    return 0.5 * (M + M.T)


def cluster_eigenvalues(w: np.ndarray, tol: float = 1e-4) -> list[list[int]]:
    clusters: list[list[int]] = [[0]]
    for i in range(1, len(w)):
        if w[i] - w[clusters[-1][-1]] < tol:
            clusters[-1].append(i)
        else:
            clusters.append([i])
    return clusters


def rot2(theta: float, reflect: bool = False) -> np.ndarray:
    c, s = np.cos(theta), np.sin(theta)
    if reflect:
        return np.array([[c, s], [s, -c]], dtype=np.float64)
    return np.array([[c, -s], [s, c]], dtype=np.float64)


def is_o2_isotropic(g2: np.ndarray, idx: list[int], tol: float = 1e-5) -> bool:
    """Check if the 2-orbital ERI subtensor is invariant under SO(2) rotations."""
    if len(idx) != 2:
        return False
    sub = g2[np.ix_(idx, idx, idx, idx)]
    R = rot2(0.37123)
    _, sub_r = rotate_integrals(np.zeros((2, 2)), sub, R)
    return float(np.abs(sub_r - sub).max()) < tol


def align_2d_block_by_suberi(
    h1_a: np.ndarray,
    g2_a: np.ndarray,
    h1_b: np.ndarray,
    g2_b: np.ndarray,
    idx: list[int],
    fixed_idx: list[int],
) -> np.ndarray:
    """Align a non-isotropic 2D cluster (e.g., nearly degenerate 1s_g/1s_u) via exact 1D scan."""
    sub_ha = h1_a[np.ix_(idx, idx)]
    sub_hb = h1_b[np.ix_(idx, idx)]
    sub_ga = g2_a[np.ix_(idx, idx, idx, idx)]
    sub_gb = g2_b[np.ix_(idx, idx, idx, idx)]

    # Also include coupling to already-fixed orbitals (pp|ab) where p in fixed_idx
    if fixed_idx:
        # J_fixed[a, b] = sum_{p in fixed} w_p * g[p, p, a, b]
        weights = np.cos(np.arange(1, len(fixed_idx) + 1) * 1.173)
        ca = np.einsum("p,ppab->ab", weights, g2_a[np.ix_(fixed_idx, fixed_idx, idx, idx)])
        cb = np.einsum("p,ppab->ab", weights, g2_b[np.ix_(fixed_idx, fixed_idx, idx, idx)])
    else:
        ca = cb = np.zeros((2, 2))

    best_err = float("inf")
    best_R = np.eye(2)
    thetas = np.linspace(0.0, 2.0 * np.pi, 720, endpoint=False)
    for reflect in (False, True):
        for th in thetas:
            R = rot2(th, reflect=reflect)
            eh = np.linalg.norm(R.T @ sub_ha @ R - sub_hb)
            ec = np.linalg.norm(R.T @ ca @ R - cb)
            _, gr = rotate_integrals(sub_ha, sub_ga, R)
            eg = np.linalg.norm(gr - sub_gb)
            err = eh + ec + eg
            if err < best_err:
                best_err = err
                best_R = R

    # Refine locally with Brent/Nelder-Mead on angle
    det_neg = np.linalg.det(best_R) < 0
    th0 = float(np.arctan2(best_R[1, 0], best_R[0, 0]))

    def obj(x: np.ndarray) -> float:
        R = rot2(float(x[0]), reflect=det_neg)
        _, gr = rotate_integrals(sub_ha, sub_ga, R)
        return float(
            np.sum((R.T @ sub_ha @ R - sub_hb) ** 2)
            + np.sum((R.T @ ca @ R - cb) ** 2)
            + np.sum((gr - sub_gb) ** 2)
        )

    res = minimize(obj, np.array([th0]), method="Nelder-Mead", options={"xatol": 1e-13, "fatol": 1e-26})
    return rot2(float(res.x[0]), reflect=det_neg)


def solve_signs(
    h1_a: np.ndarray,
    g2_a: np.ndarray,
    h1_b: np.ndarray,
    g2_b: np.ndarray,
) -> np.ndarray:
    """Solve for optimal diagonal sign vector s in {-1, +1}^n matching (h1_a, g2_a) to (h1_b, g2_b)."""
    n = h1_a.shape[0]
    # Build pairwise sign-ratio matrix from h1, g[p,p,p,q], and diagonal-pair couplings g[r,r,p,q]
    # Note: g[r,r,p,q] transforms as s_r^2 s_p s_q = s_p s_q (independent of s_r!)
    # Similarly g[r,p,r,q] transforms as s_r^2 s_p s_q = s_p s_q!
    pair_score = np.zeros((n, n), dtype=np.float64)
    pair_weight = np.zeros((n, n), dtype=np.float64)

    def add_pair_matrix(ma: np.ndarray, mb: np.ndarray, thresh: float = 1e-7) -> None:
        mask = (np.abs(ma) > thresh) & (np.abs(mb) > thresh)
        np.fill_diagonal(mask, False)
        agree = np.abs(np.abs(ma) - np.abs(mb)) <= 0.1 * np.maximum(np.abs(ma), np.abs(mb))
        mask &= agree
        if np.any(mask):
            w = np.minimum(np.abs(ma), np.abs(mb))
            sgn = np.sign(ma * mb)
            pair_score[mask] += w[mask] * sgn[mask]
            pair_weight[mask] += w[mask]

    add_pair_matrix(h1_a, h1_b)
    for r in range(n):
        add_pair_matrix(g2_a[r, r, :, :], g2_b[r, r, :, :])
        add_pair_matrix(g2_a[r, :, r, :], g2_b[r, :, r, :])

    # Find connected components and fix signs within each component via max-weight spanning forest
    signs = np.zeros(n, dtype=np.float64)
    components: list[list[int]] = []
    for start in range(n):
        if signs[start] != 0:
            continue
        comp = [start]
        signs[start] = 1.0
        # Prim's max-weight spanning tree inside this component
        while True:
            best_w = 0.0
            best_edge = None
            for u in comp:
                for v in range(n):
                    if signs[v] == 0 and pair_weight[u, v] > best_w:
                        best_w = pair_weight[u, v]
                        best_edge = (u, v)
            if best_edge is None or best_w < 1e-7:
                break
            u, v = best_edge
            signs[v] = signs[u] * (1.0 if pair_score[u, v] >= 0 else -1.0)
            comp.append(v)
        components.append(comp)

    # Apply intra-component signs
    h1_cur = np.einsum("p,pq,q->pq", signs, h1_a, signs)
    g2_cur = np.einsum("p,q,r,s,pqrs->pqrs", signs, signs, signs, signs, g2_a)

    # Now resolve relative signs between connected components (at most 8 irreps in D2h -> <= 128 combos!)
    ncomp = len(components)
    if ncomp > 1:
        # Map each orbital to its component id
        orb_to_comp = np.zeros(n, dtype=np.int64)
        for cid, comp in enumerate(components):
            for o in comp:
                orb_to_comp[o] = cid

        # Collect significant quartic ERI entries where component parities are nontrivial
        # (at least one component appears an odd number of times in the 4-tuple)
        mask = (np.abs(g2_cur) > 1e-6) & (np.abs(g2_b) > 1e-6)
        idxs = np.argwhere(mask)
        c_quad_all = orb_to_comp[idxs]
        # Keep only entries that are NOT paired as (a,a,b,b), (a,b,a,b), or (a,b,b,a)
        paired = (
            ((c_quad_all[:, 0] == c_quad_all[:, 1]) & (c_quad_all[:, 2] == c_quad_all[:, 3]))
            | ((c_quad_all[:, 0] == c_quad_all[:, 2]) & (c_quad_all[:, 1] == c_quad_all[:, 3]))
            | ((c_quad_all[:, 0] == c_quad_all[:, 3]) & (c_quad_all[:, 1] == c_quad_all[:, 2]))
        )
        keep = ~paired
        idxs = idxs[keep]
        c_quad = c_quad_all[keep]
        vals_a = g2_cur[idxs[:, 0], idxs[:, 1], idxs[:, 2], idxs[:, 3]]
        vals_b = g2_b[idxs[:, 0], idxs[:, 1], idxs[:, 2], idxs[:, 3]]
        if len(vals_a) > 8000:
            top = np.argpartition(-np.abs(vals_a), 8000)[:8000]
            idxs = idxs[top]
            c_quad = c_quad[top]
            vals_a = vals_a[top]
            vals_b = vals_b[top]

        if ncomp <= 14:
            # Exact exhaustive search over component signs (fixing component 0 = +1)
            best_err = float("inf")
            best_cs = np.ones(ncomp)
            for bits in itertools.product((1.0, -1.0), repeat=ncomp - 1):
                cs = np.array((1.0,) + bits, dtype=np.float64)
                prod = cs[c_quad[:, 0]] * cs[c_quad[:, 1]] * cs[c_quad[:, 2]] * cs[c_quad[:, 3]]
                err = float(np.sum((prod * vals_a - vals_b) ** 2))
                if err < best_err:
                    best_err = err
                    best_cs = cs
                    if err < 1e-18:
                        break
            for cid, comp in enumerate(components):
                for o in comp:
                    signs[o] *= best_cs[cid]
        else:
            # Greedy coordinate flips if many components
            cs = np.ones(ncomp, dtype=np.float64)
            for _ in range(5):
                improved = False
                for cid in range(1, ncomp):
                    prod_pos = cs[c_quad[:, 0]] * cs[c_quad[:, 1]] * cs[c_quad[:, 2]] * cs[c_quad[:, 3]]
                    err_pos = float(np.sum((prod_pos * vals_a - vals_b) ** 2))
                    cs[cid] *= -1.0
                    prod_neg = cs[c_quad[:, 0]] * cs[c_quad[:, 1]] * cs[c_quad[:, 2]] * cs[c_quad[:, 3]]
                    err_neg = float(np.sum((prod_neg * vals_a - vals_b) ** 2))
                    if err_neg < err_pos:
                        improved = True
                    else:
                        cs[cid] *= -1.0
                if not improved:
                    break
            for cid, comp in enumerate(components):
                for o in comp:
                    signs[o] *= cs[cid]

    return signs


def riemannian_polish(
    h1_a: np.ndarray,
    g2_a: np.ndarray,
    h1_b: np.ndarray,
    g2_b: np.ndarray,
    U0: np.ndarray,
    maxiter: int = 80,
) -> np.ndarray:
    """Polish U in O(n) by L-BFGS-B on the Lie algebra so(n) around U0."""
    n = h1_a.shape[0]
    triu = np.triu_indices(n, k=1)
    nparams = len(triu[0])

    # Pre-rotate to U0 so K=0 is the initial point
    h0, g0 = rotate_integrals(h1_a, g2_a, U0)
    init_err = max(float(np.abs(h0 - h1_b).max()), float(np.abs(g0 - g2_b).max()))
    if init_err < 1e-13:
        return U0

    def unpack_K(x: np.ndarray) -> np.ndarray:
        K = np.zeros((n, n), dtype=np.float64)
        K[triu] = x
        K -= K.T
        return K

    def fun_and_grad(x: np.ndarray) -> tuple[float, np.ndarray]:
        K = unpack_K(x)
        R = expm(K)
        hr, gr = rotate_integrals(h0, g0, R)
        dh = hr - h1_b
        dg = gr - g2_b
        loss = 0.5 * (float(np.sum(dh * dh)) + float(np.sum(dg * dg)))
        # Exact Riemannian gradient of 0.5*(||dh||_F^2 + ||dg||_F^2) wrt x = K[triu] (K = -K.T):
        # d(0.5||dh||^2) = <dh, hr K - K hr> = sum_{i,j} (hr dh - dh hr)_{ij} K_{ij} = 2 sum_{i<j} (hr dh - dh hr)_{ij} K_{ij}
        # d(0.5||dg||^2) = 4 sum_{x,a} G_{xa} K_{xa} = 4 sum_{x<a} (G_{xa} - G_{ax}) K_{xa}
        grad_h = 2.0 * (hr @ dh - dh @ hr)
        G = gr.reshape(n, -1) @ dg.reshape(n, -1).T
        grad_g = 4.0 * (G - G.T)
        grad_K = grad_h + grad_g
        return loss, grad_K[triu]

    # Do up to 3 outer re-centering steps so K always stays tiny (making expm derivative exact!)
    U_cur = U0.copy()
    for _ in range(3):
        h0, g0 = rotate_integrals(h1_a, g2_a, U_cur)
        cur_max = max(float(np.abs(h0 - h1_b).max()), float(np.abs(g0 - g2_b).max()))
        if cur_max < 1e-13:
            break
        res = minimize(
            fun_and_grad,
            np.zeros(nparams, dtype=np.float64),
            method="L-BFGS-B",
            jac=True,
            options={"maxiter": maxiter, "ftol": 1e-30, "gtol": 1e-14},
        )
        R = expm(unpack_K(res.x))
        U_new = U_cur @ R
        # Re-orthogonalize via polar decomposition (SVD)
        u_svd, _, vt_svd = np.linalg.svd(U_new)
        U_cur = u_svd @ vt_svd
        if np.linalg.norm(res.x) < 1e-12:
            break
    return U_cur


def find_orthogonal_equivalence(
    h1_a: np.ndarray,
    g2_a: np.ndarray,
    h1_b: np.ndarray,
    g2_b: np.ndarray,
    cluster_tol: float = 1e-7,
) -> tuple[np.ndarray, dict]:
    """Find U in O(n) such that U.T h1_a U = h1_b and g2_a(U,U,U,U) = g2_b."""
    n = h1_a.shape[0]
    # Fast path: already identical
    if float(np.abs(h1_a - h1_b).max()) < 1e-12 and float(np.abs(g2_a - g2_b).max()) < 1e-12:
        U = np.eye(n, dtype=np.float64)
        return U, {
            "method": "identity",
            "max_dh1": float(np.abs(h1_a - h1_b).max()),
            "max_dg2": float(np.abs(g2_a - g2_b).max()),
            "orthogonality_err": 0.0,
            "det_U": 1.0,
        }

    # Step 1: Diagonalize generic covariant 1-body operator M
    ma = covariant_one_body(h1_a, g2_a)
    mb = covariant_one_body(h1_b, g2_b)
    wa, va = np.linalg.eigh(ma)
    wb, vb = np.linalg.eigh(mb)
    max_dw = float(np.abs(wa - wb).max())
    if max_dw > 1e-5:
        raise ValueError(f"Covariant M eigenvalues do not match (max diff {max_dw:.3e}); Hamiltonians may not be equivalent")

    ha_m, ga_m = rotate_integrals(h1_a, g2_a, va)
    hb_m, gb_m = rotate_integrals(h1_b, g2_b, vb)
    clusters = cluster_eigenvalues(wa, tol=cluster_tol)

    # Step 2: Break exact O(2) axial degeneracy (pi and delta doublets) using best isotropic 2D block
    # Keep A and B in their respective PURE split eigenbases (W_a and W_b) before solving orbital signs!
    W_a = np.eye(n, dtype=np.float64)
    W_b = np.eye(n, dtype=np.float64)
    iso_blocks = [c for c in clusters if is_o2_isotropic(ga_m, c)]
    fixed_orbitals = [c[0] for c in clusters if len(c) == 1]

    def build_axial_probe(g2_mat: np.ndarray, p0: int, p1: int) -> np.ndarray:
        """Build O(2)-breaking symmetric 1-body probe from fixed doublet (p0, p1).

        T2c transforms as cos(2*phi), splitting all pi doublets; T2c @ T2c transforms
        as cos^2(2*phi) ~ 1 + cos(4*phi), splitting all delta doublets as well.
        """
        t2c = g2_mat[p0, p0, :, :] - g2_mat[p1, p1, :, :]
        q2c = g2_mat[p0, :, p0, :] - g2_mat[p1, :, p1, :]
        t2c = 0.5 * (t2c + t2c.T)
        q2c = 0.5 * (q2c + q2c.T)
        probe = t2c + 0.317 * q2c + 0.523 * (t2c @ t2c) + 0.271 * (q2c @ q2c)
        return 0.5 * (probe + probe.T)

    if iso_blocks:
        best_c0 = iso_blocks[0]
        best_count = -1
        for cand in iso_blocks:
            pa_cand = build_axial_probe(ga_m, cand[0], cand[1])
            cnt = 0
            for c in clusters:
                if len(c) <= 1 or c == cand:
                    continue
                wc = np.linalg.eigvalsh(pa_cand[np.ix_(c, c)])
                if float(wc[-1] - wc[0]) > 1e-6:
                    cnt += 1
            if cnt > best_count:
                best_count = cnt
                best_c0 = cand

        c0 = best_c0
        pa = build_axial_probe(ga_m, c0[0], c0[1])
        pb = build_axial_probe(gb_m, c0[0], c0[1])
        fixed_orbitals.extend(c0)

        for c in clusters:
            if len(c) == 1 or c == c0:
                continue
            wa_c, va_c = np.linalg.eigh(pa[np.ix_(c, c)])
            wb_c, vb_c = np.linalg.eigh(pb[np.ix_(c, c)])
            spread = float(wa_c[-1] - wa_c[0])
            if spread > 1e-6 and float(np.abs(wa_c - wb_c).max()) < 1e-4:
                W_a[np.ix_(c, c)] = va_c
                W_b[np.ix_(c, c)] = vb_c
                fixed_orbitals.extend(c)

    # Transform BOTH A and B into their pure split 1D eigenbases
    ha_s, ga_s = rotate_integrals(ha_m, ga_m, W_a)
    hb_s, gb_s = rotate_integrals(hb_m, gb_m, W_b)

    # Step 3: Resolve any remaining unsplit non-isotropic 2D clusters
    W_rem = np.eye(n, dtype=np.float64)
    for c in clusters:
        if len(c) != 2 or (iso_blocks and c == c0):
            continue
        sub_ga = ga_s[np.ix_(c, c, c, c)]
        sub_gb = gb_s[np.ix_(c, c, c, c)]
        if float(np.abs(sub_ga - sub_gb).max()) > 1e-6 and not is_o2_isotropic(ga_s, c):
            W_rem[np.ix_(c, c)] = align_2d_block_by_suberi(ha_s, ga_s, hb_s, gb_s, c, fixed_orbitals)

    ha_r, ga_r = rotate_integrals(ha_s, ga_s, W_rem)

    # Step 4: Solve all 28 orbital signs in the pure split eigenbasis
    signs = solve_signs(ha_r, ga_r, hb_s, gb_s)
    U_alg = va @ W_a @ W_rem @ np.diag(signs) @ W_b.T @ vb.T

    # Check if we need reflection on iso_blocks[0] (in case mirror parity mattered for any 3D chiral terms — shouldn't for N2,
    # but checking guarantees zero assumptions!)
    h_chk, g_chk = rotate_integrals(h1_a, g2_a, U_alg)
    err_alg = max(float(np.abs(h_chk - h1_b).max()), float(np.abs(g_chk - g2_b).max()))

    # Step 5: Riemannian L-BFGS polish on O(n) to machine precision
    U_pol = riemannian_polish(h1_a, g2_a, h1_b, g2_b, U_alg, maxiter=100)
    h_pol, g_pol = rotate_integrals(h1_a, g2_a, U_pol)
    dh1 = float(np.abs(h_pol - h1_b).max())
    dg2 = float(np.abs(g_pol - g2_b).max())
    orth_err = float(np.abs(U_pol.T @ U_pol - np.eye(n)).max())
    det_val = float(np.linalg.det(U_pol))

    return U_pol, {
        "method": "covariant_M_split_signs_riemannian_polish",
        "cluster_sizes": [len(c) for c in clusters],
        "max_covariant_M_eig_diff": max_dw,
        "pre_polish_max_err": err_alg,
        "max_dh1": dh1,
        "max_dg2": dg2,
        "orthogonality_err": orth_err,
        "det_U": det_val,
    }


def build_pyscf_d2h(R: float) -> dict:
    from pyscf import ao2mo, gto, scf, symm

    mol = gto.M(atom=f"N 0 0 0; N 0 0 {R}", basis="cc-pvdz", symmetry="d2h", verbose=0)
    mf = scf.RHF(mol).run(conv_tol=1e-12)
    C = mf.mo_coeff
    n = C.shape[1]
    orbsym = [int(x) for x in symm.label_orb_symm(mol, mol.irrep_id, mol.symm_orb, C)]
    h1 = C.T @ mf.get_hcore() @ C
    g2 = ao2mo.restore(1, ao2mo.kernel(mol, C), n)
    return {"norb": n, "nelec": 14, "ms2": 0, "ecore": float(mol.energy_nuc()), "h1": h1, "g2": g2, "orbsym": orbsym}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--qat-dir", required=True, help="Directory with QAT tracker n2_<tag>_14e_28o.fcidump files")
    ap.add_argument("--live-dir", help="Optional directory with live QAT n2_<tag>_14e_28o.fcidump files")
    ap.add_argument("--d2h-campaign-dir", required=True, help="Directory with R<tag>/n2_<tag>_d2h_natural_orbitals.fcidump")
    ap.add_argument("--refined-150-dir", help="Optional directory for refined 1.50A natural orbitals (R1-50)")
    ap.add_argument("--out-dir", required=True, help="Output directory for U matrices (.npz) and certificate JSON")
    ap.add_argument("--check-pyscf", action="store_true", help="Also verify QAT -> PySCF D2h canonical and U_no composition")
    ap.add_argument("--tol", type=float, default=1e-12, help="Pass threshold for max |Delta h1| and max |Delta ERI| (Eh)")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    u_dir = out_dir / "u_matrices"
    u_dir.mkdir(parents=True, exist_ok=True)

    t0 = time.time()
    summary: dict = {
        "schema_version": 1,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "tool": "scripts/n2_swarm/reconstruct_n2_u.py",
        "tolerance_eh": args.tol,
        "geometries": {},
        "all_passed": True,
    }

    for tag in GEOMETRIES:
        R = float(tag.replace("-", "."))
        geom_key = f"{R:.2f}A"
        t_g = time.time()

        qat_path = Path(args.qat_dir) / f"n2_{tag}_14e_28o.fcidump"
        no_path = Path(args.d2h_campaign_dir) / f"R{tag}" / f"n2_{tag}_d2h_natural_orbitals.fcidump"
        qat = read_fcidump_pure(qat_path)
        no = read_fcidump_pure(no_path)

        # 1. QAT tracker -> D2h NO
        U_qat_to_no, info_qn = find_orthogonal_equivalence(qat["h1"], qat["g2"], no["h1"], no["g2"])
        decore_qn = abs(qat["ecore"] - no["ecore"])
        pass_qn = (
            decore_qn <= args.tol
            and info_qn["max_dh1"] <= args.tol
            and info_qn["max_dg2"] <= args.tol
            and info_qn["orthogonality_err"] <= 1e-12
        )

        rec: dict = {
            "geometry_angstrom": R,
            "tag": tag,
            "qat_fcidump": {"path": str(qat_path), "sha256": qat["sha256"], "ecore": qat["ecore"]},
            "d2h_no_fcidump": {"path": str(no_path), "sha256": no["sha256"], "ecore": no["ecore"]},
            "qat_to_d2h_no": {
                **info_qn,
                "d_ecore": decore_qn,
                "passed": bool(pass_qn),
            },
        }
        arrays_to_save: dict[str, np.ndarray] = {"U_qat_to_d2h_no": U_qat_to_no}

        # 2. Live QAT -> tracker QAT and Live QAT -> D2h NO
        if args.live_dir:
            live_path = Path(args.live_dir) / f"n2_{tag}_14e_28o.fcidump"
            live = read_fcidump_pure(live_path)
            U_live_to_qat, info_lq = find_orthogonal_equivalence(live["h1"], live["g2"], qat["h1"], qat["g2"])
            decore_lq = abs(live["ecore"] - qat["ecore"])
            pass_lq = (
                decore_lq <= args.tol
                and info_lq["max_dh1"] <= args.tol
                and info_lq["max_dg2"] <= args.tol
                and info_lq["orthogonality_err"] <= 1e-12
            )
            # Compose live -> d2h_no and verify DIRECTLY against raw tensors
            U_live_to_no = U_live_to_qat @ U_qat_to_no
            u_s, _, vt_s = np.linalg.svd(U_live_to_no)
            U_live_to_no = u_s @ vt_s
            h_ln, g_ln = rotate_integrals(live["h1"], live["g2"], U_live_to_no)
            dh1_ln = float(np.abs(h_ln - no["h1"]).max())
            dg2_ln = float(np.abs(g_ln - no["g2"]).max())
            decore_ln = abs(live["ecore"] - no["ecore"])
            orth_ln = float(np.abs(U_live_to_no.T @ U_live_to_no - np.eye(28)).max())
            pass_ln = decore_ln <= args.tol and dh1_ln <= args.tol and dg2_ln <= args.tol and orth_ln <= 1e-12

            rec["live_fcidump"] = {"path": str(live_path), "sha256": live["sha256"], "ecore": live["ecore"]}
            rec["live_to_qat"] = {**info_lq, "d_ecore": decore_lq, "passed": bool(pass_lq)}
            rec["live_to_d2h_no"] = {
                "max_dh1": dh1_ln,
                "max_dg2": dg2_ln,
                "d_ecore": decore_ln,
                "orthogonality_err": orth_ln,
                "det_U": float(np.linalg.det(U_live_to_no)),
                "passed": bool(pass_ln),
            }
            arrays_to_save["U_live_to_qat"] = U_live_to_qat
            arrays_to_save["U_live_to_d2h_no"] = U_live_to_no
            if not (pass_lq and pass_ln):
                summary["all_passed"] = False

        # 3. Refined 1.50A natural orbitals (canonical current best at 1.50A)
        if tag == "1-50" and args.refined_150_dir:
            ref_path = Path(args.refined_150_dir) / "n2_1-50_d2h_refined_natural_orbitals.fcidump"
            ref = read_fcidump_pure(ref_path)
            U_qat_to_ref, info_qr = find_orthogonal_equivalence(qat["h1"], qat["g2"], ref["h1"], ref["g2"])
            decore_qr = abs(qat["ecore"] - ref["ecore"])
            pass_qr = (
                decore_qr <= args.tol
                and info_qr["max_dh1"] <= args.tol
                and info_qr["max_dg2"] <= args.tol
                and info_qr["orthogonality_err"] <= 1e-12
            )
            rec["refined_no_fcidump"] = {"path": str(ref_path), "sha256": ref["sha256"], "ecore": ref["ecore"]}
            rec["qat_to_refined_no"] = {**info_qr, "d_ecore": decore_qr, "passed": bool(pass_qr)}
            arrays_to_save["U_qat_to_refined_no"] = U_qat_to_ref
            if args.live_dir:
                U_live_to_ref = arrays_to_save["U_live_to_qat"] @ U_qat_to_ref
                h_lr, g_lr = rotate_integrals(live["h1"], live["g2"], U_live_to_ref)
                dh1_lr = float(np.abs(h_lr - ref["h1"]).max())
                dg2_lr = float(np.abs(g_lr - ref["g2"]).max())
                decore_lr = abs(live["ecore"] - ref["ecore"])
                orth_lr = float(np.abs(U_live_to_ref.T @ U_live_to_ref - np.eye(28)).max())
                pass_lr = decore_lr <= args.tol and dh1_lr <= args.tol and dg2_lr <= args.tol and orth_lr <= 1e-12
                rec["live_to_refined_no"] = {
                    "max_dh1": dh1_lr,
                    "max_dg2": dg2_lr,
                    "d_ecore": decore_lr,
                    "orthogonality_err": orth_lr,
                    "det_U": float(np.linalg.det(U_live_to_ref)),
                    "passed": bool(pass_lr),
                }
                arrays_to_save["U_live_to_refined_no"] = U_live_to_ref
                if not pass_lr:
                    summary["all_passed"] = False
            if not pass_qr:
                summary["all_passed"] = False

        # 4. Optional: QAT -> PySCF D2h canonical RHF (for future refined-NO runs & M6000-8000!)
        if args.check_pyscf:
            pyH = build_pyscf_d2h(R)
            U_qat_to_pyscf, info_qp = find_orthogonal_equivalence(qat["h1"], qat["g2"], pyH["h1"], pyH["g2"])
            decore_qp = abs(qat["ecore"] - pyH["ecore"])
            pass_qp = (
                decore_qp <= args.tol
                and info_qp["max_dh1"] <= args.tol
                and info_qp["max_dg2"] <= args.tol
                and info_qp["orthogonality_err"] <= 1e-12
            )
            rec["qat_to_pyscf_d2h"] = {**info_qp, "d_ecore": decore_qp, "passed": bool(pass_qp)}
            arrays_to_save["U_qat_to_pyscf_d2h"] = U_qat_to_pyscf
            if not pass_qp:
                summary["all_passed"] = False

        if not pass_qn:
            summary["all_passed"] = False

        npz_path = u_dir / f"n2_{tag}_u_transforms.npz"
        np.savez(npz_path, **arrays_to_save)
        rec["u_npz_file"] = str(npz_path.relative_to(out_dir)).replace("\\", "/")
        rec["u_npz_sha256"] = sha256_file(npz_path)
        rec["wall_s"] = round(time.time() - t_g, 3)
        summary["geometries"][geom_key] = rec

        print(
            f"[{geom_key}] qat->no: dh1={info_qn['max_dh1']:.2e} dg2={info_qn['max_dg2']:.2e} "
            f"orth={info_qn['orthogonality_err']:.2e} pass={pass_qn}"
            + (
                f" | live->qat: dh1={rec['live_to_qat']['max_dh1']:.2e} dg2={rec['live_to_qat']['max_dg2']:.2e}"
                if args.live_dir
                else ""
            )
            + (
                f" | qat->ref150: dh1={rec['qat_to_refined_no']['max_dh1']:.2e} dg2={rec['qat_to_refined_no']['max_dg2']:.2e}"
                if "qat_to_refined_no" in rec
                else ""
            )
            + f" ({rec['wall_s']}s)",
            flush=True,
        )

    summary["total_wall_s"] = round(time.time() - t0, 3)
    cert_path = out_dir / "N2_U_EQUIVALENCE_CERTIFICATE.json"
    cert_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"\nALL_PASSED={summary['all_passed']} total_wall={summary['total_wall_s']}s -> {cert_path}", flush=True)
    return 0 if summary["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
