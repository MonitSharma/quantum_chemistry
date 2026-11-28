"""Independent fresh-process Rayleigh + spin + residual replay for Milestone 3a QRE-SCI checkpoints."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
from pyscf import ao2mo
from pyscf.tools import fcidump

ROOT = Path(os.environ.get("QCHEM_REPO_ROOT", "/home/hclau/quantum_chemistry_main"))
sys.path.insert(0, str(ROOT / "research/4fe4s/hybrid/bs_sqd_zenodo/scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from uhf_sci import UHFHam  # noqa: E402
from fast_uhf import FastUHF  # noqa: E402
from run_coo_pt2_4fe4s import LIVE_QAT_LF_SHA, NORB, NA, NB, sha256_file  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sci-dir", required=True, type=Path)
    ap.add_argument("--fcidump", type=Path, default=Path("/home/hclau/software/fulqrum/docs/data/fcidump_Fe4S4_MO.txt"))
    ap.add_argument("--basis-npz", type=Path, default=ROOT / "results/fe4s4_p2_p3_20261007T025837Z/p2_split_no_basis.npz")
    args = ap.parse_args()

    digest = sha256_file(args.fcidump)
    assert digest == LIVE_QAT_LF_SHA, f"FCIDUMP SHA mismatch: {digest}"
    d = fcidump.read(str(args.fcidump), verbose=0)
    h1_raw = np.asarray(d["H1"], dtype=np.float64)
    g2_raw = ao2mo.restore(1, d["H2"], NORB)
    ecore = float(d["ECORE"])

    u = np.load(args.basis_npz)["u"]
    eye = np.eye(NORB)
    orth = float(np.abs(u.T @ u - eye).max())
    assert orth < 1e-12
    h1r = u.T @ h1_raw @ u
    g2r = np.einsum("pqrs,pa,qb,rc,sd->abcd", g2_raw, u, u, u, u, optimize=True)
    S = FastUHF(UHFHam(h1r, h1r, g2r, g2r, g2r, NORB, (NA, NB), ecore))

    replays = []
    for sp in sorted(args.sci_dir.glob("qre_sci_*_K*.npz")):
        z = np.load(sp)
        As, Bs, civ = z["A"], z["B"], z["civ"]
        S.build(As, Bs)
        er, rr, nrm = S.energy_and_residual(civ)
        s2r = S.compute_s2(civ, eye, eye)
        de = abs(er - float(z["energy"][0]))
        ds2 = abs(s2r - float(z["s2"][0]))
        ok = abs(nrm - 1.0) < 1e-10 and de < 1e-8 and rr < 1e-7 and ds2 < 1e-8
        rec = dict(
            state=sp.name, K=int(len(As)), d=int(len(As) * len(Bs)),
            fcidump_sha256=digest, orth_maxdev=orth,
            source_energy_eh=float(z["energy"][0]), replay_energy_eh=er, delta_e_eh=de,
            norm=nrm, replay_resid_eh=rr, replay_s2=s2r, delta_s2=ds2, passed=bool(ok),
        )
        replays.append(rec)
        print(json.dumps(rec), flush=True)

    out = dict(
        fcidump_sha256=digest,
        basis_npz=str(args.basis_npz),
        n_checked=len(replays),
        all_passed=all(r["passed"] for r in replays) and len(replays) > 0,
        replays=replays,
    )
    (args.sci_dir / "qre_sci_replay.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    return 0 if out["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
