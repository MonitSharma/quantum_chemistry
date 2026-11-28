"""Independent fresh-process Rayleigh + spin + residual replay for BS-SQD attribution states.

Verifies every scientific claim gate on persisted `.npz` state files:
1. FCIDUMP SHA-256 verification and MO orthonormality check (< 1e-12).
2. Electron count sector verification (every string in A has N_alpha, every string in B has N_beta).
3. Independent fresh-process Rayleigh quotient <c|H|c>/<c|c>, norm ||c||, and physical residual ||Hc - Ec||.
4. Independent exact UHF <S^2> computation.
5. Writes a compact JSON replay receipt suitable for `@auditor`.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

import os
ROOT = Path(os.environ.get("QCHEM_REPO_ROOT", Path(__file__).resolve().parents[2]))
ZEN_SCRIPTS = ROOT / "research/4fe4s/hybrid/bs_sqd_zenodo/scripts"
sys.path.insert(0, str(ZEN_SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
from fast_uhf import FastUHF  # noqa: E402


def verify_state(system: str, state_path: Path) -> dict:
    t0 = time.time()
    H, cfg, mo = common.hamiltonian(system, check=True)
    mo_a = np.asarray(mo["mo_a"], dtype=np.float64)
    mo_b = np.asarray(mo["mo_b"], dtype=np.float64)
    n, ne = cfg["n"], cfg["ne"]
    orth_a = float(np.abs(mo_a.T @ mo_a - np.eye(n)).max())
    orth_b = float(np.abs(mo_b.T @ mo_b - np.eye(n)).max())
    assert orth_a < 1e-12 and orth_b < 1e-12, f"MO not orthonormal: {orth_a}, {orth_b}"

    z = np.load(state_path)
    A = np.asarray(z["A"], dtype=np.int64)
    B = np.asarray(z["B"], dtype=np.int64)
    civ = np.asarray(z["civ"], dtype=np.float64)
    src_e = float(z["energy"][0])
    src_r = float(z["resid"][0])
    src_s2 = float(z["s2"][0])

    # Sector check
    pop_a = np.bitwise_count(A.astype(np.uint64))
    pop_b = np.bitwise_count(B.astype(np.uint64))
    assert (pop_a == ne).all() and (pop_b == ne).all(), "Electron-count sector violation!"
    assert len(np.unique(A)) == len(A) and len(np.unique(B)) == len(B), "Duplicate strings!"
    assert civ.shape == (len(A), len(B)), f"Shape mismatch: {civ.shape} vs {(len(A), len(B))}"

    S = FastUHF(H)
    S.build(A, B)
    e_rep, r_rep, norm = S.energy_and_residual(civ)
    s2_rep = S.compute_s2(civ, mo_a, mo_b)
    delta_e = abs(e_rep - src_e)
    delta_s2 = abs(s2_rep - src_s2)

    passed = (
        abs(norm - 1.0) < 1e-10
        and delta_e < 1e-8
        and r_rep < 1e-7
        and delta_s2 < 1e-8
    )
    return dict(
        system=system,
        state_file=str(state_path),
        fcidump_sha256=cfg["fcidump_sha"],
        mo_orth_a=orth_a,
        mo_orth_b=orth_b,
        Ka=int(len(A)),
        Kb=int(len(B)),
        d=int(len(A) * len(B)),
        sector_ok=True,
        source_energy_eh=src_e,
        replay_energy_eh=e_rep,
        delta_e_eh=delta_e,
        norm=norm,
        source_resid_eh=src_r,
        replay_resid_eh=r_rep,
        source_s2=src_s2,
        replay_s2=s2_rep,
        delta_s2=delta_s2,
        passed=bool(passed),
        wall_s=round(time.time() - t0, 2),
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--states-dir", required=True, type=Path)
    ap.add_argument("--out-json", required=True, type=Path)
    ap.add_argument("--pattern", default="*.npz")
    args = ap.parse_args()

    results = []
    for path in sorted(args.states_dir.glob(args.pattern)):
        name = path.name
        if name.startswith("fe4s4_"):
            system = "fe4s4"
        elif name.startswith("fe2s2_"):
            system = "fe2s2"
        else:
            continue
        rec = verify_state(system, path)
        results.append(rec)
        print(json.dumps(rec), flush=True)

    summary = dict(
        n_checked=len(results),
        all_passed=all(r["passed"] for r in results) and len(results) > 0,
        replays=results,
    )
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return 0 if summary["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
