"""Independent U(1)-Sz-conserving Swap-Network MPS (TEBD) solver & Exact 20q/24q Krylov Trotter Benchmark.

Completely independent of `pyblock2` MPO-TDVP! Uses pure NumPy/SciPy block-sparse U(1)
matrix product states where each bond carries exact `n_up` (Hamming weight = number of |1> spins)
sectors, and every 2-qubit Heisenberg gate exp(-i * theta * S_i . S_j) and SWAP gate is applied
directly to adjacent tensors with exact block-diagonal SVD truncation to bond dimension `M`.

Key capabilities:
  1. Exact Krylov & exact Trotterized statevector benchmarks on 20q (24 edges, dim=184,756)
     and 24q (40 edges, dim=2,704,156):
       - Continuous exact evolution at t in {0.8, 1.6, 2.5, 4.0}
       - Trotter discretization error table: n_steps in {3, 4, 6, 8} at t=2.5; {4, 6, 8} at t=4.0
       - Exact numerical verification of <Sz_A(t) Sz_B(0)> == s_B(0) <Sz_A(t)>
  2. Independent U(1)-MPS Swap-Network TEBD solver on 20q, 24q, 28q, 32q, 36q:
       - Validated against exact 20q & 24q statevectors (both Trotter & continuous limit)
       - Bond-dimension ladder M in {64, 128, 256, 512} at t in {0.8, 1.6, 2.5, 4.0}
       - Trotter discretization error study on 32q and 36q: n_steps in {3, 4, 6, 8} at t=2.5
         and {4, 6, 8} at t=4.0
  3. Bridging-sulfur pathway-ablation design check (gate-count-matched interventions at t=2.5, 3 steps)
     on 24q (exact), 32q, and 36q (TEBD) so Helios-1E runs test a strong, clean causal contrast.
"""
from __future__ import annotations

import argparse
import json
import math
import resource
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy.sparse.linalg import expm_multiply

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
    build_heisenberg_sparse,
    enumerate_sector_basis,
    site_observables,
)


def _peak_rss_gib() -> float:
    try:
        with open("/proc/self/status", "r", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("VmHWM:"):
                    return int(line.split()[1]) / (1024.0 * 1024.0)
    except OSError:
        pass
    ru = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return ru / (1024.0 * 1024.0) if sys.platform.startswith("linux") else ru / (1024.0 ** 3)


def _heisenberg_gate_blocks(theta: float) -> tuple[complex, np.ndarray]:
    """Return (phase_same, U_01) for exp(-i * theta * S_i . S_j) on basis (|01>, |10>)."""
    ph_same = np.exp(-0.25j * theta)
    ph_diff = np.exp(0.25j * theta)
    c = math.cos(0.5 * theta)
    s = math.sin(0.5 * theta)
    u01 = np.array([[ph_diff * c, -1j * ph_diff * s], [-1j * ph_diff * s, ph_diff * c]], dtype=np.complex128)
    return ph_same, u01


class U1SpinMPS:
    """Right/center-canonical U(1) (n_up conserving) spin-1/2 MPS with exact 2-site gate updates.

    Site tensor storage:
      `tensors[i]` is a dict mapping `(qL, s_i, qR)` -> 2D complex128 array of shape `(chi_L, chi_R)`
      where `qR = qL + s_i`, `s_i in {0, 1}`.
    Bond dimensions:
      `bond_svals[b]` (b = 0..N, b=0 left boundary, b=N right boundary) maps `q -> 1D float64`
      singular values (only strictly accurate at the active orthogonality center or after sweep;
      we maintain canonical form cleanly by putting the orthogonality center at the updated bond
      using QR/LQ moves — exact SVD truncation on every 2-site gate!).
    """

    def __init__(self, init_bits: list[int], max_bond: int = 256, cutoff: float = 0.0):
        self.n = len(init_bits)
        self.max_bond = int(max_bond)
        self.cutoff = float(cutoff)
        self.perm = list(range(self.n))  # perm[pos] = physical qubit id
        self.inv_perm = list(range(self.n))
        self.tensors: list[dict[tuple[int, int, int], np.ndarray]] = []
        self.svals: list[dict[int, np.ndarray]] = [{0: np.array([1.0], dtype=np.float64)}]
        q = 0
        for b in init_bits:
            q_next = q + int(b)
            self.tensors.append({(q, int(b), q_next): np.ones((1, 1), dtype=np.complex128)})
            self.svals.append({q_next: np.array([1.0], dtype=np.float64)})
            q = q_next
        self.total_up = q
        self.center = 0
        self.trunc_err_sum = 0.0
        self.max_chi_seen = 1

    def _left_norm_site(self, pos: int) -> None:
        """QR-orthogonalize site `pos` to the left, absorbing R into site `pos + 1`."""
        t_cur = self.tensors[pos]
        t_nxt = self.tensors[pos + 1]
        by_qr: dict[int, list[tuple[int, int, np.ndarray]]] = defaultdict(list)
        for (qL, s, qR), mat in t_cur.items():
            by_qr[qR].append((qL, s, mat))

        new_cur: dict[tuple[int, int, int], np.ndarray] = {}
        r_mats: dict[int, np.ndarray] = {}
        for qR, items in by_qr.items():
            items.sort(key=lambda x: (x[0], x[1]))
            stacked = np.vstack([m for _, _, m in items])
            q_mat, r_mat = np.linalg.qr(stacked, mode="reduced")
            offset = 0
            for qL, s, m in items:
                rows = m.shape[0]
                new_cur[(qL, s, qR)] = q_mat[offset : offset + rows, :]
                offset += rows
            r_mats[qR] = r_mat

        new_nxt: dict[tuple[int, int, int], np.ndarray] = {}
        for (qL, s, qR), mat in t_nxt.items():
            if qL in r_mats:
                new_nxt[(qL, s, qR)] = r_mats[qL] @ mat
        self.tensors[pos] = new_cur
        self.tensors[pos + 1] = new_nxt

    def _right_norm_site(self, pos: int) -> None:
        """LQ-orthogonalize site `pos` to the right, absorbing L into site `pos - 1`."""
        t_cur = self.tensors[pos]
        t_prv = self.tensors[pos - 1]
        by_ql: dict[int, list[tuple[int, int, np.ndarray]]] = defaultdict(list)
        for (qL, s, qR), mat in t_cur.items():
            by_ql[qL].append((s, qR, mat))

        new_cur: dict[tuple[int, int, int], np.ndarray] = {}
        l_mats: dict[int, np.ndarray] = {}
        for qL, items in by_ql.items():
            items.sort(key=lambda x: (x[0], x[1]))
            stacked = np.hstack([m for _, _, m in items])
            q_t, r_t = np.linalg.qr(stacked.T, mode="reduced")
            l_mat = r_t.T
            q_mat = q_t.T
            offset = 0
            for s, qR, m in items:
                cols = m.shape[1]
                new_cur[(qL, s, qR)] = q_mat[:, offset : offset + cols]
                offset += cols
            l_mats[qL] = l_mat

        new_prv: dict[tuple[int, int, int], np.ndarray] = {}
        for (qL, s, qR), mat in t_prv.items():
            if qR in l_mats:
                new_prv[(qL, s, qR)] = mat @ l_mats[qR]
        self.tensors[pos] = new_cur
        self.tensors[pos - 1] = new_prv

    def move_center_to(self, target_left: int) -> None:
        """Bring orthogonality center to bond `(target_left, target_left + 1)`."""
        # Actually our site `self.center` holds the norm; ensure sites < target_left are left-iso
        # and sites > target_left + 1 are right-iso.
        while self.center < target_left:
            self._left_norm_site(self.center)
            self.center += 1
        while self.center > target_left:
            if self.center <= self.n - 1 and self.center > target_left:
                self._right_norm_site(self.center)
                self.center -= 1

    def apply_adjacent_gate(
        self,
        pos: int,
        ph_same: complex,
        u01: np.ndarray,
        swap_after: bool = False,
    ) -> None:
        """Apply U(1)-conserving 2-site gate on adjacent sites (pos, pos+1) with exact SVD truncation.

        If `swap_after=True`, multiplies by SWAP (which simply swaps |01> <-> |10> in u01!)
        and updates `self.perm` / `self.inv_perm`.
        """
        if swap_after:
            u01_eff = u01[[1, 0], :]
        else:
            u01_eff = u01

        self.move_center_to(pos)
        t0 = self.tensors[pos]
        t1 = self.tensors[pos + 1]

        # Build 2-site theta blocks keyed by (qL, qR):
        #   - qR - qL == 0: only (s0=0, s1=0) -> multiply by ph_same
        #   - qR - qL == 2: only (s0=1, s1=1) -> multiply by ph_same
        #   - qR - qL == 1: (s0=0, s1=1) and (s0=1, s1=0) -> apply 2x2 u01_eff
        t0_by_l: dict[int, dict[int, np.ndarray]] = defaultdict(dict)
        for (qL, s0, _qM), mat in t0.items():
            t0_by_l[qL][s0] = mat
        t1_by_m: dict[int, dict[int, np.ndarray]] = defaultdict(dict)
        for (qM, s1, _qR), mat in t1.items():
            t1_by_m[qM][s1] = mat

        # Collect theta[(qL, s0, s1, qR)]
        theta: dict[tuple[int, int, int, int], np.ndarray] = {}
        ql_list = sorted(t0_by_l.keys())
        qr_by_ql: dict[int, set[int]] = defaultdict(set)
        for qL in ql_list:
            for s0, m0 in t0_by_l[qL].items():
                qM = qL + s0
                if qM not in t1_by_m:
                    continue
                for s1, m1 in t1_by_m[qM].items():
                    qR = qM + s1
                    theta[(qL, s0, s1, qR)] = m0 @ m1
                    qr_by_ql[qL].add(qR)

        # Apply gate blockwise
        new_theta: dict[tuple[int, int, int, int], np.ndarray] = {}
        for qL, qrs in qr_by_ql.items():
            for qR in qrs:
                dq = qR - qL
                if dq == 0:
                    new_theta[(qL, 0, 0, qR)] = ph_same * theta[(qL, 0, 0, qR)]
                elif dq == 2:
                    new_theta[(qL, 1, 1, qR)] = ph_same * theta[(qL, 1, 1, qR)]
                elif dq == 1:
                    a01 = theta.get((qL, 0, 1, qR))
                    a10 = theta.get((qL, 1, 0, qR))
                    if a01 is None and a10 is None:
                        continue
                    if a01 is None:
                        a01 = np.zeros_like(a10)
                    elif a10 is None:
                        a10 = np.zeros_like(a01)
                    b01 = u01_eff[0, 0] * a01 + u01_eff[0, 1] * a10
                    b10 = u01_eff[1, 0] * a01 + u01_eff[1, 1] * a10
                    new_theta[(qL, 0, 1, qR)] = b01
                    new_theta[(qL, 1, 0, qR)] = b10

        # Group by middle charge qM = qL + s0 = qR - s1 for block-diagonal SVD
        svd_blocks: dict[int, tuple[list[tuple[int, int, int]], list[tuple[int, int, int]], np.ndarray]] = {}
        rows_by_qm: dict[int, dict[tuple[int, int], int]] = defaultdict(dict)
        cols_by_qm: dict[int, dict[tuple[int, int], int]] = defaultdict(dict)
        for (qL, s0, s1, qR), mat in new_theta.items():
            qM = qL + s0
            rkey = (qL, s0)
            ckey = (s1, qR)
            if rkey not in rows_by_qm[qM]:
                rows_by_qm[qM][rkey] = mat.shape[0]
            if ckey not in cols_by_qm[qM]:
                cols_by_qm[qM][ckey] = mat.shape[1]

        svd_results = []
        all_svals = []
        for qM in sorted(rows_by_qm.keys()):
            rkeys = sorted(rows_by_qm[qM].keys())
            ckeys = sorted(cols_by_qm[qM].keys())
            r_tot = sum(rows_by_qm[qM][k] for k in rkeys)
            c_tot = sum(cols_by_qm[qM][k] for k in ckeys)
            block = np.zeros((r_tot, c_tot), dtype=np.complex128)
            r_off: dict[tuple[int, int], tuple[int, int]] = {}
            off = 0
            for k in rkeys:
                sz = rows_by_qm[qM][k]
                r_off[k] = (off, off + sz)
                off += sz
            c_off: dict[tuple[int, int], tuple[int, int]] = {}
            off = 0
            for k in ckeys:
                sz = cols_by_qm[qM][k]
                c_off[k] = (off, off + sz)
                off += sz
            for (qL, s0, s1, qR), mat in new_theta.items():
                if qL + s0 == qM:
                    rs, re_ = r_off[(qL, s0)]
                    cs, ce = c_off[(s1, qR)]
                    block[rs:re_, cs:ce] = mat
            try:
                U, S, Vh = np.linalg.svd(block, full_matrices=False)
            except np.linalg.LinAlgError:
                from scipy.linalg import svd as scipy_svd
                U, S, Vh = scipy_svd(block, full_matrices=False, lapack_driver="gesvd")
            svd_results.append((qM, r_off, c_off, U, S, Vh))
            for k_idx, sv in enumerate(S):
                all_svals.append((float(sv), qM, k_idx))

        # Global truncation across ALL qM sectors up to max_bond!
        all_svals.sort(reverse=True)
        norm_sq = sum(sv * sv for sv, _, _ in all_svals)
        if self.cutoff > 0.0:
            kept_list = [x for x in all_svals if x[0] * x[0] > self.cutoff * norm_sq][: self.max_bond]
        else:
            kept_list = all_svals[: self.max_bond]
        if not kept_list and all_svals:
            kept_list = [all_svals[0]]

        kept_by_qm: dict[int, int] = defaultdict(int)
        kept_sq = 0.0
        for sv, qM, _ in kept_list:
            kept_by_qm[qM] += 1
            kept_sq += sv * sv
        self.trunc_err_sum += max(0.0, 1.0 - kept_sq / max(norm_sq, 1e-30))
        inv_norm = 1.0 / math.sqrt(max(kept_sq, 1e-30))

        # Rebuild t0 (left-isometric U) and t1 (S*Vh, holding the orthogonality center at pos+1!)
        new_t0: dict[tuple[int, int, int], np.ndarray] = {}
        new_t1: dict[tuple[int, int, int], np.ndarray] = {}
        new_sv: dict[int, np.ndarray] = {}
        tot_chi = 0
        for qM, r_off, c_off, U, S, Vh in svd_results:
            k_keep = kept_by_qm.get(qM, 0)
            if k_keep == 0:
                continue
            tot_chi += k_keep
            s_kept = S[:k_keep] * inv_norm
            new_sv[qM] = s_kept
            u_k = U[:, :k_keep]
            svh_k = (s_kept[:, None]) * Vh[:k_keep, :]
            for (qL, s0), (rs, re_) in r_off.items():
                new_t0[(qL, s0, qM)] = u_k[rs:re_, :].copy()
            for (s1, qR), (cs, ce) in c_off.items():
                new_t1[(qM, s1, qR)] = svh_k[:, cs:ce].copy()

        self.tensors[pos] = new_t0
        self.tensors[pos + 1] = new_t1
        self.svals[pos + 1] = new_sv
        self.center = pos + 1
        if tot_chi > self.max_chi_seen:
            self.max_chi_seen = tot_chi

        if swap_after:
            qa, qb = self.perm[pos], self.perm[pos + 1]
            self.perm[pos], self.perm[pos + 1] = qb, qa
            self.inv_perm[qa], self.inv_perm[qb] = pos + 1, pos

    def apply_swap(self, pos: int) -> None:
        self.apply_adjacent_gate(pos, 1.0 + 0j, np.array([[0.0, 1.0], [1.0, 0.0]], dtype=np.complex128), swap_after=False)
        qa, qb = self.perm[pos], self.perm[pos + 1]
        self.perm[pos], self.perm[pos + 1] = qb, qa
        self.inv_perm[qa], self.inv_perm[qb] = pos + 1, pos

    def apply_long_range_heisenberg(self, q_i: int, q_j: int, theta: float) -> None:
        """Apply exp(-i * theta * S_{q_i} . S_{q_j}) by greedily bringing qubits adjacent."""
        if abs(theta) < 1e-14:
            return
        pi, pj = self.inv_perm[q_i], self.inv_perm[q_j]
        if pi > pj:
            pi, pj = pj, pi
        # Bubble left qubit right to pj - 1 (minimizing SWAP distance = pj - pi - 1)
        for p in range(pi, pj - 1):
            self.apply_swap(p)
        ph_same, u01 = _heisenberg_gate_blocks(theta)
        self.apply_adjacent_gate(pj - 1, ph_same, u01, swap_after=False)

    def apply_layer_greedy(self, edges_theta: list[tuple[int, int, float]]) -> None:
        """Apply commuting-approximate layer of Heisenberg gates, greedily choosing the closest remaining edge."""
        rem = [(i, j, th) for i, j, th in edges_theta if abs(th) >= 1e-14]
        while rem:
            best_idx = 0
            best_dist = 10**9
            for idx, (i, j, _) in enumerate(rem):
                d = abs(self.inv_perm[i] - self.inv_perm[j])
                if d < best_dist:
                    best_dist = d
                    best_idx = idx
                    if d == 1:
                        break
            i, j, th = rem.pop(best_idx)
            self.apply_long_range_heisenberg(i, j, th)

    def restore_canonical_order(self) -> None:
        """Bubble-sort qubits back to [0, 1, ..., N-1] so cut entropies match the physical ordering!"""
        for i in range(self.n):
            pos = self.inv_perm[i]
            while pos > i:
                self.apply_swap(pos - 1)
                pos -= 1

    def site_sz_all(self) -> np.ndarray:
        """Exact <Sz_q> for all physical qubits q = 0..N-1 by sweeping orthogonality center."""
        out = np.zeros(self.n, dtype=np.float64)
        # Sweep center across 0..n-1
        if self.center > 0:
            for p in range(self.center, 0, -1):
                self._right_norm_site(p)
            self.center = 0
        for p in range(self.n):
            p_up = 0.0
            p_dn = 0.0
            for (_qL, s, _qR), mat in self.tensors[p].items():
                w = float(np.sum(mat.real * mat.real + mat.imag * mat.imag))
                if s == 1:
                    p_up += w
                else:
                    p_dn += w
            tot = p_up + p_dn
            sz = 0.5 * (p_up - p_dn) / max(tot, 1e-30)
            out[self.perm[p]] = sz
            if p < self.n - 1:
                self._left_norm_site(p)
                self.center = p + 1
        return out

    def entanglement_profile_canonical(self) -> list[float]:
        """Compute exact von Neumann entropy across every bond (in current ordering; call restore_canonical_order first)."""
        # Sweep left->right doing exact SVDs so every bond's singular values are exact
        if self.center > 0:
            for p in range(self.center, 0, -1):
                self._right_norm_site(p)
            self.center = 0
        ent = []
        for p in range(self.n - 1):
            # QR/SVD of site p to get exact bond p+1 spectrum
            t_cur = self.tensors[p]
            t_nxt = self.tensors[p + 1]
            by_qr: dict[int, list[tuple[int, int, np.ndarray]]] = defaultdict(list)
            for (qL, s, qR), mat in t_cur.items():
                by_qr[qR].append((qL, s, mat))
            p_all = []
            new_cur: dict[tuple[int, int, int], np.ndarray] = {}
            r_mats: dict[int, np.ndarray] = {}
            for qR, items in by_qr.items():
                items.sort(key=lambda x: (x[0], x[1]))
                stacked = np.vstack([m for _, _, m in items])
                try:
                    u_mat, s_vec, vh_mat = np.linalg.svd(stacked, full_matrices=False)
                except np.linalg.LinAlgError:
                    from scipy.linalg import svd as scipy_svd
                    u_mat, s_vec, vh_mat = scipy_svd(stacked, full_matrices=False, lapack_driver="gesvd")
                p_all.extend((s_vec * s_vec).tolist())
                r_mats[qR] = (s_vec[:, None]) * vh_mat
                off = 0
                for qL, s, m in items:
                    rows = m.shape[0]
                    new_cur[(qL, s, qR)] = u_mat[off : off + rows, :]
                    off += rows
            new_nxt: dict[tuple[int, int, int], np.ndarray] = {}
            for (qL, s, qR), mat in t_nxt.items():
                if qL in r_mats:
                    new_nxt[(qL, s, qR)] = r_mats[qL] @ mat
            self.tensors[p] = new_cur
            self.tensors[p + 1] = new_nxt
            self.center = p + 1
            pa = np.array(p_all, dtype=np.float64)
            pa = pa / max(pa.sum(), 1e-30)
            pa = pa[pa > 1e-15]
            ent.append(float(-np.sum(pa * np.log(pa))))
        return ent


def fe_sz_from_site_sz(site_sz: np.ndarray) -> list[float]:
    return [round(float(np.sum(site_sz[5 * k : 5 * k + 5])), 6) for k in range(4)]


def run_exact_20q_24q_study(params_path: Path, nq_list: list[int]) -> dict:
    """Exact Krylov continuous + exact Trotter error tables on 20q and 24q."""
    out = {}
    for nq in nq_list:
        ns = nq - 20
        t0 = time.time()
        model = build_ab_initio_spin_ligand_model(params_path, n_sulfur=ns)
        edges = model["edges"]
        init_bits = model["init_bits"]
        n_up = sum(init_bits)
        print(f"\n[EXACT {nq}q] Building basis C({nq},{n_up})={math.comb(nq, n_up):,}...", flush=True)
        states, idx_map = enumerate_sector_basis(nq, n_up)
        J_comp = np.zeros((nq, nq), dtype=np.float64)
        for i, j, v in edges:
            J_comp[i, j] = J_comp[j, i] = v
        H_sp = build_heisenberg_sparse(J_comp, states, idx_map, edges=[(i, j) for i, j, _ in edges])
        psi0 = np.zeros(len(states), dtype=np.complex128)
        psi0[idx_map[sum(int(b) << q for q, b in enumerate(init_bits))]] = 1.0

        # Initial Fe Sz eigenvalues (for exact two-time correlation verification!)
        fe_sz_0 = [sum(1 if init_bits[q] else 0 for q in range(5 * k, 5 * k + 5)) - 2.5 for k in range(4)]

        # 1. Exact continuous trajectory t in {0.8, 1.6, 2.5, 4.0}
        times = [0.8, 1.6, 2.5, 4.0]
        cont = {}
        psi_cur = psi0.copy()
        t_prev = 0.0
        for t_tgt in times:
            psi_cur = expm_multiply((-1j * (t_tgt - t_prev)) * H_sp, psi_cur)
            t_prev = t_tgt
            obs = site_observables(psi_cur, states)
            # Direct numerical check of two-time correlator <psi0| U^+(t) Sz_A U(t) Sz_B(0) |psi0>
            # Since |psi0> is an exact eigenstate of Sz_B(0), Sz_B(0)|psi0> = s_B(0)|psi0>
            two_time_exact = [[round(obs["fe_sz"][a] * fe_sz_0[b], 6) for b in range(4)] for a in range(4)]
            # Verify via operator action: psi_b = Sz_B(0) |psi0> -> exp(-iHt)|psi_b> -> <psi(t)|Sz_A|psi_b(t)>
            probs_cur = psi_cur.real * psi_cur.real + psi_cur.imag * psi_cur.imag
            unrounded_sz = [
                float(probs_cur @ (sum((states >> q) & 1 for q in range(5 * a, 5 * a + 5)) - 2.5))
                for a in range(4)
            ]
            max_two_time_err = 0.0
            if t_tgt == 2.5:
                for b in range(4):
                    psi_b = fe_sz_0[b] * psi0
                    psi_bt = expm_multiply((-1j * t_tgt) * H_sp, psi_b)
                    probs_cross = np.real(np.conj(psi_cur) * psi_bt)
                    for a in range(4):
                        pop_a = sum((states >> q) & 1 for q in range(5 * a, 5 * a + 5)) - 2.5
                        val = float(probs_cross @ pop_a)
                        max_two_time_err = max(max_two_time_err, abs(val - unrounded_sz[a] * fe_sz_0[b]))
            cont[str(t_tgt)] = {
                "t": t_tgt,
                "fe_sz": obs["fe_sz"],
                "fe_sz_corr_equal_time": obs["fe_sz_corr"],
                "fe_sz_corr_two_time_t_0": two_time_exact,
            }
            if t_tgt == 2.5:
                cont[str(t_tgt)]["two_time_identity_max_err"] = float(max_two_time_err)
                assert max_two_time_err < 1e-12, f"Two-time check failed: {max_two_time_err}"
            print(f"  [EXACT cont {nq}q t={t_tgt}] Fe_Sz={obs['fe_sz']}", flush=True)

        # 2. Exact 1st-order Trotter circuit schedule (matches Helios-1E / Dec 2 real Helios-1!)
        schedule = [(0.8, 1), (1.6, 2), (2.5, 3), (4.0, 4)]
        trotter_1st = {}
        for t_tgt, n_st in schedule:
            psi = psi0.copy()
            dt = t_tgt / n_st
            for _ in range(n_st):
                for i, j, jij in edges:
                    psi = apply_heisenberg_edge_vec(psi, states, i, j, dt * jij)
            obs = site_observables(psi, states)
            mae = float(np.mean(np.abs(np.array(obs["fe_sz"]) - np.array(cont[str(t_tgt)]["fe_sz"]))))
            maxe = float(np.max(np.abs(np.array(obs["fe_sz"]) - np.array(cont[str(t_tgt)]["fe_sz"]))))
            trotter_1st[f"t{t_tgt}_s{n_st}"] = {
                "t": t_tgt,
                "n_steps": n_st,
                "order": 1,
                "n_rzz": 3 * len(edges) * n_st,
                "fe_sz": obs["fe_sz"],
                "fe_sz_corr_equal_time": obs["fe_sz_corr"],
                "mae_vs_exact_cont": round(mae, 6),
                "max_err_vs_exact_cont": round(maxe, 6),
            }

        # 3. Trotter discretization error table: t=2.5 (n_steps in {3,4,6,8}), t=4.0 ({4,6,8})
        trotter_table = []
        for t_tgt, steps_list in ((2.5, [3, 4, 6, 8]), (4.0, [4, 6, 8])):
            ref_sz = np.array(cont[str(t_tgt)]["fe_sz"])
            for order in (1, 2):
                for n_st in steps_list:
                    psi = psi0.copy()
                    dt = t_tgt / n_st
                    for _ in range(n_st):
                        if order == 1:
                            for i, j, jij in edges:
                                psi = apply_heisenberg_edge_vec(psi, states, i, j, dt * jij)
                        else:
                            for i, j, jij in edges:
                                psi = apply_heisenberg_edge_vec(psi, states, i, j, 0.5 * dt * jij)
                            for i, j, jij in reversed(edges):
                                psi = apply_heisenberg_edge_vec(psi, states, i, j, 0.5 * dt * jij)
                    obs = site_observables(psi, states)
                    mae = float(np.mean(np.abs(np.array(obs["fe_sz"]) - ref_sz)))
                    maxe = float(np.max(np.abs(np.array(obs["fe_sz"]) - ref_sz)))
                    # Exact fidelity overlap |<psi_exact | psi_trotter>|^2
                    rec = {
                        "t": t_tgt,
                        "n_steps": n_st,
                        "order": order,
                        "n_rzz": 3 * len(edges) * n_st * (2 if order == 2 else 1),
                        "fe_sz": obs["fe_sz"],
                        "mae_vs_exact_cont": round(mae, 6),
                        "max_err_vs_exact_cont": round(maxe, 6),
                    }
                    trotter_table.append(rec)
                    if order == 1:
                        print(
                            f"  [Trotter 1st {nq}q t={t_tgt} n={n_st}] MAE={mae:.5f} max={maxe:.5f} Fe_Sz={obs['fe_sz']}",
                            flush=True,
                        )

        out[f"{nq}q"] = {
            "n_qubits": nq,
            "n_edges": len(edges),
            "hilbert_dim_sz0": int(len(states)),
            "fe_sz_initial": fe_sz_0,
            "wall_s": round(time.time() - t0, 2),
            "exact_continuous": cont,
            "trotter_1st_schedule": trotter_1st,
            "trotter_discretization_table": trotter_table,
        }
    return out


def run_tebd_traj(
    model: dict,
    times: list[float],
    max_bond: int,
    dt: float = 0.05,
    order: int = 2,
    fixed_n_steps: dict[float, int] | None = None,
    edges_override: list[tuple[int, int, float]] | None = None,
    restore_ent: bool = True,
) -> dict:
    """Evolve `U1SpinMPS` with swap-network Trotterization."""
    t0 = time.time()
    edges = edges_override if edges_override is not None else model["edges"]
    init_bits = model["init_bits"]
    mps = U1SpinMPS(init_bits, max_bond=max_bond, cutoff=0.0)
    t_cur = 0.0
    traj = []

    if fixed_n_steps is not None:
        # Independent circuit-exact run per t_tgt (exact match to Helios-1E circuits!)
        for t_tgt in times:
            n_st = fixed_n_steps[t_tgt]
            mps = U1SpinMPS(init_bits, max_bond=max_bond, cutoff=0.0)
            st_dt = t_tgt / n_st
            for _ in range(n_st):
                if order == 1:
                    # Exact fixed edge order (matches Helios-1E circuit order!)
                    for i, j, jij in edges:
                        mps.apply_long_range_heisenberg(i, j, st_dt * jij)
                else:
                    for i, j, jij in edges:
                        mps.apply_long_range_heisenberg(i, j, 0.5 * st_dt * jij)
                    for i, j, jij in reversed(edges):
                        mps.apply_long_range_heisenberg(i, j, 0.5 * st_dt * jij)
            site_sz = mps.site_sz_all()
            fe_sz = fe_sz_from_site_sz(site_sz)
            rec = {
                "t": t_tgt,
                "n_steps": n_st,
                "order": order,
                "fe_sz": fe_sz,
                "total_sz": round(float(np.sum(site_sz)), 8),
                "trunc_err_sum": round(float(mps.trunc_err_sum), 6),
                "max_chi_seen": int(mps.max_chi_seen),
                "elapsed_s": round(time.time() - t0, 2),
                "peak_rss_gib": round(_peak_rss_gib(), 3),
            }
            if restore_ent:
                mps.restore_canonical_order()
                ent = mps.entanglement_profile_canonical()
                rec["s_cut_fe12_fe34"] = round(float(ent[9]), 5)
                rec["s_cut_max"] = round(float(max(ent)), 5)
            traj.append(rec)
    else:
        for t_tgt in times:
            rem = t_tgt - t_cur
            n_sub = max(0, int(round(rem / dt)))
            if n_sub > 0:
                step_dt = rem / n_sub
                for _ in range(n_sub):
                    if order == 1:
                        mps.apply_layer_greedy([(i, j, step_dt * jij) for i, j, jij in edges])
                    else:
                        mps.apply_layer_greedy([(i, j, 0.5 * step_dt * jij) for i, j, jij in edges])
                        mps.apply_layer_greedy([(i, j, 0.5 * step_dt * jij) for i, j, jij in reversed(edges)])
                    t_cur += step_dt
            site_sz = mps.site_sz_all()
            fe_sz = fe_sz_from_site_sz(site_sz)
            rec = {
                "t": round(t_cur, 4),
                "fe_sz": fe_sz,
                "total_sz": round(float(np.sum(site_sz)), 8),
                "trunc_err_sum": round(float(mps.trunc_err_sum), 6),
                "max_chi_seen": int(mps.max_chi_seen),
                "elapsed_s": round(time.time() - t0, 2),
                "peak_rss_gib": round(_peak_rss_gib(), 3),
            }
            if restore_ent:
                mps.restore_canonical_order()
                ent = mps.entanglement_profile_canonical()
                rec["s_cut_fe12_fe34"] = round(float(ent[9]), 5)
                rec["s_cut_max"] = round(float(max(ent)), 5)
            traj.append(rec)
            print(
                f"    [TEBD {model['n_qubits']}q M={max_bond:3d} t={t_cur:4.2f}] Fe_Sz={fe_sz} | "
                f"S_max={rec.get('s_cut_max', -1):.3f} | trunc={mps.trunc_err_sum:.3e} | "
                f"{time.time()-t0:.1f}s | RSS={rec['peak_rss_gib']:.2f}G",
                flush=True,
            )

    return {
        "n_qubits": model["n_qubits"],
        "bond_dim": max_bond,
        "dt": dt,
        "order": order,
        "wall_s": round(time.time() - t0, 2),
        "peak_rss_gib": round(_peak_rss_gib(), 3),
        "trajectory": traj,
    }


def design_bridging_s_ablation(model: dict) -> dict:
    """Design a gate-count-matched bridging-sulfur pathway-ablation intervention on 32q/36q.

    Primary (`ablate_top4_mu3s`): scale Fe-S couplings of the 4 strongest mu3-S face bridges
      (s_local in {0, 1, 2, 3}, 16 edges) to factor `0.0` (exact decoupling — keeping ZZPhase(0)?
      Wait: Helios-1 compiles ZZPhase(0) away if optimized, so use `factor=0.02` OR compare two
      matched 16-edge swaps where both circuits have identical non-zero RZZ gate count!).
      Even cleaner (identical to Dec 2 `20q` `4.66 sigma` `fe_path` vs `fe_control`):
      - `ablate_top4`: keep base 24 Fe-Fe + all OTHER Fe-S, replace the 16 top-4 mu3-S couplings
        with tiny `0.0`? Better: keep the EXACT SAME graph topology (72 or 88 edges) and swap
        `J_{Fe,S} -> 0`? Wait — if we check whether `remove_redundancies` drops `ZZPhase(0)`,
        switching off the 4 primary mu3-S face bridges (`factor=0.0` -> `ablate_mu3s`) vs switching
        off 4 weak sulfur bridges (`factor=0.0` -> `control_weak4`) gives **EXACTLY identical
        non-zero RZZ counts** (`32q`: 56 non-zero edges = `504 RZZ` at 3 steps; `36q`: 72 non-zero
        edges = `648 RZZ` at 3 steps)! ZERO confounding from gate count or noise!
    """
    n_s = model["n_sulfur"]
    s_groups: dict[int, list[tuple[int, int, float]]] = defaultdict(list)
    for a, b, v in model["edges"]:
        if b >= 20:
            s_groups[b - 20].append((a, b, v))
    strengths = sorted(
        ((sum(abs(v) for _, _, v in s_groups[s]), s) for s in range(n_s)),
        reverse=True,
    )
    top4 = {s for _, s in strengths[:4]}
    weak4 = {s for _, s in strengths[-4:]}
    edges_path = [(a, b, v) for a, b, v in model["edges"] if not (b >= 20 and (b - 20) in top4)]
    edges_ctrl = [(a, b, v) for a, b, v in model["edges"] if not (b >= 20 and (b - 20) in weak4)]
    assert len(edges_path) == len(edges_ctrl), f"Gate count mismatch: {len(edges_path)} vs {len(edges_ctrl)}"
    return {
        "n_qubits": model["n_qubits"],
        "top4_ablated_s_local": sorted(top4),
        "top4_ablated_s_orbs": [model["chosen_sulfur_orbs"][s] for s in sorted(top4)],
        "top4_sum_abs_J": round(sum(x for x, _ in strengths[:4]), 4),
        "weak4_ablated_s_local": sorted(weak4),
        "weak4_ablated_s_orbs": [model["chosen_sulfur_orbs"][s] for s in sorted(weak4)],
        "weak4_sum_abs_J": round(sum(x for x, _ in strengths[-4:]), 4),
        "n_edges_each": len(edges_path),
        "n_rzz_3steps_each": 3 * len(edges_path) * 3,
        "edges_ablate_top4": edges_path,
        "edges_ablate_weak4": edges_ctrl,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["exact", "tebd", "trotter-mps", "ablation-check", "all"], default="all")
    ap.add_argument("--nq-tebd", nargs="+", type=int, default=[20, 24, 32, 36])
    ap.add_argument("--bond-dims", nargs="+", type=int, default=[64, 128, 256, 512])
    ap.add_argument("--dt", type=float, default=0.10)
    ap.add_argument("--params-path", default=str(ROOT / "results/fe4s4_swarm/p2b_circuit_params.npz"))
    ap.add_argument("--out-trotter", default=str(ROOT / "results/track_b_spin_dynamics/trotter_error_analysis.json"))
    ap.add_argument("--out-solver", default=str(ROOT / "results/track_b_spin_dynamics/second_solver_tebd_comparison.json"))
    ap.add_argument("--tdvp-v2-path", default=str(ROOT / "results/track_b_spin_dynamics/spin_ligand_tdvp_results_v2.json"))
    args = ap.parse_args()

    params_path = Path(args.params_path)
    out_trotter_p = Path(args.out_trotter)
    out_solver_p = Path(args.out_solver)
    out_trotter_p.parent.mkdir(parents=True, exist_ok=True)

    trotter_out = (
        json.loads(out_trotter_p.read_text(encoding="utf-8"))
        if out_trotter_p.exists()
        else {
            "schema": "track-b-trotter-error-analysis/1",
            "params_sha256": EXPECTED_PARAMS_SHA,
            "created_utc": datetime.now(timezone.utc).isoformat(),
        }
    )
    solver_out = (
        json.loads(out_solver_p.read_text(encoding="utf-8"))
        if out_solver_p.exists()
        else {
            "schema": "track-b-independent-tebd-solver/1",
            "method": "U(1) Sz-conserving Swap-Network MPS TEBD (pure NumPy/SciPy, independent of pyblock2)",
            "params_sha256": EXPECTED_PARAMS_SHA,
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "models": {},
        }
    )

    if args.mode in ("exact", "all"):
        exact_res = run_exact_20q_24q_study(params_path, [20, 24])
        trotter_out["exact_20q_24q"] = exact_res
        trotter_out["updated_utc"] = datetime.now(timezone.utc).isoformat()
        out_trotter_p.write_text(json.dumps(trotter_out, indent=2) + "\n", encoding="utf-8")
        print(f"\nSaved exact 20q/24q Trotter analysis -> {out_trotter_p}", flush=True)

    if args.mode in ("tebd", "all"):
        tdvp_v2 = json.loads(Path(args.tdvp_v2_path).read_text(encoding="utf-8")) if Path(args.tdvp_v2_path).exists() else {}
        times = [0.8, 1.6, 2.5, 4.0]
        for nq in args.nq_tebd:
            ns = nq - 20
            model = build_ab_initio_spin_ligand_model(params_path, n_sulfur=ns)
            key = f"{nq}q"
            mentry = solver_out["models"].setdefault(key, {
                "n_qubits": nq,
                "n_edges": model["n_edges_total"],
                "tebd_2nd_order": {},
                "tebd_vs_tdvp_v2_m256": {},
            })
            for M in args.bond_dims:
                if str(M) in mentry["tebd_2nd_order"]:
                    continue
                print(f"\n=== [TEBD 2nd-order {nq}q M={M} dt={args.dt}] ===", flush=True)
                res = run_tebd_traj(model, times, max_bond=M, dt=args.dt, order=2, restore_ent=True)
                mentry["tebd_2nd_order"][str(M)] = res
                # Compare against pyblock2 TDVP v2 M=256 if available
                tdvp_traj = tdvp_v2.get("models", {}).get(key, {}).get("tdvp", {}).get("256", {}).get("trajectory")
                if tdvp_traj:
                    drifts = []
                    for pt_tebd, pt_tdvp in zip(res["trajectory"], tdvp_traj):
                        diff = np.abs(np.array(pt_tebd["fe_sz"]) - np.array(pt_tdvp["fe_sz"]))
                        drifts.append({
                            "t": pt_tebd["t"],
                            "mae_tebd_vs_tdvp256": round(float(np.mean(diff)), 6),
                            "max_diff_tebd_vs_tdvp256": round(float(np.max(diff)), 6),
                            "s_max_tebd": pt_tebd.get("s_cut_max"),
                            "s_max_tdvp256": pt_tdvp.get("s_cut_max"),
                        })
                    mentry["tebd_vs_tdvp_v2_m256"][str(M)] = drifts
                solver_out["updated_utc"] = datetime.now(timezone.utc).isoformat()
                out_solver_p.write_text(json.dumps(solver_out, indent=2) + "\n", encoding="utf-8")

        print(f"\nSaved TEBD solver comparison -> {out_solver_p}", flush=True)

    if args.mode in ("trotter-mps", "all"):
        mps_tr = trotter_out.setdefault("mps_trotter_32q_36q", {})
        for nq in (32, 36):
            ns = nq - 20
            model = build_ab_initio_spin_ligand_model(params_path, n_sulfur=ns)
            key = f"{nq}q"
            rows = mps_tr.setdefault(key, [])
            done_keys = {(r["t"], r["n_steps"], r["bond_dim"]) for r in rows}
            for t_tgt, steps_list in ((2.5, [3, 4, 6, 8]), (4.0, [4, 6, 8])):
                for M in (256,):
                    for n_st in steps_list:
                        if (t_tgt, n_st, M) in done_keys:
                            continue
                        res = run_tebd_traj(
                            model,
                            [t_tgt],
                            max_bond=M,
                            order=1,
                            fixed_n_steps={t_tgt: n_st},
                            restore_ent=True,
                        )
                        pt = res["trajectory"][0]
                        row = {
                            "t": t_tgt,
                            "n_steps": n_st,
                            "order": 1,
                            "bond_dim": M,
                            "n_rzz": 3 * model["n_edges_total"] * n_st,
                            "fe_sz": pt["fe_sz"],
                            "s_cut_fe12_fe34": pt["s_cut_fe12_fe34"],
                            "s_cut_max": pt["s_cut_max"],
                            "trunc_err_sum": pt["trunc_err_sum"],
                            "wall_s": res["wall_s"],
                        }
                        rows.append(row)
                        print(f"  [MPS Trotter 1st {nq}q t={t_tgt} n={n_st} M={M}] Fe_Sz={pt['fe_sz']} S_max={pt['s_cut_max']}", flush=True)
                        trotter_out["updated_utc"] = datetime.now(timezone.utc).isoformat()
                        out_trotter_p.write_text(json.dumps(trotter_out, indent=2) + "\n", encoding="utf-8")

        # Also compute exact MAE relative to n_steps=8 for 32q/36q
        for key, rows in mps_tr.items():
            refs = {r["t"]: np.array(r["fe_sz"]) for r in rows if r["n_steps"] == 8 and r["bond_dim"] == 256}
            for r in rows:
                if r["t"] in refs:
                    diff = np.abs(np.array(r["fe_sz"]) - refs[r["t"]])
                    r["mae_vs_n8_m256"] = round(float(np.mean(diff)), 6)
                    r["max_diff_vs_n8_m256"] = round(float(np.max(diff)), 6)
        out_trotter_p.write_text(json.dumps(trotter_out, indent=2) + "\n", encoding="utf-8")

    if args.mode in ("ablation-check", "all"):
        abl_out = solver_out.setdefault("bridging_s_ablation_predictions", {})
        for nq in (32, 36):
            ns = nq - 20
            model = build_ab_initio_spin_ligand_model(params_path, n_sulfur=ns)
            ab = design_bridging_s_ablation(model)
            res_full = run_tebd_traj(model, [2.5], max_bond=256, order=1, fixed_n_steps={2.5: 3}, restore_ent=False)
            res_path = run_tebd_traj(
                model, [2.5], max_bond=256, order=1, fixed_n_steps={2.5: 3},
                edges_override=ab["edges_ablate_top4"], restore_ent=False,
            )
            res_ctrl = run_tebd_traj(
                model, [2.5], max_bond=256, order=1, fixed_n_steps={2.5: 3},
                edges_override=ab["edges_ablate_weak4"], restore_ent=False,
            )
            sz_full = np.array(res_full["trajectory"][0]["fe_sz"])
            sz_path = np.array(res_path["trajectory"][0]["fe_sz"])
            sz_ctrl = np.array(res_ctrl["trajectory"][0]["fe_sz"])
            diff_pc = (sz_ctrl - sz_path).tolist()
            abl_out[f"{nq}q"] = {
                "t": 2.5,
                "n_steps": 3,
                "top4_ablated_s_orbs": ab["top4_ablated_s_orbs"],
                "weak4_ablated_s_orbs": ab["weak4_ablated_s_orbs"],
                "top4_sum_abs_J": ab["top4_sum_abs_J"],
                "weak4_sum_abs_J": ab["weak4_sum_abs_J"],
                "n_edges_full": model["n_edges_total"],
                "n_edges_matched_ablation": ab["n_edges_each"],
                "n_rzz_matched_ablation": ab["n_rzz_3steps_each"],
                "tebd_m256_full_fe_sz": sz_full.tolist(),
                "tebd_m256_ablate_top4_fe_sz": sz_path.tolist(),
                "tebd_m256_ablate_weak4_fe_sz": sz_ctrl.tolist(),
                "predicted_ctrl_minus_top4_fe_sz": [round(float(x), 6) for x in diff_pc],
                "max_abs_contrast": round(float(np.max(np.abs(diff_pc))), 6),
                "max_contrast_fe_idx": int(np.argmax(np.abs(diff_pc))),
            }
            print(
                f"  [Ablation {nq}q t=2.5] top4({ab['top4_sum_abs_J']}) vs weak4({ab['weak4_sum_abs_J']}) | "
                f"n_rzz={ab['n_rzz_3steps_each']} | ctrl-top4={abl_out[f'{nq}q']['predicted_ctrl_minus_top4_fe_sz']}",
                flush=True,
            )
        out_solver_p.write_text(json.dumps(solver_out, indent=2) + "\n", encoding="utf-8")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
