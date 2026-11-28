#!/usr/bin/env python3
"""Independent SMU fresh-process verifier for [2Fe-2S] Milestone 4 Part B2 (10M deployable hybrid singlet).

Uses only PySCF (pyscf.tools.fcidump, pyscf.fci.direct_spin1, pyscf.fci.spin_op, pyscf.fci.cistring)
and NumPy — zero imports from worker solver code — to independently verify Gates 1-5 on:
  /home/hclau/swarm_runs/fe2s2/m4_prod_coo_hybrid_singlet/fe2s2_hybrid_singlet.final.npz
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import time
from pathlib import Path
from typing import Dict, Tuple

import numpy as np
from pyscf import ao2mo
from pyscf.fci import cistring, direct_spin1, spin_op
from pyscf.tools import fcidump


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_spin_closed_independent(idx: np.ndarray, norb: int, nelec: Tuple[int, int]) -> Tuple[bool, int]:
    """Verify support is configuration-complete (all spin realizations of every occupied spatial pattern)."""
    na_str = cistring.make_strings(range(norb), nelec[0])
    nb_str = cistring.make_strings(range(norb), nelec[1])
    nb_len = len(nb_str)
    ia = idx // nb_len
    ib = idx % nb_len
    sa = na_str[ia].astype(np.uint64)
    sb = nb_str[ib].astype(np.uint64)
    # Spatial pattern uniquely determined by (doubly-occupied mask = sa & sb, singly-occupied mask = sa ^ sb)
    dbl = sa & sb
    sgl = sa ^ sb
    # Count occurrences per (dbl, sgl) pair and compare against C(n_sgl, n_sgl // 2)
    keys = np.core.records.fromarrays([dbl, sgl], names="dbl,sgl")
    uniq, counts = np.unique(keys, return_counts=True)
    # Popcount of sgl
    sgl_u = uniq["sgl"]
    n_sgl = np.zeros(len(sgl_u), dtype=np.int64)
    tmp = sgl_u.copy()
    while np.any(tmp):
        n_sgl += (tmp & np.uint64(1)).astype(np.int64)
        tmp >>= np.uint64(1)
    # Check M_S = 0 implies n_sgl is even and expected count is comb(n_sgl, n_sgl // 2)
    expected = np.array([math.comb(int(k), int(k) // 2) if (int(k) % 2 == 0) else -1 for k in n_sgl], dtype=np.int64)
    closed = bool(np.all(counts == expected))
    return closed, int(len(uniq))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--fcidump",
        default="/home/hclau/phase0_scratch/repo/results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump",
    )
    ap.add_argument(
        "--expected-fcidump-sha256",
        default="bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7",
    )
    ap.add_argument(
        "--basis-npz",
        default="/home/hclau/swarm_runs/fe2s2/m3_coo_vs_dmrg_no/basis_coo_from_dmrg_no.npz",
    )
    ap.add_argument(
        "--expected-basis-sha256",
        default="1a34019299ab15f11f7f184a459d6b0f6906a86818e6f8f3c967307a155bab6b",
    )
    ap.add_argument(
        "--vector-npz",
        default="/home/hclau/swarm_runs/fe2s2/m4_prod_coo_hybrid_singlet/fe2s2_hybrid_singlet.final.npz",
    )
    ap.add_argument(
        "--expected-vector-sha256",
        default="80883adcccedc1ac9a33592c5e3010b32d668f74c2c7305c09d86e9a16f2c66c",
    )
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    t0 = time.time()
    fcidump_path = Path(args.fcidump)
    basis_path = Path(args.basis_npz)
    vec_path = Path(args.vector_npz)

    fci_sha = sha256_file(fcidump_path)
    basis_sha = sha256_file(basis_path)
    vec_sha = sha256_file(vec_path)

    fc = fcidump.read(str(fcidump_path))
    norb = int(fc["NORB"])
    nelec_tot = int(fc["NELEC"])
    ms2 = int(fc.get("MS2", 0))
    nelec = ((nelec_tot + ms2) // 2, (nelec_tot - ms2) // 2)
    h1_raw = np.asarray(fc["H1"], dtype=np.float64)
    eri_raw = ao2mo.restore(1, np.asarray(fc["H2"], dtype=np.float64), norb)
    ecore = float(fc["ECORE"])

    basis_z = np.load(basis_path, allow_pickle=False)
    u_basis = np.asarray(basis_z["U"], dtype=np.float64)
    vec_z = np.load(vec_path, allow_pickle=False)
    u_vec = np.asarray(vec_z["U"], dtype=np.float64)
    vec_fci_sha = str(vec_z["fcidump_sha256"])
    recorded_e = float(vec_z["energy_eh"])
    idx = np.asarray(vec_z["idx"], dtype=np.int64)
    x_raw = np.asarray(vec_z["x"], dtype=np.float64)

    orth_err = float(np.max(np.abs(u_vec.T @ u_vec - np.eye(norb))))
    u_match_err = float(np.max(np.abs(u_vec - u_basis)))

    # Independent orbital rotation via ao2mo.incore.full
    h1_rot = u_vec.T @ h1_raw @ u_vec
    eri_rot = ao2mo.incore.full(eri_raw, u_vec, compact=False).reshape(norb, norb, norb, norb)

    raw_norm = float(np.linalg.norm(x_raw))
    x = x_raw / raw_norm
    na = math.comb(norb, nelec[0])
    nb = math.comb(norb, nelec[1])
    idx_valid = bool(
        idx.ndim == 1
        and x.shape == idx.shape
        and np.all(np.isfinite(x_raw))
        and np.all(np.diff(idx) > 0)
        and int(idx[0]) >= 0
        and int(idx[-1]) < na * nb
    )

    spin_closed, n_spatial_patterns = check_spin_closed_independent(idx, norb, nelec)

    full = np.zeros(na * nb, dtype=np.float64)
    full[idx] = x
    full_2d = full.reshape(na, nb)

    h2e = direct_spin1.absorb_h1e(h1_rot, eri_rot, norb, nelec, 0.5)
    hc_2d = direct_spin1.contract_2e(h2e, full_2d, norb, nelec)
    e_replay = float(np.vdot(full_2d, hc_2d).real + ecore)

    # Physical projected residual inside support S: || (H_S - E I) |psi> ||_2
    hc_s = hc_2d.ravel()[idx]
    e_sub = float(np.dot(x, hc_s) + ecore)
    res_vec = hc_s - (e_sub - ecore) * x
    phys_res = float(np.linalg.norm(res_vec))

    s2, mult = spin_op.spin_square0(full_2d, norb, nelec)
    rdm1a, rdm1b = direct_spin1.make_rdm1s(full_2d, norb, nelec)
    tr_a = float(np.trace(rdm1a))
    tr_b = float(np.trace(rdm1b))

    delta_e = e_replay - recorded_e
    checks: Dict[str, bool] = {
        "fcidump_sha256_match": fci_sha == args.expected_fcidump_sha256 and vec_fci_sha == args.expected_fcidump_sha256,
        "basis_sha256_match": basis_sha == args.expected_basis_sha256,
        "vector_sha256_match": vec_sha == args.expected_vector_sha256,
        "u_orthogonal": orth_err < 1e-12,
        "u_matches_basis_file": u_match_err < 1e-15,
        "idx_valid": idx_valid,
        "norm_unit": abs(raw_norm - 1.0) < 1e-8,
        "spin_closed": spin_closed,
        "replay_energy_match": abs(delta_e) < 1e-8,
        "physical_residual_pass": phys_res < 1e-7,
        "singlet_s2_pass": abs(float(s2)) < 1e-5,
        "sector_rdm_pass": abs(tr_a - nelec[0]) < 1e-10 and abs(tr_b - nelec[1]) < 1e-10,
    }

    out = {
        "schema": "auditor-fe2s2-m4-part-b2-verify/1",
        "fcidump_path": str(fcidump_path),
        "fcidump_sha256": fci_sha,
        "basis_path": str(basis_path),
        "basis_sha256": basis_sha,
        "vector_path": str(vec_path),
        "vector_sha256": vec_sha,
        "norb": norb,
        "nelec": list(nelec),
        "dimension": int(idx.size),
        "n_spatial_patterns": n_spatial_patterns,
        "orthogonality_err": orth_err,
        "u_match_err": u_match_err,
        "raw_norm": raw_norm,
        "recorded_energy_eh": recorded_e,
        "independent_replay_energy_eh": e_replay,
        "delta_eh": delta_e,
        "physical_residual_eh": phys_res,
        "independent_s2": float(s2),
        "multiplicity": float(mult),
        "tr_rdm1_alpha": tr_a,
        "tr_rdm1_beta": tr_b,
        "spin_closed": spin_closed,
        "checks": checks,
        "all_passed": all(checks.values()),
        "wall_s": time.time() - t0,
    }

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2))
    if not out["all_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
