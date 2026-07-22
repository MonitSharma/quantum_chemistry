"""Number-preserving correlated ansatz as a pytket circuit (JW mapping).

Qubit convention (Jordan-Wigner, alpha-then-beta):
  qubit i        = alpha spin-orbital i   (i = 0..norb-1)
  qubit norb + i = beta  spin-orbital i
matching `sqd_core.bitstrings_to_ci_strs(..., order="alpha_then_beta")`.

The ansatz starts from the Hartree-Fock determinant (X gates on the lowest
occupied orbitals of each spin) and applies layers of parameterized
**number-preserving** two-qubit rotations (Givens/hop gates) between orbitals
within each spin sector. This keeps every sampled bitstring a valid electron
configuration and is cheap on all-to-all connectivity. It is a deliberate
LUCJ-lite placeholder — the target upgrade is a full LUCJ (orbital-rotation +
diagonal-Coulomb) ansatz seeded from CCSD amplitudes; the SQD post-processing is
identical either way.
"""
from __future__ import annotations
import numpy as np
from pytket import Circuit, Qubit


def _givens(circ: Circuit, q1: int, q2: int, theta: float):
    """Number-preserving hop gate exp(-i theta (XX+YY)) between two spin-orbitals.

    XX and YY commute and both commute with Z1+Z2, so this exactly preserves
    particle number (mixes |01><->|10>, identity on |00>,|11>). pytket angles are
    in half-turns; `theta` is passed through in those units.
    """
    circ.XXPhase(theta, q1, q2)
    circ.YYPhase(theta, q1, q2)


def build_correlated_ansatz(norb, nelec, depth=1, params=None, seed=0,
                            measure=True, hop_pairs=None):
    """Build the HF-seeded number-preserving ansatz.

    Returns (circuit, n_params). If `params` is None, small random angles are used
    (a stand-in for CCSD-seeded parameters). If `hop_pairs` (list of (i,j) orbital
    pairs) is given, hops are placed on those pairs — e.g. the MI-screened correlated
    pairs — making the cheap brick-wall correlation-aware; otherwise nearest-orbital.
    """
    na, nb = nelec
    nq = 2 * norb
    circ = Circuit(nq, nq if measure else 0)
    # Hartree-Fock reference: occupy lowest na alpha, nb beta orbitals
    for i in range(na):
        circ.X(i)
    for i in range(nb):
        circ.X(norb + i)

    # parameterized number-preserving layers within each spin sector.
    # hop_pairs (optional): explicit list of (i,j) orbital pairs to entangle — e.g. the
    # MI-screened correlated pairs (Fe-Fe/Fe-S). Cheap AND correlation-aware. If None,
    # fall back to a nearest-orbital brick-wall.
    rng = np.random.default_rng(seed)
    pairs = []
    for _ in range(depth):
        if hop_pairs is not None:
            for (i, j) in hop_pairs:
                pairs.append(("a", i, j)); pairs.append(("b", i, j))
        else:
            for off in (0, 1):  # brick-wall of nearest-orbital hops
                for i in range(off, norb - 1, 2):
                    pairs.append(("a", i, i + 1))
                    pairs.append(("b", i, i + 1))
    if params is None:
        params = rng.normal(0, 0.2, size=len(pairs))
    params = np.asarray(params, dtype=float)
    for (spin, i, j), th in zip(pairs, params):
        base = 0 if spin == "a" else norb
        _givens(circ, base + i, base + j, float(th))

    if measure:
        for i in range(nq):
            circ.Measure(Qubit(i), i)
    return circ, len(pairs)
