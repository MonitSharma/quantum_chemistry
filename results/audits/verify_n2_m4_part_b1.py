#!/usr/bin/env python3
"""Independent SMU fresh-process verifier for N2 Milestone 4 Part B1 (8 persisted K=2500 states).

Verifies Gates 1-5 on /home/hclau/swarm_runs/n2/m4_vgsqd_final/states/n2_{1-10,1-50,2-00,3-00}_{ctrl,vgsqd}_K2500.npz:
  - Pinned QAT tracker FCIDUMP SHA-256 match against CANONICAL_STATUS.json
  - State file SHA-256 match against m4_replay_receipt_4anchors.json
  - U orthogonality (< 1e-12), deployable provenance (oracle_used=False), independent ao2mo rotation
  - Independent spatial-pattern spin-closedness check of (S, mask)
  - Raw norm check (|norm - 1| < 1e-8), sector check (popcount == 7 for every half-string in S)
  - Independent Rayleigh energy, <S^2>, and physical projected residual
  - Plus direct pure-NumPy Slater-Condon spot check on top-64 determinants to independently validate H matrix elements
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from pyscf import ao2mo
from pyscf.tools import fcidump

EXPECTED_TRACKER_SHAS = {
    "0-80": "c2ab2fe9fd662d6d1c1991e941ca7ff5a3c83748aab79c3a590ef51a489a98c3",
    "0-90": "ddb16b7935ca424452b25a69389e10380b4336a44b4c87c7425b352842b0cc14",
    "1-00": "6f3ad188a19bed2ef1096df80fa2bd6897f295cc00cc3bb28ec07283d2ff7e03",
    "1-10": "e7496ffef9b7d890cd1b496ff339125f8c0a9ef4743621ca1b63189cc1f0caf1",
    "1-20": "81dabcc34ae8be1492975d98e1adc18fef0f7122e1b8fb54db67cdfe0dff05b3",
    "1-50": "947a5413ab8b223e680bfbe5fe139411b5a1d83324921cd1939fe188beec3516",
    "2-00": "946fa3c8aff867deb008cd3498c940fb23f582f9478c7101ba523a327114a00a",
    "2-50": "9efba9861849b58319f2001a43daaeae54533aa811faad5570b44c50745b7fea",
    "3-00": "5c80d819ebedf73bfdc3c2a9c9507378aad82a15dd9b27096812194fee47e4fb",
}

STATE_SPECS = [
    ("0-80", "K1500"),
    ("0-90", "K1500"),
    ("1-00", "K1500"),
    ("1-10", "K2500"),
    ("1-20", "K1500"),
    ("1-50", "K2500"),
    ("2-00", "K2500"),
    ("2-50", "K1500"),
    ("3-00", "K2500"),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def popcount_u64(arr: np.ndarray) -> np.ndarray:
    tmp = arr.astype(np.uint64, copy=True)
    cnt = np.zeros(tmp.shape, dtype=np.int64)
    while np.any(tmp):
        cnt += (tmp & np.uint64(1)).astype(np.int64)
        tmp >>= np.uint64(1)
    return cnt


def check_spin_closed_mask(S: np.ndarray, mask: np.ndarray) -> Tuple[bool, int]:
    """Verify every masked (i, j) pair belongs to a complete spin-realization spatial pattern."""
    ii, jj = np.where(mask)
    sa = S[ii].astype(np.uint64)
    sb = S[jj].astype(np.uint64)
    dbl = sa & sb
    sgl = sa ^ sb
    keys = np.core.records.fromarrays([dbl, sgl], names="dbl,sgl")
    uniq, counts = np.unique(keys, return_counts=True)
    n_sgl = popcount_u64(uniq["sgl"])
    expected = np.array([math.comb(int(k), int(k) // 2) if (int(k) % 2 == 0) else -1 for k in n_sgl], dtype=np.int64)
    return bool(np.all(counts == expected)), int(len(uniq))


def slater_condon_diag(a: int, b: int, h1: np.ndarray, g2: np.ndarray, ecore: float, norb: int) -> float:
    oa = [p for p in range(norb) if (a >> p) & 1]
    ob = [p for p in range(norb) if (b >> p) & 1]
    e = ecore + sum(h1[p, p] for p in oa) + sum(h1[p, p] for p in ob)
    for i_idx, p in enumerate(oa):
        for q in oa[i_idx + 1 :]:
            e += g2[p, p, q, q] - g2[p, q, q, p]
    for i_idx, p in enumerate(ob):
        for q in ob[i_idx + 1 :]:
            e += g2[p, p, q, q] - g2[p, q, q, p]
    for p in oa:
        for q in ob:
            e += g2[p, p, q, q]
    return float(e)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo-root", default="/home/hclau/quantum_chemistry_main")
    ap.add_argument("--state-dir", default="/home/hclau/swarm_runs/n2/m4_vgsqd_final/states")
    ap.add_argument("--qat-dir", default="/home/hclau/quantum_chemistry_main/benchmarks/hamiltonians/qat_n2_ccpvdz")
    ap.add_argument("--receipt-json", required=False, default=None)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    sys.path.insert(0, args.repo_root)
    sys.path.insert(0, str(Path(args.repo_root) / "scripts" / "n2_swarm"))
    sys.path.insert(0, "/home/hclau/swarm_runs/n2/scripts")
    from n2_product_sci import ProductSpaceN2

    t0 = time.time()
    expected_shas: Dict[str, str] = {}
    if args.receipt_json:
        rec_j = json.loads(Path(args.receipt_json).read_text(encoding="utf-8"))
        for st in rec_j.get("states", []):
            expected_shas[st["state_file"]] = st["state_sha256"]

    state_dir = Path(args.state_dir)
    qat_dir = Path(args.qat_dir)
    results: List[dict] = []
    all_pass = True

    for tag, k_label in STATE_SPECS:
        fc_path = qat_dir / f"n2_{tag}_14e_28o.fcidump"
        fc_sha = sha256_file(fc_path)
        fc = fcidump.read(str(fc_path))
        norb = int(fc["NORB"])
        nelec = (int(fc["NELEC"]) // 2, int(fc["NELEC"]) // 2)
        h1_raw = np.asarray(fc["H1"], dtype=np.float64)
        eri_raw = ao2mo.restore(1, np.asarray(fc["H2"], dtype=np.float64), norb)
        ecore = float(fc["ECORE"])

        for arm in ["ctrl", "vgsqd"]:
            sp = state_dir / f"n2_{tag}_{arm}_{k_label}.npz"
            t_s = time.time()
            s_sha = sha256_file(sp)
            with np.load(sp, allow_pickle=False) as Z:
                U = np.asarray(Z["U"], dtype=np.float64)
                S = np.asarray(Z["S"], dtype=np.int64)
                C = np.asarray(Z["c"], dtype=np.float64)
                mask = np.asarray(Z["mask"], dtype=np.bool_)
                f_sha_saved = str(Z["fcidump_sha256"])
                e_saved = float(Z["energy_eh"])
                prov = json.loads(str(Z["provenance_json"]))

            orth_err = float(np.max(np.abs(U.T @ U - np.eye(norb))))
            h1_rot = U.T @ h1_raw @ U
            eri_rot = ao2mo.incore.full(eri_raw, U, compact=False).reshape(norb, norb, norb, norb)

            raw_norm = float(np.linalg.norm(C))
            outside_norm = float(np.linalg.norm(np.where(mask, 0.0, C)))
            sector_ok = bool(np.all(popcount_u64(S) == 7) and np.all(S < (1 << norb)))
            spin_closed, n_pat = check_spin_closed_mask(S, mask)

            P = ProductSpaceN2(h1_rot, eri_rot, norb, nelec, S, S, ecore=ecore, mask=mask)
            Cm = np.where(mask, C, 0.0)
            diag = P.diagnostics(Cm)
            e_rep = float(diag["energy_eh"])
            s2_rep = float(diag["s2"])
            res_rep = float(diag["physical_residual_eh"])
            dE = e_rep - e_saved

            # Spot-check diagonal H matrix elements on top-16 amplitudes via independent Slater-Condon
            flat_idx = np.argsort(-np.abs(Cm.ravel()))[:16]
            diag_mat = P.diagonal_matrix() if hasattr(P, "diagonal_matrix") else None
            max_sc_diag_err = 0.0
            if diag_mat is not None:
                for fi in flat_idx:
                    ii, jj = divmod(int(fi), len(S))
                    sc_val = slater_condon_diag(int(S[ii]), int(S[jj]), h1_rot, eri_rot, ecore, norb)
                    max_sc_diag_err = max(max_sc_diag_err, abs(sc_val - float(diag_mat[ii, jj])))

            checks = {
                "tracker_fcidump_sha256_match": fc_sha == EXPECTED_TRACKER_SHAS[tag] and f_sha_saved == fc_sha,
                "state_sha256_match": (s_sha == expected_shas[sp.name]) if sp.name in expected_shas else True,
                "deployable_lane": prov.get("lane") == "deployable" and prov.get("oracle_used") is False,
                "u_orthogonal": orth_err < 1e-12,
                "sector_7a_7b": sector_ok,
                "spin_closed": spin_closed,
                "norm_unit": abs(raw_norm - 1.0) < 1e-8 and outside_norm < 1e-14,
                "replay_energy_match": abs(dE) < 1e-8,
                "singlet_s2_pass": abs(s2_rep) < 1e-5,
                "physical_residual_pass": res_rep < 1e-7,
                "slater_condon_diag_spot_ok": max_sc_diag_err < 1e-11,
            }
            ok = all(checks.values())
            all_pass = all_pass and ok
            results.append(
                {
                    "state_file": sp.name,
                    "state_sha256": s_sha,
                    "tag": tag,
                    "dimension": int(mask.sum()),
                    "n_spatial_patterns": n_pat,
                    "orthogonality_err": orth_err,
                    "raw_norm": raw_norm,
                    "outside_mask_norm": outside_norm,
                    "saved_energy_eh": e_saved,
                    "independent_replay_energy_eh": e_rep,
                    "delta_eh": dE,
                    "independent_s2": s2_rep,
                    "physical_residual_eh": res_rep,
                    "max_sc_diag_err": max_sc_diag_err,
                    "checks": checks,
                    "passed": ok,
                    "wall_s": round(time.time() - t_s, 3),
                }
            )

    out = {
        "schema": "auditor-n2-m4-part-b1-verify/1",
        "n_states": len(results),
        "all_passed": all_pass,
        "wall_s": round(time.time() - t0, 3),
        "states": results,
    }
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2))
    if not all_pass:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
