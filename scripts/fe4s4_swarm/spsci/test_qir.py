"""Interpret the exact QIR text produced for Helios on 10-qubit cases and compare its output distribution with `evolve`."""
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import run_helios_4fe4s_nexus as nx  # noqa: E402
from build_circuit import build  # noqa: E402
from design_circuit import evolve  # noqa: E402


def qir_text(circ):
    import pyqir
    code, meta = nx.compile_to_qir_base_bitcode(circ)
    return str(pyqir.Module.from_bitcode(pyqir.Context(), code)), meta


def run(text, nq):
    X, Y, Z = np.array([[0, 1], [1, 0]]), np.array([[0, -1j], [1j, 0]]), np.diag([1, -1])
    psi = np.zeros([2] * nq, complex)
    psi[(0,) * nq] = 1
    num = lambda s: [int(x) if x else 0 for x in re.findall(r"(?:inttoptr \(i64 (\d+) to ptr\)|\bnull\b)", s)]
    ang = lambda s: float(eval_double(re.search(r"double ([^,)]+)", s).group(1)))
    meas, order = {}, []
    labels = {k: v for k, v in re.findall(r'(@\w+)\s*=.*?c"([^"\\]+)', text)}
    seen = set()
    for line in text.splitlines():
        m = re.search(r"call .*?@__quantum__(qis|rt)__(\w+?)(?:__body|__adj)?\((.*)\)", line)
        if not m:
            continue
        op, args = m.group(2), m.group(3)
        seen.add(op)
        q = num(args)
        if op in ("rx", "ry", "rz", "h", "x"):
            P = dict(rx=X, ry=Y, rz=Z, h=(X + Z) / np.sqrt(2), x=X)[op]
            U = P if op in "hx" else np.cos(ang(args) / 2) * np.eye(2) - 1j * np.sin(ang(args) / 2) * P
            psi = np.moveaxis(np.tensordot(U, psi, (1, q[0])), 0, q[0])
        elif op in ("rzz", "cx", "cnot"):
            if op == "rzz":
                U = np.diag(np.exp(-1j * ang(args) / 2 * np.array([1, -1, -1, 1])))
            else:
                U = np.eye(4)[[0, 1, 3, 2]]
            psi = np.moveaxis(np.tensordot(U.reshape(2, 2, 2, 2), psi, ((2, 3), q[:2])), (0, 1), q[:2])
        elif op == "mz":
            meas[q[1]] = q[0]
        elif op.endswith("result_record_output"):
            g = re.search(r"@\w+(?!.*@)", args)
            order.append((q[0], labels.get(g.group(0)) if g else None))
        elif op not in ("initialize", "array_record_output", "tuple_record_output"):
            raise ValueError(f"unhandled QIR call {op}: {line}")
    return psi, meas, order, seen


def eval_double(s):
    s = s.strip()
    return np.frombuffer(bytes.fromhex(s[2:]), ">f8")[0] if s.startswith("0x") else float(s)


rng, n, worst = np.random.default_rng(1), 5, 0.0
for case in range(8):
    ra, rb = 0b00111, 0b01101
    G = []
    for ref in (ra, rb):
        o, e = [q for q in range(n) if ref >> q & 1], [q for q in range(n) if not ref >> q & 1]
        G.append([(int(i), int(a), float(t)) for i, a, t in zip(rng.choice(o, 6), rng.choice(e, 6), rng.uniform(-.8, .8, 6))])
    text, _ = qir_text(build(ra, rb, *G, n))
    psi, meas, order, seen = run(text, 2 * n)
    if case == 0:
        print("QIR calls:", sorted(seen), "| record labels:", [x[1] for x in order][:3], "...")
    assert len(meas) == 2 * n and len(order) == 2 * n
    got, p = {}, np.abs(psi) ** 2
    for idx in np.ndindex(*p.shape):
        word = {"a": 0, "b": 0}
        for r, lab in order:
            reg, k = re.match(r"(\w+)\[(\d+)\]", lab).groups()
            word[reg] |= idx[meas[r]] << int(k)
        got[word["a"], word["b"]] = got.get((word["a"], word["b"]), 0) + p[idx]
    A, B = (dict(zip(*map(np.ndarray.tolist, evolve(np.uint64(r), g, cut=0)))) for r, g in ((ra, G[0]), (rb, G[1])))
    worst = max(worst, max(abs(v - (A.get(a, 0) * B.get(b, 0)) ** 2) for (a, b), v in got.items()))
assert worst < 1e-10, worst
print("PASS: compiled QIR gives the simulator's distribution on 8 random 10-qubit cases, worst difference", worst)
