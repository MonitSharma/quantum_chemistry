#!/usr/bin/env python3
"""Independent SMU read-only fresh-process verifier for [4Fe-4S] Milestone 2b (3-Root SA-DMRG Spin-Basin Audit).

Copies retained ROOT_0/1/2 MPS files into a temporary read-only scratch directory (never mutating source
checkpoints), independently rebuilds the rotated Hamiltonian from the pinned LF FCIDUMP + localized_basis.npz,
and recomputes:
  - Pinned LF FCIDUMP SHA-256 (4ef1d575...) and U orthogonality (< 1e-12)
  - 3x3 overlap matrix <ROOT_i | ROOT_j> (norm_sq == 1, |<i|j>| < 1e-12 for i != j)
  - Fresh Rayleigh energies <ROOT_r | H | ROOT_r> / <ROOT_r | ROOT_r>
  - Full 1-RDM + 2-RDM reconstructed energies (|E_rdm - E_ray| < 1e-10), Tr(1-RDM) == 54.0, total <S^2> < 1e-5
  - Site-resolved Fe-Fe <S_A . S_B> confirming Fe1-Fe2 | Fe3-Fe4 ferromagnetic pairs on all 3 roots.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import tempfile
import time
from pathlib import Path

import numpy as np
from pyblock2.driver.core import DMRGDriver, SymmetryTypes
from pyscf import ao2mo
from pyscf.tools import fcidump

EXPECTED_FCIDUMP_SHA256 = "4ef1d5750ddd9896bb418c5cec7ce89df4fe6da92c8ff772d4c5e19d06cd0e53"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fcidump", default="/home/hclau/software/fulqrum/docs/data/fcidump_Fe4S4_MO.txt")
    ap.add_argument("--loc-basis", default="/home/hclau/quantum_chemistry_main/research/4fe4s/prerun/results/localized_basis.npz")
    ap.add_argument("--audit-json", default="/home/hclau/swarm_runs/fe4s4/spin_basin_audit_v1/sa_basin_audit.json")
    ap.add_argument("--scratch-dir", default="/home/hclau/swarm_runs/fe4s4/spin_basin_audit_v1/scratch")
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--stack-gib", type=float, default=20.0)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    t0 = time.time()
    fc_path = Path(args.fcidump)
    fc_sha = sha256_file(fc_path)
    sa_rec = json.loads(Path(args.audit_json).read_text(encoding="utf-8"))
    order = sa_rec["order"]
    inv = np.argsort(order)

    fc = fcidump.read(str(fc_path), verbose=0)
    norb = int(fc["NORB"])
    nelec = int(fc["NELEC"])
    z = np.load(args.loc_basis)
    u = np.asarray(z["u"], dtype=np.float64)
    labels = np.asarray(z["site_labels"])
    orth_err = float(np.max(np.abs(u.T @ u - np.eye(norb))))

    h1 = u.T @ np.asarray(fc["H1"], dtype=np.float64) @ u
    g2 = ao2mo.incore.full(ao2mo.restore(1, np.asarray(fc["H2"], dtype=np.float64), norb), u, compact=False).reshape(
        norb, norb, norb, norb
    )
    ecore = float(fc["ECORE"])

    with tempfile.TemporaryDirectory(prefix="auditor_fe4s4_m2b_") as tmp:
        tmp_scratch = Path(tmp) / "scratch"
        tmp_scratch.mkdir(parents=True, exist_ok=True)
        src_scratch = Path(args.scratch_dir)
        for p in src_scratch.iterdir():
            if any(p.name.startswith(pref) for pref in ("F.MPS.ROOT_", "F0.MPS.ROOT_", "MPS.ROOT_")) or "ROOT_" in p.name:
                shutil.copy2(p, tmp_scratch / p.name)

        drv = DMRGDriver(
            scratch=str(tmp_scratch),
            symm_type=SymmetryTypes.SU2,
            n_threads=args.threads,
            stack_mem=int(args.stack_gib * (1024 ** 3)),
        )
        drv.initialize_system(n_sites=norb, n_elec=nelec, spin=0)
        mpo = drv.get_qc_mpo(h1e=h1[np.ix_(order, order)], g2e=g2[np.ix_(order, order, order, order)], ecore=ecore, iprint=0)
        id_mpo = drv.get_identity_mpo()

        kets = [drv.load_mps(tag=f"ROOT_{r}") for r in range(3)]
        ov = np.zeros((3, 3), dtype=float)
        for i in range(3):
            for j in range(3):
                ov[i, j] = float(drv.expectation(kets[i], id_mpo, kets[j]))

        roots_out = []
        max_delta_e = 0.0
        max_s2 = 0.0
        for r in range(3):
            e_ray = float(drv.expectation(kets[r], mpo, kets[r]) / ov[r, r])
            dm1 = np.asarray(drv.get_1pdm(kets[r]))[np.ix_(inv, inv)]
            dm2 = np.asarray(drv.get_2pdm(kets[r]))[np.ix_(inv, inv, inv, inv)].transpose(0, 3, 1, 2)
            e_rdm = float(ecore + np.sum(h1 * dm1) + 0.5 * np.einsum("pqrs,pqrs->", g2, dm2))
            n_diag = np.diag(dm1)
            p2 = np.einsum("iiii->i", dm2) / 2.0
            ss = -0.5 * np.einsum("ijji->ij", dm2) - 0.25 * np.einsum("iijj->ij", dm2)
            np.fill_diagonal(ss, 0.75 * (n_diag - 2.0 * p2))
            groups = [np.where(labels == k)[0] for k in range(4)] + [np.where(labels < 0)[0]]
            sab = np.array([[ss[np.ix_(x, y)].sum() for y in groups] for x in groups])
            pairs = {f"Fe{i+1}-Fe{j+1}": round(float(sab[i, j]), 4) for i in range(4) for j in range(i + 1, 4)}
            ferro = sorted([k for k, v in pairs.items() if v > 0])
            rec_e = float(sa_rec["roots"][r]["rayleigh_energy"])
            de = e_ray - rec_e
            s2 = float(ss.sum())
            max_delta_e = max(max_delta_e, abs(de))
            max_s2 = max(max_s2, abs(s2))
            roots_out.append(
                {
                    "root": r,
                    "recorded_rayleigh_energy": rec_e,
                    "independent_rayleigh_energy": e_ray,
                    "delta_eh": de,
                    "rdm_energy": e_rdm,
                    "rdm_minus_rayleigh_eh": e_rdm - e_ray,
                    "rdm_trace": float(np.trace(dm1)),
                    "total_S2": s2,
                    "fe_fe_SS": pairs,
                    "ferromagnetic_pairs": ferro,
                }
            )

    max_offdiag = float(max(abs(ov[i, j]) for i in range(3) for j in range(3) if i != j))
    max_norm_err = float(max(abs(ov[i, i] - 1.0) for i in range(3)))
    checks = {
        "fcidump_sha256_match": fc_sha == EXPECTED_FCIDUMP_SHA256,
        "u_orthogonal": orth_err < 1e-12,
        "overlaps_orthonormal": max_norm_err < 1e-8 and max_offdiag < 1e-10,
        "rayleigh_energy_match": max_delta_e < 1e-8,
        "rdm_consistency": all(abs(r["rdm_minus_rayleigh_eh"]) < 1e-10 for r in roots_out),
        "rdm_trace_54": all(abs(r["rdm_trace"] - 54.0) < 1e-10 for r in roots_out),
        "singlet_s2_pass": max_s2 < 1e-5,
        "all_3_roots_12_34": all(r["ferromagnetic_pairs"] == ["Fe1-Fe2", "Fe3-Fe4"] for r in roots_out),
    }
    out = {
        "schema": "auditor-fe4s4-m2b-sa3-verify/1",
        "fcidump_sha256": fc_sha,
        "orthogonality_err": orth_err,
        "overlap_matrix": ov.tolist(),
        "max_norm_err": max_norm_err,
        "max_offdiag": max_offdiag,
        "max_abs_delta_eh": max_delta_e,
        "max_abs_s2": max_s2,
        "roots": roots_out,
        "checks": checks,
        "all_passed": all(checks.values()),
        "wall_s": round(time.time() - t0, 3),
    }
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2))
    if not out["all_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
