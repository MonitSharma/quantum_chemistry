"""Independent fresh-process verifier for 4Fe-4S Milestone 1 (BS-SQD full-pool attribution K=64..2048)."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo-root", type=Path, required=True)
    ap.add_argument("--fe4s4-scripts", type=Path, required=True)
    ap.add_argument("--states-dir", type=Path, required=True)
    ap.add_argument("--receipt-json", type=Path, required=True)
    ap.add_argument("--output", type=Path, default=None)
    args = ap.parse_args()

    os.environ["QCHEM_REPO_ROOT"] = str(args.repo_root)
    zen_scripts = args.repo_root / "research/4fe4s/hybrid/bs_sqd_zenodo/scripts"
    for p in (str(args.repo_root), str(zen_scripts), str(args.fe4s4_scripts)):
        if p not in sys.path:
            sys.path.insert(0, p)

    import common
    from fast_uhf import FastUHF
    from uhf_small import SmallUHF

    t0 = time.time()
    # 1. Load & hash-check Hamiltonians once per system
    hams = {}
    for sys_name in ("fe2s2", "fe4s4"):
        H, cfg, mo = common.hamiltonian(sys_name, check=True)
        mo_a = np.asarray(mo["mo_a"], dtype=np.float64)
        mo_b = np.asarray(mo["mo_b"], dtype=np.float64)
        n = int(cfg["n"])
        orth_a = float(np.abs(mo_a.T @ mo_a - np.eye(n)).max())
        orth_b = float(np.abs(mo_b.T @ mo_b - np.eye(n)).max())
        hams[sys_name] = dict(
            H=H, cfg=cfg, mo_a=mo_a, mo_b=mo_b, n=n, ne=int(cfg["ne"]),
            orth_a=orth_a, orth_b=orth_b,
            fcidump_sha256=sha256_file(Path(cfg["fcidump"])),
            mo_sha256=sha256_file(Path(cfg["mo"])),
        )

    # 2. Cross-check FastUHF vs independent SmallUHF on a real retained 2Fe-2S and 4Fe-4S K=512 checkpoint
    # (Using SmallUHF matvec on the retained vector c: completely independent code path!)
    crosscheck = {}
    for sys_name, fname in (("fe2s2", "fe2s2_H_K512_s0.npz"), ("fe4s4", "fe4s4_H_K512_s0.npz")):
        sp = args.states_dir / fname
        z = np.load(sp)
        A, B, civ = np.asarray(z["A"], np.int64), np.asarray(z["B"], np.int64), np.asarray(z["civ"], np.float64)
        hm = hams[sys_name]
        # SmallUHF matvec cross-check
        su = SmallUHF(hm["H"], max_dense=0)
        su.build(A, B)
        v = civ.ravel() / np.linalg.norm(civ)
        hv = su.matvec(v)
        e_small = float(np.dot(v, hv) + hm["H"].ecore)
        r_small = float(np.linalg.norm(hv - np.dot(v, hv) * v))
        crosscheck[sys_name] = {
            "state_file": fname,
            "small_uhf_energy_eh": e_small,
            "recorded_energy_eh": float(z["energy"][0]),
            "delta_small_vs_recorded_eh": float(e_small - float(z["energy"][0])),
            "small_uhf_residual_eh": r_small,
            "passed": abs(e_small - float(z["energy"][0])) < 1e-8 and r_small < 1e-7,
        }
        print(
            f"[SmallUHF crosscheck {sys_name}] dE={crosscheck[sys_name]['delta_small_vs_recorded_eh']:.2e} "
            f"res={r_small:.2e} pass={crosscheck[sys_name]['passed']}",
            flush=True,
        )

    # 3. Independently replay all 21 persisted state files
    receipt = json.loads(args.receipt_json.read_text(encoding="utf-8"))
    rec_by_name = {Path(r["state_file"]).name: r for r in receipt["replays"]}
    state_files = sorted(args.states_dir.glob("*.npz"))

    replays = []
    all_pass = all(c["passed"] for c in crosscheck.values())
    for sp in state_files:
        name = sp.name
        sys_name = "fe4s4" if name.startswith("fe4s4_") else ("fe2s2" if name.startswith("fe2s2_") else None)
        if sys_name is None:
            continue
        hm = hams[sys_name]
        n, ne = hm["n"], hm["ne"]
        max_mask = (1 << n) - 1
        z = np.load(sp)
        A = np.asarray(z["A"], dtype=np.int64)
        B = np.asarray(z["B"], dtype=np.int64)
        civ = np.asarray(z["civ"], dtype=np.float64)
        src_e = float(z["energy"][0])
        src_r = float(z["resid"][0])
        src_s2 = float(z["s2"][0])

        # Strict Gate 4 sector & bounds check
        bad_a = sum(1 for x in A.tolist() if x < 0 or (x & ~max_mask) or x.bit_count() != ne)
        bad_b = sum(1 for x in B.tolist() if x < 0 or (x & ~max_mask) or x.bit_count() != ne)
        dup_a = len(A) - len(set(A.tolist()))
        dup_b = len(B) - len(set(B.tolist()))
        sector_ok = (bad_a == 0) and (bad_b == 0) and (dup_a == 0) and (dup_b == 0) and (civ.shape == (len(A), len(B)))

        F = FastUHF(hm["H"])
        F.build(A, B)
        e_rep, r_rep, norm = F.energy_and_residual(civ)
        s2_rep = F.compute_s2(civ, hm["mo_a"], hm["mo_b"])
        delta_e = float(e_rep - src_e)
        delta_s2 = float(s2_rep - src_s2)

        rec_match = True
        if name in rec_by_name:
            rr = rec_by_name[name]
            rec_match = abs(rr["replay_energy_eh"] - e_rep) < 1e-10 and abs(rr["replay_s2"] - s2_rep) < 1e-10

        checks = {
            "mo_orthonormal": hm["orth_a"] < 1e-12 and hm["orth_b"] < 1e-12,
            "sector_and_bounds_exact": sector_ok,
            "unit_norm": abs(norm - 1.0) < 1e-8,
            "rayleigh_replay_match": abs(delta_e) < 1e-8,
            "physical_residual": r_rep < 1e-7,
            "uhf_s2_exact_match": abs(delta_s2) < 1e-8,
            "receipt_agreement": rec_match,
        }
        ok = all(checks.values())
        if not ok:
            all_pass = False

        entry = {
            "state_file": name,
            "state_sha256": sha256_file(sp),
            "system": sys_name,
            "Ka": int(len(A)),
            "Kb": int(len(B)),
            "d": int(len(A) * len(B)),
            "recorded_energy_eh": src_e,
            "replay_energy_eh": e_rep,
            "delta_eh": delta_e,
            "norm": norm,
            "recorded_resid_eh": src_r,
            "replay_resid_eh": r_rep,
            "recorded_s2": src_s2,
            "replay_s2": s2_rep,
            "delta_s2": delta_s2,
            "checks": checks,
            "status": "PASS" if ok else "FAIL",
        }
        replays.append(entry)
        print(
            f"[{name}] {entry['status']} d={entry['d']} E={e_rep:.10f} dE={delta_e:.2e} "
            f"res={r_rep:.2e} S2={s2_rep:.4f} dS2={delta_s2:.2e}",
            flush=True,
        )

    out = {
        "schema_version": 1,
        "tool": "results/audits/verify_fe4s4_m1_attribution.py",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "n_states_checked": len(replays),
        "all_passed": all_pass and len(replays) == 21,
        "wall_s": round(time.time() - t0, 3),
        "hamiltonians": {
            k: {f: v[f] for f in ("n", "ne", "orth_a", "orth_b", "fcidump_sha256", "mo_sha256")}
            for k, v in hams.items()
        },
        "small_uhf_independent_crosscheck": crosscheck,
        "replays": replays,
    }
    text = json.dumps(out, indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    return 0 if out["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
