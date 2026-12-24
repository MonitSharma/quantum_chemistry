"""Build the 72-qubit Givens circuit of design_circuit.py in pytket, and check it against `evolve`. Submits nothing."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from pytket import Circuit, OpType
from pytket.passes import AutoRebase, FullPeepholeOptimise, RemoveRedundancies

from design_circuit import evolve, single_amplitudes
from run_pools import bits


def givens(c, i, a, th):
    """Real rotation |1_i 0_a> -> cos|1_i 0_a> + sin|0_i 1_a>, 2 two-qubit gates (pytket angles are in half-turns)."""
    c.Sdg(a)
    c.XXPhase(th / np.pi, i, a)
    c.YYPhase(th / np.pi, i, a)
    c.S(a)


def build(ref_a, ref_b, gates_a, gates_b, n=36, measure=True):
    c = Circuit(2 * n)
    for off, ref, gates in ((0, ref_a, gates_a), (n, ref_b, gates_b)):
        for q in range(n):
            if int(ref) >> q & 1:
                c.X(off + q)
        for i, a, th in gates:
            givens(c, off + i, off + a, th)
    if measure:
        for name, off in (("a", 0), ("b", n)):
            r = c.add_c_register(name, n)
            for q in range(n):
                c.Measure(off + q, r[q])
    return c


def self_test():
    rng, n = np.random.default_rng(0), 5
    for _ in range(10):
        ref = 0b00111
        g = [(int(i), int(a), float(t)) for i, a, t in zip(rng.integers(0, 3, 6), rng.integers(3, 5, 6), rng.uniform(-.8, .8, 6))]
        S, v = evolve(np.uint64(ref), g, cut=0)
        psi = build(ref, ref, g, g, n, measure=False).get_statevector()
        p = np.abs(psi.reshape(2 ** n, 2 ** n)) ** 2
        want = np.zeros(2 ** n)
        for s, x in zip(S, v):
            want[int(f"{int(s):0{n}b}"[::-1], 2)] += x * x  # pytket: qubit 0 is the most significant bit
        assert np.abs(p - np.outer(want, want)).max() < 1e-12
    print("circuit matches the simulator on 10 random 10-qubit cases")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--design-state", type=Path)
    p.add_argument("--givens", type=int, default=47)
    p.add_argument("--boost", type=float, default=2.0)
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    self_test()
    if a.design_state:
        d = np.load(a.design_state)
        k = np.argmax(np.abs(d["c"]))
        ra, rb = d["A"][k], d["B"][k]
        G = [[(i, x, float(np.arctan(min(a.boost * t, 1.0)))) for t, i, x in single_amplitudes(*s)[:a.givens]]
             for s in ((d["A"], d["B"], d["c"], ra, rb), (d["B"], d["A"], d["c"], rb, ra))]
        c = build(ra, rb, *G)
        raw = c.n_2qb_gates()
        AutoRebase({OpType.ZZPhase, OpType.PhasedX, OpType.Rz}).apply(c)
        RemoveRedundancies().apply(c)
        nz, ns = c.n_2qb_gates(), c.n_gates_of_type(OpType.PhasedX)
        info = dict(n_qubits=c.n_qubits, zz_gates=nz, zz_before_rebase=raw, one_qubit_gates=ns, depth_2q=c.depth_2q(),
                    hqc_per_shot_estimate=(14 * nz + 5 * c.n_qubits) / 5000, ref_alpha=int(ra), ref_beta=int(rb), gates_alpha=G[0], gates_beta=G[1],
                    sha256=hashlib.sha256(json.dumps(c.to_dict(), sort_keys=True).encode()).hexdigest())
        print({k: v for k, v in info.items() if not k.startswith("gates")})
        if a.out:
            a.out.write_text(json.dumps(dict(info=info, circuit=c.to_dict())))
