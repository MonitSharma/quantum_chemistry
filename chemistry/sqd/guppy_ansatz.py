"""Generate the number-preserving SQD ansatz as a Guppy program -> HUGR.

Helios runs the HUGR/Guppy stack (not pytket/QIR). We emit a Guppy source file
with the ansatz unrolled (angles baked in), import it, and compile to a HUGR
package for submission via qnexus to Helios-1SC / Helios-1E / Helios-1.

Qubit convention matches sqd_core (alpha-then-beta): qubit i = alpha orbital i
(i<norb), qubit norb+i = beta orbital i. Number-preserving hop = Givens rotation
built from cx + ry (identity on |00>,|11>, mixes |01><->|10>), so every measured
bitstring is a valid electron configuration.
"""
from __future__ import annotations
import importlib.util
import os
import tempfile
import numpy as np


def brickwork_pairs(norb, depth):
    """Return spin-orbital hop pairs for the alpha-then-beta brick wall."""
    if norb < 2:
        raise ValueError("norb must be at least 2")
    if depth < 1:
        raise ValueError("depth must be at least 1")
    pairs = []
    for _ in range(depth):
        for off in (0, 1):
            for i in range(off, norb - 1, 2):
                pairs.append((i, i + 1))
                pairs.append((norb + i, norb + i + 1))
    return pairs


def _hop_lines(a, b, theta):
    # Givens(theta) on (a,b) = cx(a,b); CRY(2*theta, ctrl=b, tgt=a); cx(a,b)
    # CRY(2t,b,a) = ry(t,a); cx(b,a); ry(-t,a); cx(b,a)
    # Qiskit theta is in radians; Guppy angle values are half-turns.
    halfturns = theta / np.pi
    return [
        f"    cx(q{a}, q{b})",
        f"    ry(q{a}, angle({halfturns:.15g}))",
        f"    cx(q{b}, q{a})",
        f"    ry(q{a}, angle({-halfturns:.15g}))",
        f"    cx(q{b}, q{a})",
        f"    cx(q{a}, q{b})",
    ]


def generate_source(norb, nelec, depth=2, seed=1):
    na, nb = nelec
    nq = 2 * norb
    if not (0 <= na <= norb and 0 <= nb <= norb):
        raise ValueError(f"invalid electron sector {nelec} for {norb} orbitals")
    rng = np.random.default_rng(seed)
    pairs = brickwork_pairs(norb, depth)
    angles = rng.normal(0, 0.2, size=len(pairs))

    L = ["from guppylang import guppy",
         "from guppylang.std.quantum import qubit, cx, ry, x, measure",
         "from guppylang.std.angles import angle",
         "from guppylang.std.builtins import result", "",
         "@guppy", "def main() -> None:"]
    for i in range(nq):
        L.append(f"    q{i} = qubit()")
    for i in range(na):           # HF: occupy lowest na alpha
        L.append(f"    x(q{i})")
    for i in range(nb):           # occupy lowest nb beta
        L.append(f"    x(q{norb + i})")
    for (a, b), th in zip(pairs, angles):
        L += _hop_lines(a, b, float(th))
    for i in range(nq):
        L.append(f'    result("q{i:02d}", measure(q{i}))')
    return "\n".join(L) + "\n", len(pairs), nq


def build_hugr(norb, nelec, depth=2, seed=1):
    """Generate, import, and compile the Guppy ansatz to a HUGR package."""
    src, npar, nq = generate_source(norb, nelec, depth, seed)
    # Guppy needs a real source file for introspection. Keep it temporary so a
    # smoke test cannot overwrite the checked-in example generated program.
    with tempfile.TemporaryDirectory(prefix="guppy-ansatz-") as tmpdir:
        source_path = os.path.join(tmpdir, "generated_guppy_ansatz.py")
        with open(source_path, "w") as f:
            f.write(src)
        spec = importlib.util.spec_from_file_location("_generated_guppy_ansatz", source_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        hugr_pkg = mod.main.compile()
    return hugr_pkg, npar, nq


if __name__ == "__main__":
    import sys
    norb = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    na = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    pkg, npar, nq = build_hugr(norb, (na, na))
    print(f"Guppy ansatz -> HUGR OK: {nq} qubits, {npar} hops, pkg={type(pkg).__name__}")
