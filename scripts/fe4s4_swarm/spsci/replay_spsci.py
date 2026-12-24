"""Independent replay: E and <S^2> from chemistry/spinsafe/sparse.py; E_P of the leading determinants by dense projection."""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

p = argparse.ArgumentParser()
p.add_argument("state", type=Path)
p.add_argument("--repo", default="/home/hclau/quantum_chemistry_main")
p.add_argument("--fcidump", default="/home/hclau/software/fulqrum/docs/data/fcidump_Fe4S4_MO.txt")
p.add_argument("--skip-full", action="store_true")
p.add_argument("--lead", type=int, default=150)
a = p.parse_args()
sys.path[:0] = [a.repo, str(Path(__file__).resolve().parent / "ref"), a.repo + "/scripts/hardware"]
from pyscf import ao2mo  # noqa: E402
from pyscf.tools import fcidump  # noqa: E402
from chemistry.spinsafe.sparse import SparseHamiltonian  # noqa: E402

t = time.time()
z = np.load(a.state)
d = fcidump.read(a.fcidump)
n, u = d["NORB"], z["u"]
h = u.T @ d["H1"] @ u
g = ao2mo.restore(1, ao2mo.incore.full(ao2mo.restore(8, d["H2"], n), u), n)
pairs = np.stack([z["A"], z["B"]], 1).astype(np.int64)
c = z["c"] / np.linalg.norm(z["c"])
if not a.skip_full:
  op = SparseHamiltonian(h, g, n, (27, 27), pairs, d["ECORE"], 64 * 2 ** 30)
  hc = op.h(c)
  e = c @ hc
  print(json.dumps(dict(D=len(c), E_replay=e + d["ECORE"], dE=e + d["ECORE"] - float(z["E"]), S2_unprojected=float(c @ op.ss(c)),
                      residual=float(np.linalg.norm(hc - e * c)), wall_s=round(time.time() - t, 1))), flush=True)

# projected energy of the leading determinants: dense <i|HP|j> from the December hardware-singlet code
from cubane_hardware_singlet_energy import neighbors, overlap  # noqa: E402
from chemistry.budget_sqd.determinants import Determinant  # noqa: E402
from chemistry.budget_sqd.dynamic_sci import joint_matrix_element  # noqa: E402
from spsci import SCI, read_fcidump  # noqa: E402

o = np.argsort(-np.abs(c))[:a.lead]
_, h0, g0, e0 = read_fcidump(a.fcidump)
M = SCI(h0, g0, e0, u, log=lambda *x: None)
M.set_space(z["A"][o], z["B"][o], c[o] / np.linalg.norm(c[o]))
mine = M.project(0.0)
D = [Determinant(int(x), int(y)) for x, y in zip(M.A, M.B)]
num = w = 0.0
conf = [(x.alpha & x.beta, x.alpha ^ x.beta) for x in D]
for i, x in enumerate(D):
    for j, y in enumerate(D):
        w += M.c[i] * M.c[j] * overlap(x, y)
        (d1, s1), (d2, s2) = conf[i], conf[j]
        if ((s1 | d1) ^ (s2 | d2)).bit_count() + (d1 ^ d2).bit_count() <= 4 and s2.bit_count() <= 40:
            num += M.c[i] * M.c[j] * sum(joint_matrix_element(x, m, n, h, g, 0.0) * overlap(m, y) for m in neighbors(x, y))
print(json.dumps(dict(lead=a.lead, EP_replay=num / w + e0, dEP=num / w + e0 - mine["EP"], w=w, dw=w - mine["w"], wall_s=round(time.time() - t, 1))))
