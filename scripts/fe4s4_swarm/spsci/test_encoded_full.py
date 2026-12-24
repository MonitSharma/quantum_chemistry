"""Exact sparse simulation of the full 84-qubit encoded circuit with a few Givens rotations per spin: are the ideal checks all +1?"""
import json
from pathlib import Path

import numpy as np

from encoded_circuit import build, decode


def simulate(c):
    n, st = c.n_qubits, {0: 1 + 0j}
    for cmd in c.get_commands():
        if cmd.op.type.name == "Measure":
            continue
        q, U, new = [x.index[0] for x in cmd.args], cmd.op.get_unitary(), {}
        m = sum(1 << x for x in q)
        for s, a in st.items():
            j = sum((s >> x & 1) << (len(q) - 1 - i) for i, x in enumerate(q))
            for i2 in np.nonzero(np.abs(U[:, j]) > 1e-14)[0]:
                t = (s & ~m) | sum((int(i2) >> (len(q) - 1 - i) & 1) << x for i, x in enumerate(q))
                new[t] = new.get(t, 0) + U[i2, j] * a
        st = {s: a for s, a in new.items() if abs(a) > 1e-9}
    return st


inf = json.loads(Path("../../../results/fe4s4_swarm/spsci_v1/circuit_er12_G47_b2.json").read_text())["info"]
occ = [q for q in range(36) if inf["ref_alpha"] >> q & 1] + [q + 36 for q in range(36) if inf["ref_beta"] >> q & 1]
G = [(int(i) + s, int(x) + s, float(t)) for k, s in (("alpha", 0), ("beta", 36)) for i, x, t in inf[f"gates_{k}"][:2]]
for ncat in (8, 3):
    for echo in (False, True):
        c = build(occ, G, 72, ncat, False, echo)  # before the gate-by-gate rebase, which would leave the sparse regime
        st = simulate(c)
        S = list(st)
        b = np.array([[s >> q & 1 for q in range(c.n_qubits)] for s in S])
        w, ch = decode(b[:, :74], b[:, 74:], 72)
        p = np.array([abs(st[s]) ** 2 for s in S])
        print(f"ncat={ncat} echo={echo}: support {len(S)}, norm {p.sum():.6f}, pass probability GHZ, cat, X, Z =", np.round(p @ ch, 6),
              "| right electron number", round(float(p[(w[:, :36].sum(1) == 27) & (w[:, 36:].sum(1) == 27)].sum()), 6))
