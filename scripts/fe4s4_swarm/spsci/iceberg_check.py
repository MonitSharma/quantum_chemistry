"""Small exact check of an error-detected version of the Givens circuit in the [[k+2, k, 2]] code. Submits nothing.

Logical XX and YY on two data qubits are the physical XX and YY on the same two qubits, so a Givens rotation keeps its two gates.
The S gates of the bare circuit act only on virtual orbitals and cancel, up to phases that a Z-basis measurement cannot see.
"""
import itertools

import numpy as np

from design_circuit import evolve
from run_pools import U64


def rot(psi, P, i, a, th, n):
    """exp(-i th/2 P_i P_a) for P in {X, Y}; qubit q is axis q."""
    f = np.flip(psi, (i, a)).copy()
    if P == "Y":  # Y_i Y_a |xy> = -(-1)^(x+y) |x'y'>
        s = np.ones([2] * n)
        for q in (i, a):
            s = s * np.array([1, -1]).reshape([2 if k == q else 1 for k in range(n)])
        f = -s * f
    return np.cos(th / 2) * psi - 1j * np.sin(th / 2) * f


rng, k = np.random.default_rng(3), 6
n, worst, caught, silent = k + 2, 0.0, 0, 0
for _ in range(10):
    ref = 0b001011
    occ, vir = [q for q in range(k) if ref >> q & 1], [q for q in range(k) if not ref >> q & 1]
    G = [(int(i), int(a), float(t)) for i, a, t in zip(rng.choice(occ, 6), rng.choice(vir, 6), rng.uniform(-.8, .8, 6))]
    x = [0] + [ref >> q & 1 for q in range(k)] + [0]  # physical order: top, data 1..k, bottom
    if sum(x) % 2:
        x[0] ^= 1  # logical X also flips the top qubit
    psi = np.zeros([2] * n, complex)
    psi[tuple(x)] = psi[tuple(1 - b for b in x)] = 2 ** -.5
    def run(psi, err=None):
        for g, (i, a, th) in enumerate(G):
            for P in "XY":
                psi = rot(psi, P, i + 1, a + 1, th, n)
            if err and err[0] == g:
                psi = np.flip(psi, err[1]) if err[2] == "X" else psi * np.array([1, -1]).reshape([2 if q == err[1] else 1 for q in range(n)])
        return psi
    def readout(psi):
        plus = (psi + np.flip(psi, tuple(range(n)))) / 2  # X stabilizer = +1
        d, kept = {}, 0.0
        for m in itertools.product((0, 1), repeat=n):
            if (sum(m) - sum(x)) % 2 == 0:
                w = sum((m[q + 1] ^ m[-1]) << q for q in range(k))
                pr = abs(plus[m]) ** 2
                d[w] = d.get(w, 0) + pr
                kept += pr
        return d, kept
    d, kept = readout(run(psi))
    want = {int(s): v * v for s, v in zip(*evolve(U64(ref), G, cut=0))}
    assert abs(kept - 1) < 1e-12
    worst = max(worst, max(abs(d.get(w, 0) - want.get(w, 0)) for w in set(d) | set(want)))
    for q in range(n):
        for P in "XZ":
            if readout(run(psi, (2, q, P)))[1] < 1e-12:
                caught += 1
            else:
                silent += 1
assert worst < 1e-12 and silent == 0
print(f"PASS: encoded circuit gives the bare distribution (worst {worst:.1e}); all {caught} inserted single X or Z errors detected")
g2 = 188 + 73 + 2 + 2 * 74
print("72 logical qubits: data", 74, "+ 2 ancillas; two-qubit gates about", g2, "| HQC per shot, scaled to the official quote:",
      round((14 * g2 + 5 * 76) / 5000 * 0.664 / 0.5984, 2))
