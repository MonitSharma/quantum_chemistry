"""Exact parity test: ProductSpaceN2 (28-orbital matrix-free) vs SparseHamiltonian on N2 2.00A."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if not (ROOT / "chemistry").exists():
    ROOT = Path(os.environ.get("QC_REPO_ROOT", "/home/hclau/quantum_chemistry_main"))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "scripts" / "n2_swarm"))

from chemistry.spinsafe.sparse import SparseHamiltonian  # noqa: E402
from chemistry.teacher.hamiltonian import load_fcidump, rotate  # noqa: E402
from n2_product_sci import ProductSpaceN2  # noqa: E402


def test_psci_exact_parity_28o():
    qat = ROOT / "benchmarks" / "hamiltonians" / "qat_n2_ccpvdz" / "n2_2-00_14e_28o.fcidump"
    u_candidates = [
        Path("/home/hclau/swarm_runs/n2/m1_u_proof/cert/u_matrices/n2_2-00_u_transforms.npz"),
        ROOT / "results" / "n2_swarm" / "u_equivalence" / "u_matrices" / "n2_2-00_u_transforms.npz",
    ]
    u_npz = next(p for p in u_candidates if p.exists())
    H = load_fcidump(str(qat))
    U = np.asarray(np.load(u_npz)["U_qat_to_d2h_no"], dtype=np.float64)
    h, g = rotate(H, U)

    occ = [0, 1, 2, 15, 16, 22, 25]
    hf = sum(1 << p for p in occ)
    # Include HF + singles + doubles in the 6 valence orbitals so S x S is rich and spin-complete
    S = {hf}
    for i in (2, 22, 25):
        for a in (17, 8, 11, 3, 4):
            S.add((hf ^ (1 << i)) | (1 << a))
    for i, j in ((2, 22), (2, 25), (22, 25)):
        for a, b in ((17, 8), (17, 11), (8, 11)):
            S.add((hf ^ (1 << i) ^ (1 << j)) | (1 << a) | (1 << b))
    S_arr = np.array(sorted(S), dtype=np.int64)

    P = ProductSpaceN2(h, g, 28, (7, 7), S_arr, S_arr, ecore=H["ecore"])
    c, diag_p = P.davidson(tol=1e-10, s2shift=0.0)

    pairs = np.array([(a, b) for a in P.sa.tolist() for b in P.sb.tolist()], dtype=np.int64)
    op = SparseHamiltonian(h, g, 28, (7, 7), pairs, ecore=H["ecore"])
    diag_s = op.diagnostics(c.ravel())

    de = abs(diag_p["energy_eh"] - diag_s["energy_eh"])
    ds2 = abs(diag_p["s2"] - diag_s["s2"])
    dres = abs(diag_p["physical_residual_eh"] - diag_s["physical_residual_eh"])
    print(
        f"PSCI28O PARITY: dim={diag_p['dimension']} E={diag_p['energy_eh']:.12f} "
        f"dE={de:.2e} dS2={ds2:.2e} dRes={dres:.2e} S2={diag_p['s2']:.2e} res={diag_p['physical_residual_eh']:.2e}",
        flush=True,
    )
    assert de < 1e-12
    assert ds2 < 1e-12
    assert dres < 1e-10


if __name__ == "__main__":
    test_psci_exact_parity_28o()
    print("PSCI 28-ORBITAL EXACT PARITY PASSED")
