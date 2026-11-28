"""Milestone 3: Spin-Complete Core-Optimized Orbitals (COO, arXiv:2605.22977) vs DMRG M=500 NOs.

Purely deployable (Hamiltonian-only, zero oracle), using 100% sparse spin-complete SCI
(`fast_sparse_sci.py` + `chemistry.spinsafe.sparse.solve_sparse`, zero 240M full-grid arrays):
  Alternates:
    1. Exact spin-complete singlet eigensolve on a compact core C (dim K_core).
    2. Exact sparse Numba 1-RDM and 2-RDM of the spin-complete singlet vector (energy parity < 1e-10 Eh).
    3. Exact L-BFGS-B orbital rotation optimization U <- U @ exp(kappa) minimizing
       E(U; gamma, Gamma) with analytical generalized-Fock gradient (self-checked via finite diff).

Then runs a matched spin-complete Arm A compactness ladder (same targets, same spin-complete solver,
same exact tolerances) comparing:
  - canonical (U = I)
  - dmrg_no_M500
  - coo_from_canonical
  - coo_from_dmrg_no
  - coo_from_dmrg_no_nat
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
from numba import njit, prange, types
from numba.typed import Dict
from scipy.linalg import expm
from scipy.optimize import minimize

from chemistry.spinsafe.sparse import _bit, _flip, _sgn
from chemistry.spinsafe.workflow import gate, write_json
from chemistry.teacher.basis import basis_identity
from chemistry.teacher.hamiltonian import load_fcidump, rotate
from chemistry.teacher.package import sha256_file
try:
    from scripts.fe2s2_swarm.fast_sparse_sci import fast_sparse_expand
except ImportError:
    from fast_sparse_sci import fast_sparse_expand

E_EXACT_2FE2S = -116.60560912042881


@njit(parallel=True)
def _sparse_rdm12_kernel(dets: np.ndarray, coeffs: np.ndarray, n: int, lookup):
    """Exact chemist-notation spin-summed 1-RDM and 2-RDM over explicit sparse determinants."""
    m = dets.shape[0]
    n2 = 2 * n
    n_chunks = 4
    r1_chunks = np.zeros((n_chunks, n, n), dtype=np.float64)
    r2_chunks = np.zeros((n_chunks, n, n, n, n), dtype=np.float64)

    for chunk in prange(n_chunks):
        r1 = r1_chunks[chunk]
        r2 = r2_chunks[chunk]
        occ = np.empty(n2, np.int64)
        vir = np.empty(n2, np.int64)
        for idx in range(chunk, m, n_chunks):
            c_i = coeffs[idx]
            if abs(c_i) < 1e-15:
                continue
            D = (dets[idx, 0], dets[idx, 1])
            no = 0
            nv = 0
            for P in range(n2):
                if _bit(D, P, n):
                    occ[no] = P
                    no += 1
                else:
                    vir[nv] = P
                    nv += 1

            w_ii = c_i * c_i
            for a in range(no):
                I = occ[a]
                pi = I % n
                si = I // n
                r1[pi, pi] += w_ii
                for b in range(no):
                    if b == a:
                        continue
                    J = occ[b]
                    pj = J % n
                    sj = J // n
                    r2[pi, pi, pj, pj] += w_ii
                    if si == sj:
                        r2[pi, pj, pj, pi] -= w_ii

            for a in range(no):
                I = occ[a]
                pi = I % n
                si = I // n
                for b in range(nv):
                    A = vir[b]
                    if (A // n) != si:
                        continue
                    s = _sgn(D, I, n)
                    D1 = _flip(D, I, n)
                    s *= _sgn(D1, A, n)
                    D1 = _flip(D1, A, n)
                    if D1 not in lookup:
                        continue
                    j_idx = lookup[D1]
                    pa = A % n
                    w = s * c_i * coeffs[j_idx]
                    r1[pa, pi] += w
                    for c in range(no):
                        if c == a:
                            continue
                        J = occ[c]
                        pj = J % n
                        sj = J // n
                        r2[pa, pi, pj, pj] += w
                        r2[pj, pj, pa, pi] += w
                        if sj == si:
                            r2[pa, pj, pj, pi] -= w
                            r2[pj, pi, pa, pj] -= w

            for a in range(no):
                I = occ[a]
                pi = I % n
                si = I // n
                for b in range(a + 1, no):
                    J = occ[b]
                    pj = J % n
                    sj = J // n
                    sIJ = si + sj
                    for c in range(nv):
                        A = vir[c]
                        pa = A % n
                        sa = A // n
                        for d in range(c + 1, nv):
                            B = vir[d]
                            sb = B // n
                            if sa + sb != sIJ:
                                continue
                            s = _sgn(D, I, n)
                            D1 = _flip(D, I, n)
                            s *= _sgn(D1, J, n)
                            D1 = _flip(D1, J, n)
                            s *= _sgn(D1, B, n)
                            D1 = _flip(D1, B, n)
                            s *= _sgn(D1, A, n)
                            D1 = _flip(D1, A, n)
                            if D1 not in lookup:
                                continue
                            j_idx = lookup[D1]
                            pb = B % n
                            w = s * c_i * coeffs[j_idx]
                            if sa == si and sb == sj:
                                r2[pa, pi, pb, pj] += w
                                r2[pb, pj, pa, pi] += w
                            if sa == sj and sb == si:
                                r2[pa, pj, pb, pi] -= w
                                r2[pb, pi, pa, pj] -= w

    return r1_chunks.sum(axis=0), r2_chunks.sum(axis=0)


def make_sparse_rdm12_from_pairs(pairs: np.ndarray, coeffs: np.ndarray, norb: int,
                                 h1: np.ndarray, eri: np.ndarray, ecore: float, e_ref: float):
    dets = np.ascontiguousarray(pairs, dtype=np.int64)
    c = np.ascontiguousarray(coeffs, dtype=np.float64)
    c = c / np.linalg.norm(c)
    lookup = Dict.empty(key_type=types.UniTuple(types.int64, 2), value_type=types.int64)
    for i in range(len(dets)):
        lookup[(dets[i, 0], dets[i, 1])] = i
    rdm1, rdm2 = _sparse_rdm12_kernel(dets, c, norb, lookup)
    e_rdm = float(np.einsum("pq,pq->", h1, rdm1) + 0.5 * np.einsum("pqrs,pqrs->", eri, rdm2) + ecore)
    if abs(e_rdm - e_ref) > 1e-10:
        raise RuntimeError(f"Sparse RDM energy check FAILED: e_rdm={e_rdm:.12f} vs e_ref={e_ref:.12f}")
    return rdm1, rdm2


def _pack_skew(K: np.ndarray) -> np.ndarray:
    iu = np.triu_indices(K.shape[0], k=1)
    return K[iu].copy()


def _unpack_skew(x: np.ndarray, n: int) -> np.ndarray:
    K = np.zeros((n, n), dtype=np.float64)
    iu = np.triu_indices(n, k=1)
    K[iu] = x
    K[(iu[1], iu[0])] = -x
    return K


def _rotate_integrals(h0: np.ndarray, g0: np.ndarray, U: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    h1 = U.T @ h0 @ U
    g1 = np.einsum("pqrs,pa->aqrs", g0, U, optimize=True)
    g1 = np.einsum("aqrs,qb->abrs", g1, U, optimize=True)
    g1 = np.einsum("abrs,rc->abcs", g1, U, optimize=True)
    g1 = np.einsum("abcs,sd->abcd", g1, U, optimize=True)
    return 0.5 * (h1 + h1.T), g1


def _rdm_energy_and_grad(h0: np.ndarray, g0: np.ndarray, ecore: float,
                         rdm1: np.ndarray, rdm2: np.ndarray,
                         U_base: np.ndarray, x: np.ndarray) -> tuple[float, np.ndarray]:
    n = h0.shape[0]
    K = _unpack_skew(x, n)
    expK = expm(K)
    U = U_base @ expK
    h1, g1 = _rotate_integrals(h0, g0, U)
    e_elec = float(np.einsum("pq,pq->", h1, rdm1) + 0.5 * np.einsum("pqrs,pqrs->", g1, rdm2))
    F = h1 @ rdm1 + np.einsum("acde,bcde->ab", g1, rdm2, optimize=True)
    G_local = 2.0 * (F - F.T)
    w, V = np.linalg.eigh(-1j * K)
    dw = w[None, :] - w[:, None]  # w_l - w_j
    z = 1j * dw
    # dA_tilde[j,l] = ((exp(i dw) - 1) / (i dw)) * dK_tilde[j,l]
    # Adjoint pullback: multiply by conj((exp(i dw) - 1) / (i dw)) = (1 - exp(-i dw)) / (i dw) = 1 - 0.5j*dw - dw^2/6
    small = np.abs(dw) < 1e-7
    factor = np.where(small, 1.0 - 0.5j * dw - (dw ** 2) / 6.0, (1.0 - np.exp(-z)) / np.where(small, 1.0, z))
    G_eig = (V.conj().T @ G_local @ V) * factor
    G_K = (V @ G_eig @ V.conj().T).real
    G_K = 0.5 * (G_K - G_K.T)
    return e_elec + ecore, _pack_skew(G_K)


def optimize_orbitals_for_rdm(h0: np.ndarray, g0: np.ndarray, ecore: float,
                              rdm1: np.ndarray, rdm2: np.ndarray,
                              U_init: np.ndarray, maxiter: int = 80,
                              gtol: float = 1e-7, check_grad: bool = False) -> tuple[np.ndarray, dict]:
    n = h0.shape[0]
    U_cur = U_init.copy()
    x0 = np.zeros(n * (n - 1) // 2, dtype=np.float64)

    if check_grad:
        rng = np.random.default_rng(0)
        xt = 0.05 * rng.standard_normal(len(x0))
        _, g_ana = _rdm_energy_and_grad(h0, g0, ecore, rdm1, rdm2, U_cur, xt)
        eps = 1e-6
        max_err = 0.0
        for idx in range(min(10, len(x0))):
            xp = xt.copy(); xp[idx] += eps
            xm = xt.copy(); xm[idx] -= eps
            ep, _ = _rdm_energy_and_grad(h0, g0, ecore, rdm1, rdm2, U_cur, xp)
            em, _ = _rdm_energy_and_grad(h0, g0, ecore, rdm1, rdm2, U_cur, xm)
            max_err = max(max_err, abs((ep - em) / (2 * eps) - g_ana[idx]))
        if max_err > 1e-6:
            raise RuntimeError(f"COO orbital gradient finite-difference check FAILED: max_err={max_err}")
        print(f"    [grad-check] max FD err = {max_err:.3e} PASS", flush=True)

    e_start, g_start = _rdm_energy_and_grad(h0, g0, ecore, rdm1, rdm2, U_cur, x0)
    res = minimize(
        lambda x: _rdm_energy_and_grad(h0, g0, ecore, rdm1, rdm2, U_cur, x),
        x0,
        method="L-BFGS-B",
        jac=True,
        options={"maxiter": maxiter, "gtol": gtol, "ftol": 1e-13},
    )
    U_opt = U_cur @ expm(_unpack_skew(res.x, n))
    u_svd, _, vt_svd = np.linalg.svd(U_opt)
    U_opt = u_svd @ vt_svd
    ortho_err = float(np.max(np.abs(U_opt.T @ U_opt - np.eye(n))))
    return U_opt, {
        "e_before_eh": float(e_start),
        "e_after_eh": float(res.fun),
        "delta_e_meh": float(1e3 * (res.fun - e_start)),
        "grad_norm_before": float(np.linalg.norm(g_start)),
        "grad_norm_after": float(np.linalg.norm(res.jac)),
        "nit": int(res.nit),
        "success": bool(res.success),
        "orthogonality_error": ortho_err,
    }


def run_coo_macro_cycles(H: dict, U_init: np.ndarray, *, core_dim: int = 3_000,
                         n_cycles: int = 5, max_orbopt_iter: int = 80,
                         naturalize_final: bool = True):
    norb = int(H["norb"])
    nelec = tuple(int(x) for x in H["nelec"])
    ecore = float(H["ecore"])
    h0, g0 = H["h1"], H["eri"]
    U = U_init.copy()
    history = []

    for cyc in range(n_cycles):
        tc0 = time.time()
        h1, eri = rotate(H, U)
        steps, pairs, x = fast_sparse_expand(
            h1, eri, norb, nelec, ecore, [core_dim], growth=4.0, max_src=400, eps_screen=1e-6, max_csr_gib=12.0
        )
        last = steps[-1]
        t_rdm0 = time.time()
        rdm1, rdm2 = make_sparse_rdm12_from_pairs(pairs, x, norb, h1, eri, ecore, float(last["energy_eh"]))
        t_rdm1 = time.time()
        U_new, orb_info = optimize_orbitals_for_rdm(
            h0, g0, ecore, rdm1, rdm2, U, maxiter=max_orbopt_iter, check_grad=(cyc == 0)
        )
        rec = {
            "cycle": cyc,
            "core_dim": int(last["dimension"]),
            "ci_energy_eh": float(last["energy_eh"]),
            "ci_pt2_screened_eh": float(last["energy_plus_pt2_screened_eh"]),
            "s2": float(last["s2"]),
            "physical_residual_eh": float(last["physical_residual_eh"]),
            "rdm_wall_s": t_rdm1 - t_rdm0,
            "orbopt": orb_info,
            "wall_s": time.time() - tc0,
        }
        history.append(rec)
        print(
            f"  [COO cyc {cyc}] dim={last['dimension']} E_CI={last['energy_eh']:.8f} "
            f"(gap={1e3*(last['energy_eh']-E_EXACT_2FE2S):.3f} mEh) "
            f"rdm={t_rdm1-t_rdm0:.2f}s orbopt dE={orb_info['delta_e_meh']:.3f} mEh ({rec['wall_s']:.1f}s)",
            flush=True,
        )
        U = U_new
        if abs(orb_info["delta_e_meh"]) < 0.02 and cyc >= 2:
            break

    if naturalize_final:
        h1, eri = rotate(H, U)
        steps, pairs, x = fast_sparse_expand(
            h1, eri, norb, nelec, ecore, [core_dim], growth=4.0, max_src=400, eps_screen=1e-6, max_csr_gib=12.0
        )
        rdm1, _ = make_sparse_rdm12_from_pairs(pairs, x, norb, h1, eri, ecore, float(steps[-1]["energy_eh"]))
        rdm1 = 0.5 * (rdm1 + rdm1.T)
        occ, V = np.linalg.eigh(rdm1)
        idx = np.argsort(-occ, kind="stable")
        V = V[:, idx]
        for k in range(norb):
            if V[np.argmax(np.abs(V[:, k])), k] < 0:
                V[:, k] *= -1
        U_nat = U @ V
        return U, U_nat, history
    return U, U, history


def benchmark_basis_compactness(H: dict, U: np.ndarray, label: str, targets: list[int],
                                max_csr_gib: float = 16.0) -> dict:
    t0 = time.time()
    norb = int(H["norb"])
    nelec = tuple(int(x) for x in H["nelec"])
    ecore = float(H["ecore"])
    bid = basis_identity(H["sha256"], U, norb, nelec)
    h1, eri = rotate(H, U)
    steps, pairs, x = fast_sparse_expand(
        h1, eri, norb, nelec, ecore, targets, growth=3.0, max_src=600, eps_screen=5e-7, max_csr_gib=max_csr_gib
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
    print(
        f"[{label:22s}] final dim={last['dimension']:7d} E={last['energy_eh']:.8f} "
        f"(gap={last['gap_to_exact_meh']:7.3f} mEh) S2={last['s2']:.1e} "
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
    ap.add_argument("--coo-core-dim", type=int, default=3_000)
    ap.add_argument("--coo-cycles", type=int, default=5)
    ap.add_argument("--targets", default="2000,10000,50000,150000")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    H = load_fcidump(args.fcidump)
    norb = int(H["norb"])
    U_canon = np.eye(norb, dtype=np.float64)
    U_dmrg_no = np.asarray(np.load(args.dmrg_no)["U"], dtype=np.float64)
    targets = [int(x) for x in args.targets.split(",")]

    print("=== Stage 1: COO from Canonical Orbitals ===", flush=True)
    U_coo_canon, U_coo_canon_nat, hist_canon = run_coo_macro_cycles(
        H, U_canon, core_dim=args.coo_core_dim, n_cycles=args.coo_cycles
    )
    print("=== Stage 2: COO from DMRG M=500 Natural Orbitals ===", flush=True)
    U_coo_dmrg, U_coo_dmrg_nat, hist_dmrg = run_coo_macro_cycles(
        H, U_dmrg_no, core_dim=args.coo_core_dim, n_cycles=args.coo_cycles
    )

    for name, U_mat in [
        ("coo_from_canonical", U_coo_canon),
        ("coo_from_canonical_nat", U_coo_canon_nat),
        ("coo_from_dmrg_no", U_coo_dmrg),
        ("coo_from_dmrg_no_nat", U_coo_dmrg_nat),
    ]:
        bid = basis_identity(H["sha256"], U_mat, norb, H["nelec"])
        np.savez(
            out / f"basis_{name}.npz",
            U=U_mat,
            fcidump_sha256=H["sha256"],
            basis_identity_json=json.dumps(bid),
        )

    print("=== Stage 3: Matched Spin-Complete Compactness Comparison ===", flush=True)
    benchmarks = {}
    for label, U_mat in [
        ("canonical", U_canon),
        ("dmrg_no_M500", U_dmrg_no),
        ("coo_from_canonical", U_coo_canon),
        ("coo_from_canonical_nat", U_coo_canon_nat),
        ("coo_from_dmrg_no", U_coo_dmrg),
        ("coo_from_dmrg_no_nat", U_coo_dmrg_nat),
    ]:
        benchmarks[label] = benchmark_basis_compactness(H, U_mat, label, targets)

    report = {
        "schema": "fe2s2-coo-vs-dmrg-no/2",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "lane": "deployable",
        "fcidump": os.path.abspath(args.fcidump),
        "fcidump_sha256": H["sha256"],
        "dmrg_no_file": os.path.abspath(args.dmrg_no),
        "dmrg_no_sha256": sha256_file(args.dmrg_no),
        "coo_core_dim": args.coo_core_dim,
        "coo_cycles": args.coo_cycles,
        "targets": targets,
        "coo_histories": {"from_canonical": hist_canon, "from_dmrg_no": hist_dmrg},
        "benchmarks": benchmarks,
        "total_wall_s": time.time() - t0,
        "peak_rss_gib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20,
        "resource_ledger": {"provider_calls": 0, "emulator_hqc": 0, "physical_hqc": 0},
    }
    write_json(str(out / "coo_vs_dmrg_no.json"), report)
    print("Wrote", out / "coo_vs_dmrg_no.json", flush=True)


if __name__ == "__main__":
    main()
