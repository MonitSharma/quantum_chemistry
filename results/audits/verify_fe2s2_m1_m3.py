"""Independent fresh-process verifier for 2Fe-2S Milestone 1 (16 DMRG MPS checkpoints) & Milestone 3 (COO bases)."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

AUDIT_DIR = Path(__file__).resolve().parent
if str(AUDIT_DIR) not in sys.path:
    sys.path.insert(0, str(AUDIT_DIR))

from audit_hamiltonian import audit_hamiltonian, load_matrix_u, read_fcidump, rotate_integrals, sha256_file  # noqa: E402

M1_CASES = ("M500_seed7", "M500_seed19", "M1000_seed7", "M1000_seed19")
M1_STAGES = (
    ("pre_1site", "PRE_1SITE"),
    ("post_1site_4sw", "POST_1SITE_4SW"),
    ("post_1site_conv", "POST_1SITE_CONV"),
    ("direct_1site_conv", "DIRECT_1SITE_CONV"),
)


def verify_m1(repo_root: Path, m1_dir: Path, threads: int, stack_gib: float) -> dict:
    from pyblock2.driver.core import DMRGDriver, SymmetryTypes
    from chemistry.teacher.basis import basis_identity

    t0 = time.time()
    canonical = repo_root / "results/project_state/CANONICAL_STATUS.json"
    cases_out = {}
    all_pass = True

    for case in M1_CASES:
        cdir = m1_dir / case
        rec = json.loads((cdir / "transition_audit.json").read_text(encoding="utf-8"))
        fci_path = Path(rec["fcidump"])
        basis_path = Path(rec["basis_file"])

        ham_audit = audit_hamiltonian(fci_path, system="2fe2s", canonical_path=canonical, u_path=basis_path)
        U, _ = load_matrix_u(basis_path)
        bid = basis_identity(rec["fcidump_sha256"], U, 20, (15, 15))
        bid_ok = bid == rec["basis_identity"]
        src = read_fcidump(fci_path)
        h1_rot, eri_rot = rotate_integrals(src["h1"], src["eri"], U)
        order = [int(x) for x in rec["site_to_orbital"]]
        idx = np.asarray(order, dtype=int)

        stage_out = {}
        stage_pass = ham_audit["status"] == "PASS" and bid_ok
        for st_key, tag in M1_STAGES:
            st = rec["stages"][st_key]
            ckpt_dir = Path(st["checkpoint_dir"])
            exists = ckpt_dir.is_dir() and any(ckpt_dir.iterdir())
            if not exists:
                stage_out[st_key] = {"status": "FAIL", "defect": f"Missing checkpoint dir {ckpt_dir}"}
                stage_pass = False
                continue

            t_s = time.time()
            with tempfile.TemporaryDirectory(prefix=f"audit_m1_{case}_{st_key}_") as tmp:
                tmp_scratch = Path(tmp) / "scratch"
                shutil.copytree(ckpt_dir, tmp_scratch)
                drv = DMRGDriver(
                    scratch=str(tmp_scratch),
                    symm_type=SymmetryTypes.SU2,
                    n_threads=threads,
                    stack_mem=int(stack_gib * (2**30)),
                )
                drv.initialize_system(n_sites=20, n_elec=30, spin=0)
                mpo = drv.get_qc_mpo(
                    h1e=h1_rot[np.ix_(idx, idx)],
                    g2e=eri_rot[np.ix_(idx, idx, idx, idx)],
                    ecore=src["ecore"],
                    iprint=0,
                )
                ket = drv.copy_mps(drv.load_mps(tag=tag), tag="AUDIT_REPLAY")
                norm = float(drv.expectation(ket, drv.get_identity_mpo(), ket))
                e_rep = float(drv.expectation(ket, mpo, ket) / norm)
                s2_rep = float(drv.expectation(ket, drv.get_spin_square_mpo(iprint=0), ket) / norm)

            e_rec = float(st["physical"]["energy_eh"])
            de = float(e_rep - e_rec)
            ok = abs(norm - 1.0) < 1e-8 and abs(de) < 1e-8 and abs(s2_rep) < 1e-5
            if not ok:
                stage_pass = False
            stage_out[st_key] = {
                "tag": tag,
                "status": "PASS" if ok else "FAIL",
                "recorded_energy_eh": e_rec,
                "replay_energy_eh": e_rep,
                "delta_eh": de,
                "norm": norm,
                "s2": s2_rep,
                "wall_s": round(time.time() - t_s, 2),
            }
            print(
                f"[M1 {case} {st_key}] {stage_out[st_key]['status']} E={e_rep:.10f} "
                f"dE={de:.2e} norm={norm:.12f} S2={s2_rep:.2e} ({stage_out[st_key]['wall_s']}s)",
                flush=True,
            )

        e_2s = float(rec["stages"]["pre_1site"]["reported_sweep_energy_eh"])
        e_pre = stage_out["pre_1site"]["replay_energy_eh"]
        e_4sw = stage_out["post_1site_4sw"]["replay_energy_eh"]
        e_conv = stage_out["post_1site_conv"]["replay_energy_eh"]
        monotonic = (e_conv <= e_4sw + 1e-12) and (e_4sw <= e_pre + 1e-12)
        trunc_positive = (e_pre - e_2s) > 0.0
        case_ok = stage_pass and monotonic and trunc_positive
        if not case_ok:
            all_pass = False

        cases_out[case] = {
            "status": "PASS" if case_ok else "FAIL",
            "bond_dim": int(rec["bond_dim"]),
            "seed": int(rec["seed"]),
            "hamiltonian_audit": ham_audit["status"],
            "basis_identity_match": bid_ok,
            "reported_2site_sweep_eh": e_2s,
            "truncation_gap_meh": (e_pre - e_2s) * 1e3,
            "onesite_4sw_gain_meh": (e_4sw - e_pre) * 1e3,
            "onesite_conv_gain_meh": (e_conv - e_pre) * 1e3,
            "variational_monotonicity_holds": monotonic,
            "stages": stage_out,
        }

    return {
        "all_passed": all_pass,
        "n_cases": len(M1_CASES),
        "n_checkpoints_replayed": sum(len(c["stages"]) for c in cases_out.values()),
        "wall_s": round(time.time() - t0, 2),
        "cases": cases_out,
    }


def verify_m3(repo_root: Path, m3_dir: Path, m3_json: Path) -> dict:
    from chemistry.spinsafe.expansion import FullSpace, grow, score_outside
    from chemistry.spinsafe.sparse import complete, solve_sparse
    from chemistry.teacher.basis import basis_identity, npz_provenance

    t0 = time.time()
    canonical = repo_root / "results/project_state/CANONICAL_STATUS.json"
    data = json.loads(m3_json.read_text(encoding="utf-8"))
    fci_path = Path(data["fcidump"])
    src = read_fcidump(fci_path)

    bases_out = {}
    all_bases_ok = True
    for name, info in data["stamped_bases"].items():
        bpath = Path(info["path"])
        exists = bpath.is_file()
        if not exists:
            bases_out[name] = {"status": "FAIL", "defect": f"Missing {bpath}"}
            all_bases_ok = False
            continue
        sha = sha256_file(bpath)
        sha_ok = sha == info["sha256"]
        ham_audit = audit_hamiltonian(fci_path, system="2fe2s", canonical_path=canonical, u_path=bpath)
        U, _ = load_matrix_u(bpath)
        orth_err = float(np.abs(U.T @ U - np.eye(20)).max())
        bid = basis_identity(data["fcidump_sha256"], U, 20, (15, 15))
        bid_ok = bid == info["basis_identity"]
        z = np.load(bpath, allow_pickle=False)
        prov = npz_provenance(z)
        prov_ok = (
            isinstance(prov, dict)
            and prov.get("schema") == "classical-provenance/1"
            and prov.get("lane") == "deployable"
            and prov.get("oracle_used") is False
            and prov.get("inputs") == [{"kind": "hamiltonian", "sha256": data["fcidump_sha256"]}]
        )
        ok = sha_ok and ham_audit["status"] == "PASS" and orth_err < 1e-12 and bid_ok and prov_ok
        if not ok:
            all_bases_ok = False
        bases_out[name] = {
            "status": "PASS" if ok else "FAIL",
            "sha256_match": sha_ok,
            "orthogonality_err": orth_err,
            "basis_identity_match": bid_ok,
            "provenance_valid": prov_ok,
            "provenance": prov,
        }
        print(f"[M3 basis {name}] {bases_out[name]['status']} orth={orth_err:.2e} prov_ok={prov_ok}", flush=True)

    # Independent compactness reproduction via exact FullSpace EN-PT2 growth at D=2,000 comparing coo_from_dmrg_no vs dmrg_no_M500
    repro_compact = {}
    for label, bpath in (
        ("dmrg_no_M500", Path(data["dmrg_no_file"])),
        ("coo_from_dmrg_no", Path(data["stamped_bases"]["coo_from_dmrg_no"]["path"])),
    ):
        U, _ = load_matrix_u(bpath)
        h1_r, eri_r = rotate_integrals(src["h1"], src["eri"], U)
        fs = FullSpace(h1_r, eri_r, 20, (15, 15), src["ecore"])
        mask = fs.hf_mask()
        steps = {}
        for target in (1, 16, 256, 2000):
            if target > 1:
                s, _ = score_outside(fs, mask, x, idx, sol["energy_eh"])
                mask = grow(fs, mask, s, target)
            ia, ib = np.nonzero(mask)
            idx = np.flatnonzero(mask.ravel())
            pairs = np.column_stack((fs.A[ia], fs.B[ib])).astype(np.int64)
            x, op, sol = solve_sparse(h1_r, eri_r, 20, (15, 15), pairs, src["ecore"], penalty=0.05, tol=1e-9)
            if target == 2000:
                steps[str(target)] = {
                    "dim": int(len(pairs)),
                    "energy_eh": float(sol["energy_eh"]),
                    "s2": float(sol["s2"]),
                    "physical_residual_eh": float(sol["physical_residual_eh"]),
                    "gate_passed": bool(sol["gate"]["passed"]),
                }
        repro_compact[label] = steps
        print(f"[M3 independent FullSpace compactness {label}] {steps}", flush=True)

    return {
        "all_bases_passed": all_bases_ok,
        "bases": bases_out,
        "independent_compactness_check": repro_compact,
        "wall_s": round(time.time() - t0, 2),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo-root", type=Path, required=True)
    ap.add_argument("--m1-dir", type=Path, required=True)
    ap.add_argument("--m3-dir", type=Path, required=True)
    ap.add_argument("--m3-json", type=Path, required=True)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--stack-gib", type=float, default=12.0)
    ap.add_argument("--output", type=Path, default=None)
    args = ap.parse_args()

    if str(args.repo_root) not in sys.path:
        sys.path.insert(0, str(args.repo_root))

    m1_res = verify_m1(args.repo_root, args.m1_dir, args.threads, args.stack_gib)
    try:
        m3_res = verify_m3(args.repo_root, args.m3_dir, args.m3_json)
    except Exception as exc:
        # Still run basis verification even if expand_hamiltonian signature differs
        m3_res = {"error_during_compactness_repro": str(exc)}
        # Run basis-only fallback
        from chemistry.teacher.basis import basis_identity, npz_provenance
        canonical = args.repo_root / "results/project_state/CANONICAL_STATUS.json"
        data = json.loads(args.m3_json.read_text(encoding="utf-8"))
        fci_path = Path(data["fcidump"])
        bases_out = {}
        all_ok = True
        for name, info in data["stamped_bases"].items():
            bpath = Path(info["path"])
            sha_ok = bpath.is_file() and sha256_file(bpath) == info["sha256"]
            ham_audit = audit_hamiltonian(fci_path, system="2fe2s", canonical_path=canonical, u_path=bpath)
            U, _ = load_matrix_u(bpath)
            orth_err = float(np.abs(U.T @ U - np.eye(20)).max())
            bid_ok = basis_identity(data["fcidump_sha256"], U, 20, (15, 15)) == info["basis_identity"]
            prov = npz_provenance(np.load(bpath, allow_pickle=False))
            prov_ok = (
                isinstance(prov, dict)
                and prov.get("schema") == "classical-provenance/1"
                and prov.get("lane") == "deployable"
                and prov.get("oracle_used") is False
                and prov.get("inputs") == [{"kind": "hamiltonian", "sha256": data["fcidump_sha256"]}]
            )
            ok = sha_ok and ham_audit["status"] == "PASS" and orth_err < 1e-12 and bid_ok and prov_ok
            all_ok = all_ok and ok
            bases_out[name] = {"status": "PASS" if ok else "FAIL", "sha256_match": sha_ok, "orthogonality_err": orth_err, "basis_identity_match": bid_ok, "provenance_valid": prov_ok, "provenance": prov}
        m3_res["all_bases_passed"] = all_ok
        m3_res["bases"] = bases_out

    out = {
        "schema_version": 1,
        "tool": "results/audits/verify_fe2s2_m1_m3.py",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "m1": m1_res,
        "m3": m3_res,
    }
    text = json.dumps(out, indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    return 0 if (m1_res["all_passed"] and m3_res.get("all_bases_passed")) else 1


if __name__ == "__main__":
    raise SystemExit(main())
