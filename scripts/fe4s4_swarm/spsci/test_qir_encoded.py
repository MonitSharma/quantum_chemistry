"""Interpret the exact QIR of a small encoded circuit, decode it by its output labels, and compare with the bare simulator."""
import re

import numpy as np
import pyqir

import test_qir  # runs the bare-circuit test first
from design_circuit import evolve
from encoded_circuit import build, decode, native
from nexus_encoded import parse, to_qir

k, ncat, ref = 6, 2, 0b010111
occ, vir = [q for q in range(k) if ref >> q & 1], [q for q in range(k) if not ref >> q & 1]
rng, worst = np.random.default_rng(2), 0.0
for _ in range(3):
    G = [(int(i), int(a), float(t)) for i, a, t in zip(rng.choice(occ, 5), rng.choice(vir, 5), rng.uniform(-.8, .8, 5))]
    c = native(build(occ, G, k, ncat))
    psi, meas, order, seen = test_qir.run(str(pyqir.Module.from_bitcode(pyqir.Context(), to_qir(c))), c.n_qubits)
    p = np.abs(psi) ** 2
    idx = np.argwhere(p > 1e-14)
    D, C = np.zeros((len(idx), k + 2), int), np.zeros((len(idx), ncat + 2), int)
    for r, lab in order:
        reg, j = re.match(r"(\w+)\[(\d+)\]", lab).groups()
        j = int(j) + (k + 2) // 2 * (reg == "e")
        (C if reg == "c" else D)[:, j] = idx[:, meas[r]]
    w, ch = decode(D, C, k)
    assert ch.all()
    got, want = np.zeros(2 ** k), np.zeros(2 ** k)
    np.add.at(got, w @ (1 << np.arange(k)), p[tuple(idx.T)])
    for s, v in zip(*evolve(np.uint64(ref), G, cut=0)):
        want[int(s)] += v * v
    worst = max(worst, np.abs(got - want).max())
assert worst < 1e-10
print("PASS: encoded QIR decodes to the bare distribution, worst difference", worst, "| QIR calls", sorted(seen))
# parser round trip on synthetic text in the Helios-1E format, with the repeated first shot in the second chunk
bitsD, bitsC = rng.integers(0, 2, (7, 74)), rng.integers(0, 2, (7, 10))
def shot(x):
    lab = [f"d[{i}]" if i < 37 else f"e[{i - 37}]" for i in range(74)] + [f"c[{i}]" for i in range(10)]
    v = np.r_[bitsD[x], bitsC[x]]
    return "START\n" + "\n".join(f"OUTPUT\tRESULT\t{v[i]}\t{lab[i]}" for i in rng.permutation(84)) + "\nEND\t0\n"
head = "HEADER\tschema_id\tlabeled\n"
D, C, m = parse(head + "".join(map(shot, range(4))) + head + "".join(map(shot, (0, 4, 5, 6))), 74, 10)
assert (D == bitsD).all() and (C == bitsC).all() and m["repeated_first_shots_dropped"] == 1
print("PASS: parser round trip")
