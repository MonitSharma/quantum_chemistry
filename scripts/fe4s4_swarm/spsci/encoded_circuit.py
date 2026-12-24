"""Error-detected Givens circuit in the [[k+2, k, 2]] (Iceberg) code: builder, decoder and exact small-case tests. Submits nothing.

Layout: data qubits 0 (top), 1..k (logical 0..k-1), k+1 (bottom); one GHZ-check ancilla; a cat of `ncat` ancillas; one cat-check ancilla.
  prepare   GHZ from the middle outwards, then compare its two ends with an ancilla (catches a bit flip that spreads along an arm)
  logic     logical XX and YY are the same physical XX and YY, so each Givens rotation keeps its two gates
  readout   X stabilizer through a verified cat state, then every data qubit in Z, which also gives the Z stabilizer
A shot is accepted when both checks read 0 and both stabilizers are +1. The electron-number filter is applied afterwards.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from pytket import Circuit, OpType
from pytket.passes import AutoRebase, RemoveRedundancies


def build(occ, gates, k, ncat, measure=True, echo=True):
    n = k + 2
    c = Circuit(n + ncat + 2)
    p, cat, pc = n, list(range(n + 1, n + 1 + ncat)), n + 1 + ncat
    assert len(occ) % 2 == 0
    mid, x = n // 2, [0] * n
    for q in occ:
        x[q + 1] = 1

    def fan(u, v):  # grow the GHZ state; with echo, directly in the pattern |x> + |not x>, which has fewer equal bits than |0..0> + |1..1>
        if echo and x[u] != x[v]:
            c.X(v)
        c.CX(u, v)

    def flip_all():  # the X stabilizer: no logical effect, but it reverses a common phase drift (used twice)
        if echo:
            for q in range(n):
                c.X(q)

    c.H(mid)
    fan(mid, mid - 1)
    for j in range(1, n):
        if mid + j < n:
            fan(mid + j - 1, mid + j)
        if mid - 1 - j >= 0:
            fan(mid - j, mid - 1 - j)
    c.CX(0, p)
    c.CX(n - 1, p)
    if not echo:
        for q in occ:
            c.X(q + 1)
    flip_all()
    for i, a, th in gates:
        c.XXPhase(th / np.pi, i + 1, a + 1)
        c.YYPhase(th / np.pi, i + 1, a + 1)
    flip_all()
    c.H(cat[0])
    for x, y in zip(cat, cat[1:]):
        c.CX(x, y)
    c.CX(cat[0], pc)
    c.CX(cat[-1], pc)
    for q in range(n):
        c.CX(cat[q % ncat], q)
    for q in cat:
        c.H(q)
    if measure:
        for name, qs in (("d", range(n // 2)), ("e", range(n // 2, n)), ("c", [p] + cat + [pc])):  # Helios: at most 64 bits per register
            r = c.add_c_register(name, len(qs))
            for j, q in enumerate(qs):
                c.Measure(q, r[j])
    return c


def native(c):
    """Rebase only, so that the check structure is not optimised away."""
    c = c.copy()
    AutoRebase({OpType.ZZPhase, OpType.Rx, OpType.Ry, OpType.Rz, OpType.H, OpType.X}).apply(c)
    RemoveRedundancies().apply(c)
    return c


def decode(d, c, k):
    """d: (shots, k+2) bits, c: (shots, ncat+2) bits. Returns logical bits (shots, k) and the four check results (True = passed)."""
    d, c = np.asarray(d, int), np.asarray(c, int)
    checks = np.stack([c[:, 0] == 0, c[:, -1] == 0, c[:, 1:-1].sum(1) % 2 == 0, d.sum(1) % 2 == 0], 1)
    return d[:, 1:-1] ^ d[:, -1:], checks


PAULI = dict(X=np.array([[0, 1], [1, 0]]), Y=np.array([[0, -1j], [1j, 0]]), Z=np.diag([1, -1]))


def statevector(c, err=None):
    """Dense simulation; err = (index of a two-qubit gate, Pauli pair) inserted after that gate. Qubit 0 is the most significant bit."""
    nq, j = c.n_qubits, -1
    psi = np.zeros([2] * nq, complex)
    psi[(0,) * nq] = 1
    for cmd in c.get_commands():
        q = [x.index[0] for x in cmd.args]
        U = cmd.op.get_unitary().reshape([2] * (2 * len(q)))
        psi = np.moveaxis(np.tensordot(U, psi, (range(len(q), 2 * len(q)), q)), range(len(q)), q)
        if len(q) == 2:
            j += 1
            if err and j == err[0]:
                for P, x in zip(err[1], q):
                    if P != "I":
                        psi = np.moveaxis(np.tensordot(PAULI[P], psi, (1, x)), 0, x)
    return psi.ravel()


def distribution(c, k, ncat, err=None):
    """Exact accepted logical distribution (unnormalised), with an optional inserted error."""
    pr = np.abs(statevector(c, err)) ** 2
    nq = c.n_qubits
    idx = np.where(pr > 1e-14)[0]
    b = (idx[:, None] >> np.arange(nq - 1, -1, -1)) & 1
    w, ch = decode(b[:, :k + 2], b[:, k + 2:], k)
    ok = ch.all(1)
    out = np.zeros(2 ** k)
    np.add.at(out, w[ok] @ (1 << np.arange(k)), pr[idx[ok]])
    return out


def self_test():
    from design_circuit import evolve
    rng, worst = np.random.default_rng(5), 0.0
    for k, ncat, ref in ((4, 2, 0b0011), (6, 3, 0b010111), (6, 2, 0b001001)):
        occ, vir = [q for q in range(k) if ref >> q & 1], [q for q in range(k) if not ref >> q & 1]
        for _ in range(3):
            G = [(int(i), int(a), float(t)) for i, a, t in zip(rng.choice(occ, 5), rng.choice(vir, 5), rng.uniform(-.8, .8, 5))]
            want = np.zeros(2 ** k)
            for s, v in zip(*evolve(np.uint64(ref), G, cut=0)):
                want[int(s)] += v * v
            worst = max(worst, np.abs(distribution(native(build(occ, G, k, ncat, False)), k, ncat) - want).max())
    assert worst < 1e-10
    print(f"PASS: ideal encoded circuit accepts every shot and matches the bare distribution, worst difference {worst:.1e}")
    # coherent drift: the same small Z rotation on every data qubit after each stage; accepted share with and without echo
    k, ncat, occ, G = 6, 2, [0, 1, 2, 4], [(0, 3, .5), (1, 5, -.4), (2, 3, .3), (4, 5, .2)]
    share = []
    for echo in (False, True):
        c, e, j = native(build(occ, G, k, ncat, False, echo)), Circuit(k + ncat + 4), 0
        for cmd in c.get_commands():
            e.add_gate(cmd.op, cmd.args)
            if len(cmd.args) == 2:
                j += 1
                if j % 4 == 0:
                    for q in range(k + 2):
                        e.Rz(0.03, q)
        share.append(distribution(e, k, ncat).sum())
    print("accepted share under a common phase drift: without echo %.3f, with echo %.3f" % tuple(share))
    # every two-qubit Pauli after every two-qubit gate, k = 4: how often is an error accepted and does it change the electron-filtered output?
    k, ncat, ref = 4, 2, 0b0011
    G = [(0, 2, .5), (1, 3, -.4), (0, 3, .3)]
    c = native(build([0, 1], G, k, ncat, False))
    clean, num = distribution(c, k, ncat), np.array([bin(w).count("1") == 2 for w in range(2 ** k)])
    n2, bad, tot, where = c.n_2qb_gates(), 0.0, 0, {}
    for g in range(n2):
        for P in (a + b for a in "IXYZ" for b in "IXYZ" if a + b != "II"):
            d = distribution(c, k, ncat, (g, P)) * num
            harm = 0.5 * np.abs(d - clean * d.sum()).sum()  # accepted weight that lands on the wrong output
            bad, tot = bad + harm, tot + 1
            where[g] = where.get(g, 0) + harm / 15
    print(f"single faults (k=4): {tot} inserted, mean accepted wrong weight {bad / tot:.4f}; per gate:", [round(x, 3) for x in where.values()])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--design", type=Path, help="JSON of the bare circuit")
    p.add_argument("--ncat", type=int, default=8)
    p.add_argument("--no-echo", action="store_true")
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    self_test()
    if a.design:
        inf = json.loads(a.design.read_text())["info"]
        occ = [q for q in range(36) if inf["ref_alpha"] >> q & 1] + [q + 36 for q in range(36) if inf["ref_beta"] >> q & 1]
        G = [(int(i) + s, int(x) + s, float(t)) for k, s in (("alpha", 0), ("beta", 36)) for i, x, t in inf[f"gates_{k}"]]
        assert all(i in occ and x not in occ for i, x, _ in G)  # needed for the S gates to cancel
        c = native(build(occ, G, 72, a.ncat, echo=not a.no_echo))
        info = dict(k=72, ncat=a.ncat, echo=not a.no_echo, x_gates=c.n_gates_of_type(OpType.X), n_qubits=c.n_qubits, zz_gates=c.n_2qb_gates(), depth_2q=c.depth_2q(), bare_sha256=inf["sha256"],
                    ref_alpha=inf["ref_alpha"], ref_beta=inf["ref_beta"], gates_alpha=inf["gates_alpha"], gates_beta=inf["gates_beta"],
                    sha256=hashlib.sha256(json.dumps(c.to_dict(), sort_keys=True).encode()).hexdigest())
        print({k: v for k, v in info.items() if not k.startswith("gates")})
        if a.out:
            a.out.write_text(json.dumps(dict(info=info, circuit=c.to_dict())))
