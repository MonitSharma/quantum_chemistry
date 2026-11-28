"""Gates 2-5 Auditor: Independent fresh-process state retention, Rayleigh replay, spin/sector purity & convergence verifier.

Supports three retained-state formats:
  1. `product-space`: .npz with (U, S [or S_alpha, S_beta], c, energy_eh, fcidump_sha256)
  2. `sparse-ci`:     .npz with (pairs [or alpha, beta], c [or x], U, energy_eh, fcidump_sha256)
  3. `dmrg-mps`:      persisted block2 MPS directory + run record JSON (replayed from a read-only copy)

Strict scientific gates enforced (fail-closed):
  - Gate 2 (State Retention): persisted file/checkpoint exists on disk with SHA-256 / manifest.
  - Gate 3 (Fresh-Process Rayleigh Replay): |Delta E_replay| < 1e-8 Eh, |norm - 1| < 1e-8.
  - Gate 4 (Sector & Spin Purity): exact (N_alpha, N_beta, M_S=0) on every determinant/sector;
    |<S^2>| < 1e-5 for singlets; hard rejection of penalty eigenvalues or penalized residuals.
  - Gate 5 (Convergence & Physical Residual):
    * Selected-CI: spin-complete support AND physical projected residual ||(H_sub - E)c|| < 1e-7 Eh.
    * DMRG/MPS: discarded weight, sweep stability, and 2-site vs 1-site checkpoint consistency
      (rejects false convergence claims when energy is still dropping or transition is unverified).

Never mutates source checkpoints or writes next to worker inputs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import shutil
import sys
import tempfile
import time
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path
from typing import Any

import numpy as np

AUDIT_DIR = Path(__file__).resolve().parent
REPO_ROOT = AUDIT_DIR.parents[1]
if str(AUDIT_DIR) not in sys.path:
    sys.path.insert(0, str(AUDIT_DIR))
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from audit_hamiltonian import (  # noqa: E402
    DEFAULT_CANONICAL,
    DEFAULT_ORTHO_TOL,
    audit_hamiltonian,
    read_fcidump,
    rotate_integrals,
    sha256_file,
)

NORM_TOL = 1e-8
REPLAY_TOL = 1e-8
RESIDUAL_TOL = 1e-7
S2_TOL = 1e-5


def _bit_count(x: int) -> int:
    return int(x).bit_count()


def _parity_below(mask: int, orb: int) -> int:
    return (mask & ((1 << orb) - 1)).bit_count() & 1


def _slater_condon_element(
    da: int, db: int, ea: int, eb: int, h1: np.ndarray, eri: np.ndarray, norb: int
) -> float:
    """Exact Slater-Condon matrix element <ea, eb | H_el | da, db> in physicist/chemist ERI (pq|rs) convention.

    Spin-orbital ordering: alpha orbitals 0..norb-1, then beta orbitals norb..2*norb-1.
    """
    diff_a = da ^ ea
    diff_b = db ^ eb
    na_diff = diff_a.bit_count() // 2
    nb_diff = diff_b.bit_count() // 2
    n_exc = na_diff + nb_diff
    if n_exc > 2:
        return 0.0

    def occ_list(m: int) -> list[int]:
        return [p for p in range(norb) if (m >> p) & 1]

    if n_exc == 0:
        oa = occ_list(da)
        ob = occ_list(db)
        val = sum(h1[p, p] for p in oa) + sum(h1[p, p] for p in ob)
        # Same-spin alpha-alpha
        for idx_i, i in enumerate(oa):
            for j in oa[idx_i + 1 :]:
                val += eri[i, i, j, j] - eri[i, j, j, i]
        # Same-spin beta-beta
        for idx_i, i in enumerate(ob):
            for j in ob[idx_i + 1 :]:
                val += eri[i, i, j, j] - eri[i, j, j, i]
        # Opposite-spin alpha-beta
        for i in oa:
            for j in ob:
                val += eri[i, i, j, j]
        return float(val)

    def sign_single(mask: int, rem: int, add: int) -> float:
        p1 = _parity_below(mask, rem)
        m1 = mask ^ (1 << rem)
        p2 = _parity_below(m1, add)
        return -1.0 if ((p1 ^ p2) & 1) else 1.0

    def sign_double_same(mask: int, r1: int, r2: int, a1: int, a2: int) -> float:
        # Apply a_{a1}^+ a_{a2}^+ a_{r2} a_{r1}
        s = _parity_below(mask, r1)
        m = mask ^ (1 << r1)
        s ^= _parity_below(m, r2)
        m ^= 1 << r2
        s ^= _parity_below(m, a2)
        m ^= 1 << a2
        s ^= _parity_below(m, a1)
        return -1.0 if (s & 1) else 1.0

    if n_exc == 1:
        oa = occ_list(da)
        ob = occ_list(db)
        if na_diff == 1:
            rem = (da & ~ea).bit_length() - 1
            add = (ea & ~da).bit_length() - 1
            sgn = sign_single(da, rem, add)
            val = h1[add, rem]
            for j in oa:
                if j != rem:
                    val += eri[add, rem, j, j] - eri[add, j, j, rem]
            for j in ob:
                val += eri[add, rem, j, j]
            return float(sgn * val)
        else:
            rem = (db & ~eb).bit_length() - 1
            add = (eb & ~db).bit_length() - 1
            sgn = sign_single(db, rem, add)
            val = h1[add, rem]
            for j in ob:
                if j != rem:
                    val += eri[add, rem, j, j] - eri[add, j, j, rem]
            for j in oa:
                val += eri[add, rem, j, j]
            return float(sgn * val)

    # n_exc == 2
    if na_diff == 2:
        rems = [p for p in range(norb) if ((da & ~ea) >> p) & 1]
        adds = [p for p in range(norb) if ((ea & ~da) >> p) & 1]
        r1, r2 = rems[0], rems[1]
        a1, a2 = adds[0], adds[1]
        sgn = sign_double_same(da, r1, r2, a1, a2)
        return float(sgn * (eri[a1, r1, a2, r2] - eri[a1, r2, a2, r1]))
    if nb_diff == 2:
        rems = [p for p in range(norb) if ((db & ~eb) >> p) & 1]
        adds = [p for p in range(norb) if ((eb & ~db) >> p) & 1]
        r1, r2 = rems[0], rems[1]
        a1, a2 = adds[0], adds[1]
        sgn = sign_double_same(db, r1, r2, a1, a2)
        return float(sgn * (eri[a1, r1, a2, r2] - eri[a1, r2, a2, r1]))

    # Opposite-spin double: 1 alpha, 1 beta
    ra = (da & ~ea).bit_length() - 1
    aa = (ea & ~da).bit_length() - 1
    rb = (db & ~eb).bit_length() - 1
    ab = (eb & ~db).bit_length() - 1
    # Alpha moves happen before beta in spin-orbital order; parity of beta operators past alpha
    # cancels because there is one alpha annihilation + one alpha creation (net 0 alpha parity change).
    sgn = sign_single(da, ra, aa) * sign_single(db, rb, ab)
    return float(sgn * eri[aa, ra, ab, rb])


def _s2_element_ms0(da: int, db: int, ea: int, eb: int, norb: int) -> float:
    """Exact <ea, eb | S^2 | da, db> for M_S = 0 (S^2 = S_- S_+)."""
    if da == ea and db == eb:
        return float((db & ~da).bit_count())
    # Must flip one beta-only p -> alpha, and one alpha-only q -> beta (p != q)
    # So ea = da | (1<<p) ^ (1<<q), eb = db ^ (1<<p) | (1<<q)
    a_add = ea & ~da
    a_rem = da & ~ea
    b_add = eb & ~db
    b_rem = db & ~eb
    if (
        a_add.bit_count() == 1
        and a_rem.bit_count() == 1
        and b_add == a_rem
        and b_rem == a_add
    ):
        p = a_add.bit_length() - 1
        q = a_rem.bit_length() - 1
        if p == q or ((da >> p) & 1) or not ((db >> p) & 1) or not ((da >> q) & 1) or ((db >> q) & 1):
            return 0.0
        # Apply a_{q,b}^+ a_{q,a} a_{p,a}^+ a_{p,b} in alpha-first spin-orbital order:
        # Step 1: annihilate (p, beta): passes all alpha + beta<p
        n_alpha = da.bit_count()
        s = (n_alpha + _parity_below(db, p)) & 1
        db1 = db ^ (1 << p)
        # Step 2: create (p, alpha): passes alpha<p
        s ^= _parity_below(da, p)
        da1 = da | (1 << p)
        # Step 3: annihilate (q, alpha): passes alpha1<q
        s ^= _parity_below(da1, q)
        da2 = da1 ^ (1 << q)
        # Step 4: create (q, beta): passes all alpha2 (=n_alpha) + beta1<q
        s ^= (n_alpha + _parity_below(db1, q)) & 1
        return -1.0 if (s & 1) else 1.0
    return 0.0


def evaluate_sparse_pure_numpy(
    pairs: np.ndarray, c: np.ndarray, h1: np.ndarray, eri: np.ndarray, ecore: float, norb: int
) -> dict[str, float]:
    """Independent pure-NumPy evaluator for small selected-CI spaces (<= 4096 dets)."""
    dim = len(pairs)
    H = np.zeros((dim, dim), dtype=np.float64)
    S2 = np.zeros((dim, dim), dtype=np.float64)
    pa = [int(x) for x in pairs[:, 0]]
    pb = [int(x) for x in pairs[:, 1]]
    for i in range(dim):
        da, db = pa[i], pb[i]
        H[i, i] = _slater_condon_element(da, db, da, db, h1, eri, norb)
        S2[i, i] = _s2_element_ms0(da, db, da, db, norb)
        for j in range(i + 1, dim):
            ea, eb = pa[j], pb[j]
            hij = _slater_condon_element(da, db, ea, eb, h1, eri, norb)
            if hij != 0.0:
                H[i, j] = H[j, i] = hij
            sij = _s2_element_ms0(da, db, ea, eb, norb)
            if sij != 0.0:
                S2[i, j] = S2[j, i] = sij
    x = c / np.linalg.norm(c)
    hx = H @ x
    e_el = float(np.vdot(x, hx))
    res = float(np.linalg.norm(hx - e_el * x))
    s2 = float(np.vdot(x, S2 @ x))
    return {
        "replay_energy_eh": e_el + ecore,
        "physical_residual_eh": res,
        "s2": s2,
        "evaluator": "independent_pure_numpy_slater_condon",
    }


def check_sector_and_spin_closure(
    pairs: np.ndarray, norb: int, nalpha: int, nbeta: int
) -> dict[str, Any]:
    """Verify exact (N_alpha, N_beta, M_S=0), bit bounds, uniqueness, and spin completeness."""
    max_mask = (1 << norb) - 1
    bad_alpha = 0
    bad_beta = 0
    out_of_bounds = 0
    seen: set[tuple[int, int]] = set()
    duplicates = 0
    patterns: dict[tuple[int, int], int] = {}

    for row in pairs:
        a, b = int(row[0]), int(row[1])
        if a < 0 or b < 0 or (a & ~max_mask) or (b & ~max_mask):
            out_of_bounds += 1
        if a.bit_count() != nalpha:
            bad_alpha += 1
        if b.bit_count() != nbeta:
            bad_beta += 1
        key = (a, b)
        if key in seen:
            duplicates += 1
        else:
            seen.add(key)
            pat = (a & b, a ^ b)
            patterns[pat] = patterns.get(pat, 0) + 1

    expected_spin_closed_dim = 0
    missing_spin_partners = 0
    if nalpha == nbeta and bad_alpha == 0 and bad_beta == 0 and out_of_bounds == 0:
        for (d, o), count in patterns.items():
            n_open = o.bit_count()
            need = math.comb(n_open, n_open // 2)
            expected_spin_closed_dim += need
            if count != need:
                missing_spin_partners += need - count
        spin_closed = missing_spin_partners == 0 and len(seen) == expected_spin_closed_dim
    else:
        spin_closed = False

    return {
        "dimension": int(len(pairs)),
        "unique_determinants": len(seen),
        "duplicate_determinants": duplicates,
        "out_of_bounds_determinants": out_of_bounds,
        "bad_nalpha_count": bad_alpha,
        "bad_nbeta_count": bad_beta,
        "ms2_exact_zero": (nalpha == nbeta) and (bad_alpha == 0) and (bad_beta == 0),
        "n_spatial_patterns": len(patterns),
        "expected_spin_closed_dim": expected_spin_closed_dim,
        "missing_spin_partners": missing_spin_partners,
        "spin_closed": spin_closed,
    }


def _check_penalty_smuggling(z_files: list[str], z: Any, physical_e: float, recorded_e: float | None, s2: float) -> tuple[bool, list[str]]:
    """Reject claims where a spin-penalized eigenvalue or penalized residual is used as physical energy."""
    defects: list[str] = []
    if recorded_e is None:
        return False, ["Missing recorded energy_eh in state file or CLI --recorded-energy"]
    # Check explicit penalty fields if stored in the NPZ
    if "penalized_energy_eh" in z_files:
        e_pen = float(z["penalized_energy_eh"])
        if abs(recorded_e - e_pen) < 1e-12 and abs(e_pen - physical_e) >= REPLAY_TOL:
            defects.append(
                f"Penalty eigenvalue smuggled as energy_eh: recorded={recorded_e:.12f} == "
                f"penalized={e_pen:.12f} != physical={physical_e:.12f}"
            )
    if "s2_penalty" in z_files and abs(s2) > 1e-12:
        lam = float(z["s2_penalty"])
        if lam > 0 and abs((recorded_e - physical_e) - lam * s2) < 1e-9 and abs(recorded_e - physical_e) >= REPLAY_TOL:
            defects.append(
                f"Recorded energy appears to include spin penalty lambda*<S^2> "
                f"(lambda={lam}, <S^2>={s2:.3e}, delta={recorded_e - physical_e:.3e} Eh)"
            )
    return len(defects) == 0, defects


def audit_selected_ci(
    mode: str,
    state_path: Path,
    fcidump_path: Path,
    *,
    system: str | None = None,
    geometry: str | None = None,
    expected_sha256: list[str] | None = None,
    canonical_path: Path = DEFAULT_CANONICAL,
    recorded_energy_override: float | None = None,
    pyscf_check: bool = False,
    allow_non_singlet: bool = False,
    pure_numpy_limit: int = 4096,
) -> dict[str, Any]:
    t0 = time.time()
    defects: list[str] = []
    checks: dict[str, bool] = {}

    if not state_path.is_file():
        return {
            "schema_version": 1,
            "gates": ["gate_2_state_retention", "gate_3_rayleigh_replay", "gate_4_sector_spin_purity", "gate_5_convergence_residual"],
            "mode": mode,
            "status": "FAIL",
            "checks": {"state_file_exists": False},
            "defects": [f"Persisted state file not found: {state_path}"],
        }

    checks["state_file_exists"] = True
    state_sha = sha256_file(state_path)
    Z = np.load(state_path, allow_pickle=False)

    # Load U from state file (or identity if absent only when explicitly flagged? No: require U!)
    if "U" not in Z.files:
        return {
            "schema_version": 1,
            "gates": ["gate_1_hamiltonian_provenance", "gate_2_state_retention"],
            "mode": mode,
            "status": "FAIL",
            "checks": {"state_file_exists": True, "u_matrix_present": False},
            "defects": [f"State file {state_path} missing orbital transform 'U'"],
        }
    U = np.asarray(Z["U"], dtype=np.float64)

    # Gate 1 check on source FCIDUMP + U
    ham_audit = audit_hamiltonian(
        fcidump_path,
        system=system,
        geometry=geometry,
        expected_sha256=expected_sha256,
        canonical_path=canonical_path,
        u_matrix=U,
        ortho_tol=DEFAULT_ORTHO_TOL,
    )
    checks["gate_1_hamiltonian_and_u"] = ham_audit["status"] == "PASS"
    if not checks["gate_1_hamiltonian_and_u"]:
        defects.extend([f"Gate 1: {d}" for d in ham_audit["defects"]])

    src = read_fcidump(fcidump_path)
    # Verify embedded fcidump_sha256 matches source FCIDUMP (raw, LF, or CRLF)
    if "fcidump_sha256" in Z.files:
        emb_sha = str(Z["fcidump_sha256"])
        emb_ok = emb_sha in {src["sha256"], src["sha256_lf"], src["sha256_crlf"]}
        checks["state_fcidump_sha256_match"] = emb_ok
        if not emb_ok:
            defects.append(f"State embedded fcidump_sha256={emb_sha} != source FCIDUMP {src['sha256']}")
    else:
        checks["state_fcidump_sha256_match"] = False
        defects.append("State file missing embedded fcidump_sha256 provenance")

    recorded_e = recorded_energy_override
    if recorded_e is None and "energy_eh" in Z.files:
        recorded_e = float(Z["energy_eh"])

    h1_rot, eri_rot = rotate_integrals(src["h1"], src["eri"], U)
    norb = src["norb"]
    nalpha, nbeta = src["nalpha"], src["nbeta"]

    # Unpack state vector & determinants
    if mode == "product-space":
        if "S" in Z.files:
            S_a = np.asarray(Z["S"], dtype=np.int64)
            S_b = S_a
        elif "S_alpha" in Z.files and "S_beta" in Z.files:
            S_a = np.asarray(Z["S_alpha"], dtype=np.int64)
            S_b = np.asarray(Z["S_beta"], dtype=np.int64)
        else:
            raise ValueError("product-space .npz requires S or (S_alpha, S_beta)")
        c_mat = np.ascontiguousarray(Z["c"], dtype=np.float64)
        if c_mat.shape != (len(S_a), len(S_b)):
            raise ValueError(f"CI matrix shape {c_mat.shape} != ({len(S_a)}, {len(S_b)})")
        norm = float(np.linalg.norm(c_mat))
        finite = bool(np.isfinite(c_mat).all()) and norm > 0.0
        dim = int(len(S_a) * len(S_b))

        # Sector checks on half-strings
        max_mask = (1 << norb) - 1
        bad_a = sum(1 for s in S_a if int(s) < 0 or (int(s) & ~max_mask) or int(s).bit_count() != nalpha)
        bad_b = sum(1 for s in S_b if int(s) < 0 or (int(s) & ~max_mask) or int(s).bit_count() != nbeta)
        dup_a = len(S_a) - len(set(int(s) for s in S_a))
        dup_b = len(S_b) - len(set(int(s) for s in S_b))
        same_half_sets = np.array_equal(np.sort(S_a), np.sort(S_b))
        sector_info = {
            "n_alpha_strings": int(len(S_a)),
            "n_beta_strings": int(len(S_b)),
            "dimension": dim,
            "bad_alpha_strings": bad_a,
            "bad_beta_strings": bad_b,
            "duplicate_alpha_strings": dup_a,
            "duplicate_beta_strings": dup_b,
            "ms2_exact_zero": (nalpha == nbeta) and (bad_a == 0) and (bad_b == 0),
            "symmetric_product_space": bool(same_half_sets),
            "spin_closed": bool(same_half_sets and bad_a == 0 and bad_b == 0 and dup_a == 0 and dup_b == 0),
        }

        if not finite:
            raise ValueError("Non-finite or zero-norm wavefunction vector")

        # Evaluate via psci if available & large, or pure numpy for small spaces
        psci_dir = REPO_ROOT / "scripts/product_space_sci"
        eval_res: dict[str, Any]
        if dim <= pure_numpy_limit:
            pairs = np.array([(int(a), int(b)) for a in S_a for b in S_b], dtype=np.int64)
            eval_res = evaluate_sparse_pure_numpy(pairs, c_mat.ravel(), h1_rot, eri_rot, src["ecore"], norb)
        else:
            if str(psci_dir) not in sys.path:
                sys.path.insert(0, str(psci_dir))
            from psci import ProductSpace

            P = ProductSpace(h1_rot, eri_rot, norb, (nalpha, nbeta), S_a, S_b, ecore=src["ecore"])
            x = c_mat / norm
            hx = P.sigma(x)
            e_el = float(np.vdot(x, hx))
            res = float(np.linalg.norm(hx - e_el * x))
            s2 = float(P.s2(x))
            eval_res = {
                "replay_energy_eh": e_el + src["ecore"],
                "physical_residual_eh": res,
                "s2": s2,
                "evaluator": "psci.ProductSpace",
            }

        if pyscf_check:
            from pyscf.fci import addons, cistring, direct_spin1, spin_op

            allS = cistring.make_strings(range(norb), nalpha)
            pos = {int(s): i for i, s in enumerate(allS)}
            ia = np.array([pos[int(s)] for s in S_a])
            ib = np.array([pos[int(s)] for s in S_b])
            full = np.zeros((len(allS), len(allS)), dtype=np.float64)
            full[np.ix_(ia, ib)] = c_mat / norm
            eval_res["pyscf_energy_eh"] = float(direct_spin1.energy(h1_rot, eri_rot, full, norb, (nalpha, nbeta)) + src["ecore"])
            eval_res["pyscf_s2"] = float(spin_op.spin_square0(full, norb, (nalpha, nbeta))[0])
            canon = addons.transform_ci(full, (nalpha, nbeta), U.T)
            eval_res["pyscf_energy_fcidump_basis_eh"] = float(
                direct_spin1.energy(src["h1"], src["eri"], canon, norb, (nalpha, nbeta)) + src["ecore"]
            )

    elif mode == "sparse-ci":
        if "pairs" in Z.files:
            pairs = np.asarray(Z["pairs"], dtype=np.int64)
        elif "alpha" in Z.files and "beta" in Z.files:
            pairs = np.column_stack([np.asarray(Z["alpha"], dtype=np.int64), np.asarray(Z["beta"], dtype=np.int64)])
        else:
            raise ValueError("sparse-ci .npz requires 'pairs' or ('alpha', 'beta')")
        c_key = "c" if "c" in Z.files else ("x" if "x" in Z.files else None)
        if c_key is None:
            raise ValueError("sparse-ci .npz requires coefficient array 'c' or 'x'")
        c_vec = np.ascontiguousarray(Z[c_key], dtype=np.float64).ravel()
        if pairs.ndim != 2 or pairs.shape[1] != 2 or len(pairs) != len(c_vec):
            raise ValueError(f"Mismatched pairs shape {pairs.shape} and c length {len(c_vec)}")
        norm = float(np.linalg.norm(c_vec))
        finite = bool(np.isfinite(c_vec).all()) and norm > 0.0
        sector_info = check_sector_and_spin_closure(pairs, norb, nalpha, nbeta)
        if not finite:
            raise ValueError("Non-finite or zero-norm wavefunction vector")

        sector_valid = (
            sector_info["duplicate_determinants"] == 0
            and sector_info["out_of_bounds_determinants"] == 0
            and sector_info["bad_nalpha_count"] == 0
            and sector_info["bad_nbeta_count"] == 0
        )
        if not sector_valid:
            eval_res = {
                "replay_energy_eh": None,
                "physical_residual_eh": None,
                "s2": None,
                "evaluator": "skipped_invalid_sector",
            }
        elif len(pairs) <= pure_numpy_limit:
            eval_res = evaluate_sparse_pure_numpy(pairs, c_vec, h1_rot, eri_rot, src["ecore"], norb)
        else:
            from chemistry.spinsafe.sparse import SparseHamiltonian

            op = SparseHamiltonian(h1_rot, eri_rot, norb, (nalpha, nbeta), pairs, ecore=src["ecore"])
            diag = op.diagnostics(c_vec / norm)
            eval_res = {
                "replay_energy_eh": float(diag["energy_eh"]),
                "physical_residual_eh": float(diag["physical_residual_eh"]),
                "s2": float(diag["s2"]),
                "evaluator": "chemistry.spinsafe.sparse.SparseHamiltonian",
            }

        if pyscf_check and sector_valid:
            from pyscf.fci import cistring, direct_spin1, spin_op

            allA = cistring.make_strings(range(norb), nalpha)
            allB = cistring.make_strings(range(norb), nbeta)
            posA = {int(s): i for i, s in enumerate(allA)}
            posB = {int(s): i for i, s in enumerate(allB)}
            full = np.zeros((len(allA), len(allB)), dtype=np.float64)
            x = c_vec / norm
            for k, (a, b) in enumerate(pairs):
                full[posA[int(a)], posB[int(b)]] = x[k]
            eval_res["pyscf_energy_eh"] = float(direct_spin1.energy(h1_rot, eri_rot, full, norb, (nalpha, nbeta)) + src["ecore"])
            eval_res["pyscf_s2"] = float(spin_op.spin_square0(full, norb, (nalpha, nbeta))[0])
    else:
        raise ValueError(f"Unsupported mode: {mode}")

    # Gate checks
    checks["unit_norm"] = bool(finite and abs(norm - 1.0) < NORM_TOL)
    if not checks["unit_norm"]:
        defects.append(f"Gate 3: norm={norm:.12f} deviates from 1.0 by {abs(norm - 1.0):.3e} >= {NORM_TOL:.1e}")

    sector_ok = bool(
        sector_info.get("ms2_exact_zero", False)
        and sector_info.get("bad_nalpha_count", sector_info.get("bad_alpha_strings", 0)) == 0
        and sector_info.get("bad_nbeta_count", sector_info.get("bad_beta_strings", 0)) == 0
        and sector_info.get("duplicate_determinants", 0) == 0
        and sector_info.get("duplicate_alpha_strings", 0) == 0
        and sector_info.get("duplicate_beta_strings", 0) == 0
        and sector_info.get("out_of_bounds_determinants", 0) == 0
    )
    checks["sector_purity"] = sector_ok
    if not sector_ok:
        defects.append(f"Gate 4: sector purity failed: {sector_info}")

    checks["spin_closed_support"] = bool(sector_info.get("spin_closed", False))
    if not checks["spin_closed_support"]:
        defects.append("Gate 5: selected-CI support is not spin-complete (configuration-closed)")

    e_rep = eval_res.get("replay_energy_eh")
    r_phys = eval_res.get("physical_residual_eh")
    s2_val = eval_res.get("s2")

    if e_rep is not None and recorded_e is not None:
        delta_e = float(e_rep - recorded_e)
        checks["rayleigh_replay_match"] = abs(delta_e) < REPLAY_TOL
        if not checks["rayleigh_replay_match"]:
            defects.append(f"Gate 3: |E_replay - E_recorded| = {abs(delta_e):.3e} Eh >= {REPLAY_TOL:.1e} Eh")
        pen_ok, pen_defects = _check_penalty_smuggling(list(Z.files), Z, e_rep, recorded_e, float(s2_val or 0.0))
        checks["no_penalty_eigenvalue_smuggling"] = pen_ok
        defects.extend(pen_defects)
    else:
        delta_e = None
        checks["rayleigh_replay_match"] = False
        checks["no_penalty_eigenvalue_smuggling"] = False
        defects.append("Gate 3: replay energy or recorded energy unavailable")

    if s2_val is not None:
        checks["singlet_spin_purity"] = True if allow_non_singlet else (abs(s2_val) < S2_TOL)
        if not checks["singlet_spin_purity"]:
            defects.append(f"Gate 4: |<S^2>| = {abs(s2_val):.3e} >= {S2_TOL:.1e} (not a pure singlet)")
    else:
        checks["singlet_spin_purity"] = False

    if r_phys is not None:
        checks["physical_projected_residual"] = r_phys < RESIDUAL_TOL
        if not checks["physical_projected_residual"]:
            defects.append(f"Gate 5: physical projected residual {r_phys:.3e} Eh >= {RESIDUAL_TOL:.1e} Eh")
    else:
        checks["physical_projected_residual"] = False

    if pyscf_check and e_rep is not None and "pyscf_energy_eh" in eval_res:
        checks["pyscf_energy_crosscheck"] = abs(eval_res["pyscf_energy_eh"] - e_rep) < REPLAY_TOL
        if not checks["pyscf_energy_crosscheck"]:
            defects.append(f"Gate 3: PySCF cross-check mismatch {abs(eval_res['pyscf_energy_eh'] - e_rep):.3e} Eh")
        if "pyscf_energy_fcidump_basis_eh" in eval_res:
            checks["pyscf_fcidump_basis_crosscheck"] = abs(eval_res["pyscf_energy_fcidump_basis_eh"] - e_rep) < REPLAY_TOL
            if not checks["pyscf_fcidump_basis_crosscheck"]:
                defects.append("Gate 1/3: PySCF FCIDUMP-basis back-rotation energy mismatch")

    passed = all(checks.values())
    return {
        "schema_version": 1,
        "gates": ["gate_2_state_retention", "gate_3_rayleigh_replay", "gate_4_sector_spin_purity", "gate_5_convergence_residual"],
        "mode": mode,
        "tool": "results/audits/audit_state_replay.py",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PASS" if passed else "FAIL",
        "state_path": str(state_path.resolve()),
        "state_sha256": state_sha,
        "recorded_energy_eh": recorded_e,
        "replay_energy_eh": e_rep,
        "delta_eh": delta_e,
        "norm": norm,
        "s2": s2_val,
        "physical_residual_eh": r_phys,
        "sector_info": sector_info,
        "evaluator_details": eval_res,
        "hamiltonian_audit_status": ham_audit["status"],
        "tolerances": {
            "norm": NORM_TOL,
            "replay_eh": REPLAY_TOL,
            "physical_residual_eh": RESIDUAL_TOL,
            "s2": S2_TOL,
        },
        "checks": checks,
        "defects": defects,
        "wall_s": time.time() - t0,
    }


def audit_dmrg_mps(
    mps_dir: Path,
    fcidump_path: Path,
    record_path: Path,
    *,
    system: str | None = None,
    geometry: str | None = None,
    expected_sha256: list[str] | None = None,
    canonical_path: Path = DEFAULT_CANONICAL,
    u_file: Path | None = None,
    u_key: str | None = None,
    tag: str = "KET",
    threads: int = 4,
    stack_gib: float = 8.0,
    metadata_only: bool = False,
) -> dict[str, Any]:
    """Fresh-process DMRG/MPS audit on a read-only copy of the retained MPS scratch directory."""
    t0 = time.time()
    defects: list[str] = []
    checks: dict[str, bool] = {}

    if not record_path.is_file():
        return {"schema_version": 1, "mode": "dmrg-mps", "status": "FAIL", "defects": [f"Missing record JSON: {record_path}"]}
    rec = json.loads(record_path.read_text(encoding="utf-8"))

    # Gate 2: Check retained MPS directory exists & non-empty
    mps_exists = mps_dir.is_dir() and any(mps_dir.iterdir())
    checks["mps_checkpoint_retained"] = mps_exists
    if not mps_exists:
        defects.append(f"Gate 2: MPS directory missing or empty: {mps_dir}")

    # Gate 1: Source FCIDUMP + optional U
    u_path = u_file or (Path(rec["basis_file"]) if rec.get("basis_file") else None)
    ham_audit = audit_hamiltonian(
        fcidump_path,
        system=system,
        geometry=geometry,
        expected_sha256=expected_sha256,
        canonical_path=canonical_path,
        u_path=u_path,
        u_key=u_key,
    )
    checks["gate_1_hamiltonian_and_u"] = ham_audit["status"] == "PASS"
    if not checks["gate_1_hamiltonian_and_u"]:
        defects.extend([f"Gate 1: {d}" for d in ham_audit["defects"]])

    # Gate 5: Convergence & 2-site vs 1-site transition audit on metadata
    claimed_converged = bool(rec.get("ground_state_convergence_claim", rec.get("converged", False)))
    dw = rec.get("discarded_weight")
    last_step_delta = rec.get("last_step_energy_change_eh")
    sweep_e = rec.get("sweep_energy_eh")
    polish_e = rec.get("polish_energy_eh")
    recorded_e = rec.get("energy_eh")

    transition_gap_eh = (
        abs(float(polish_e) - float(sweep_e))
        if (sweep_e is not None and polish_e is not None)
        else None
    )
    # Check if 2-site vs 1-site transition gap is large (> 1e-5 Eh) without dual-checkpoint explanation
    dual_checkpoints_retained = bool(rec.get("twosite_checkpoint_replayed") and rec.get("onesite_checkpoint_replayed"))
    if transition_gap_eh is not None and transition_gap_eh > 1e-5 and not dual_checkpoints_retained:
        checks["twosite_onesite_transition_audited"] = False
        defects.append(
            f"Gate 5: 2-site vs 1-site energy difference = {transition_gap_eh:.3e} Eh (> 1e-5 Eh) "
            "without dual retained-checkpoint replay on both sides of the transition"
        )
    else:
        checks["twosite_onesite_transition_audited"] = True

    if claimed_converged:
        still_dropping = (last_step_delta is not None and abs(float(last_step_delta)) > 1e-6) or (
            dw is not None and float(dw) > 1e-8
        )
        checks["convergence_claim_justified"] = not still_dropping and checks["twosite_onesite_transition_audited"]
        if not checks["convergence_claim_justified"]:
            defects.append(
                f"Gate 5: converged=True rejected (discarded_weight={dw}, last_step_delta={last_step_delta}, "
                f"transition_gap={transition_gap_eh})"
            )
    else:
        checks["convergence_claim_justified"] = True

    replay_metrics: dict[str, Any] = {}
    if not metadata_only and mps_exists:
        try:
            from pyblock2.driver.core import DMRGDriver, SymmetryTypes
        except ImportError as exc:
            checks["pyblock2_replay_executed"] = False
            defects.append(f"Gate 3: pyblock2 unavailable in this environment ({exc}); run on SMU")
        else:
            src = read_fcidump(fcidump_path)
            U = np.eye(src["norb"], dtype=np.float64)
            if u_path is not None and u_path.is_file():
                from audit_hamiltonian import load_matrix_u

                U, _ = load_matrix_u(u_path, u_key)
            h1_rot, eri_rot = rotate_integrals(src["h1"], src["eri"], U)
            order = rec.get("site_to_orbital") or rec.get("order") or list(range(src["norb"]))
            idx = np.asarray(order, dtype=int)
            with tempfile.TemporaryDirectory(prefix="audit_mps_copy_") as tmpdir:
                tmp_scratch = Path(tmpdir) / "scratch"
                shutil.copytree(mps_dir, tmp_scratch)
                drv = DMRGDriver(
                    scratch=str(tmp_scratch),
                    symm_type=SymmetryTypes.SU2,
                    n_threads=threads,
                    stack_mem=int(stack_gib * (2**30)),
                )
                drv.initialize_system(n_sites=src["norb"], n_elec=src["nelec"], spin=src["ms2"])
                mpo = drv.get_qc_mpo(
                    h1e=h1_rot[np.ix_(idx, idx)],
                    g2e=eri_rot[np.ix_(idx, idx, idx, idx)],
                    ecore=src["ecore"],
                    iprint=0,
                )
                ket = drv.copy_mps(drv.load_mps(tag=tag), tag="AUDIT_REPLAY")
                norm = float(drv.expectation(ket, drv.get_identity_mpo(), ket))
                e_rep = float(drv.expectation(ket, mpo, ket) / norm)
                s2_val = float(drv.expectation(ket, drv.get_spin_square_mpo(iprint=0), ket) / norm)
                delta_e = None if recorded_e is None else float(e_rep - float(recorded_e))
                replay_metrics = {
                    "replay_energy_eh": e_rep,
                    "recorded_energy_eh": recorded_e,
                    "delta_eh": delta_e,
                    "norm": norm,
                    "s2": s2_val,
                    "bond_dim": int(ket.info.bond_dim),
                }
                checks["pyblock2_replay_executed"] = True
                checks["unit_norm"] = abs(norm - 1.0) < NORM_TOL
                checks["rayleigh_replay_match"] = delta_e is not None and abs(delta_e) < REPLAY_TOL
                checks["singlet_spin_purity"] = abs(s2_val) < S2_TOL
                if not checks["unit_norm"]:
                    defects.append(f"Gate 3: MPS norm={norm:.12f} out of tolerance")
                if not checks["rayleigh_replay_match"]:
                    defects.append(f"Gate 3: MPS |Delta E_replay|={delta_e} >= {REPLAY_TOL:.1e} Eh")
                if not checks["singlet_spin_purity"]:
                    defects.append(f"Gate 4: MPS |<S^2>|={abs(s2_val):.3e} >= {S2_TOL:.1e}")
    elif metadata_only:
        checks["pyblock2_replay_executed"] = False
        defects.append("Gate 3: --metadata-only mode used; full fresh-process MPS replay NOT yet executed")

    passed = all(checks.values())
    return {
        "schema_version": 1,
        "gates": ["gate_2_state_retention", "gate_3_rayleigh_replay", "gate_4_sector_spin_purity", "gate_5_convergence_residual"],
        "mode": "dmrg-mps",
        "tool": "results/audits/audit_state_replay.py",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PASS" if passed else "FAIL",
        "mps_dir": str(mps_dir.resolve()),
        "record_path": str(record_path.resolve()),
        "record_sha256": sha256_file(record_path),
        "transition_gap_eh": transition_gap_eh,
        "discarded_weight": dw,
        "last_step_energy_change_eh": last_step_delta,
        "claimed_converged": claimed_converged,
        "replay_metrics": replay_metrics,
        "hamiltonian_audit_status": ham_audit["status"],
        "checks": checks,
        "defects": defects,
        "wall_s": time.time() - t0,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    for mode in ("product-space", "sparse-ci"):
        p = sub.add_parser(mode)
        p.add_argument("state", type=Path)
        p.add_argument("--fcidump", type=Path, required=True)
        p.add_argument("--system", choices=("2fe2s", "n2", "4fe4s"), default=None)
        p.add_argument("--geometry", default=None)
        p.add_argument("--expected-sha256", action="append", default=[])
        p.add_argument("--canonical-status", type=Path, default=DEFAULT_CANONICAL)
        p.add_argument("--recorded-energy", type=float, default=None)
        p.add_argument("--pyscf", action="store_true")
        p.add_argument("--allow-non-singlet", action="store_true")
        p.add_argument("--output", type=Path, default=None)

    pm = sub.add_parser("dmrg-mps")
    pm.add_argument("--mps-dir", type=Path, required=True)
    pm.add_argument("--fcidump", type=Path, required=True)
    pm.add_argument("--record", type=Path, required=True)
    pm.add_argument("--system", choices=("2fe2s", "n2", "4fe4s"), default=None)
    pm.add_argument("--geometry", default=None)
    pm.add_argument("--expected-sha256", action="append", default=[])
    pm.add_argument("--canonical-status", type=Path, default=DEFAULT_CANONICAL)
    pm.add_argument("--u-file", type=Path, default=None)
    pm.add_argument("--u-key", default=None)
    pm.add_argument("--tag", default="KET")
    pm.add_argument("--threads", type=int, default=4)
    pm.add_argument("--stack-gib", type=float, default=8.0)
    pm.add_argument("--metadata-only", action="store_true")
    pm.add_argument("--output", type=Path, default=None)

    args = ap.parse_args(argv)
    if args.cmd in ("product-space", "sparse-ci"):
        report = audit_selected_ci(
            args.cmd,
            args.state,
            args.fcidump,
            system=args.system,
            geometry=args.geometry,
            expected_sha256=args.expected_sha256,
            canonical_path=args.canonical_status,
            recorded_energy_override=args.recorded_energy,
            pyscf_check=args.pyscf,
            allow_non_singlet=args.allow_non_singlet,
        )
    else:
        report = audit_dmrg_mps(
            args.mps_dir,
            args.fcidump,
            args.record,
            system=args.system,
            geometry=args.geometry,
            expected_sha256=args.expected_sha256,
            canonical_path=args.canonical_status,
            u_file=args.u_file,
            u_key=args.u_key,
            tag=args.tag,
            threads=args.threads,
            stack_gib=args.stack_gib,
            metadata_only=args.metadata_only,
        )

    text = json.dumps(report, indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
