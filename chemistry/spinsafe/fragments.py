"""Exact, capped fragment-product reconstruction for the first feasibility gate.

This is NOT an MPS/SqDMRG implementation. It tests the product-space hypothesis
with an exact selected-space operator, and refuses products above the declared cap.
Local spin completion retains all Ms components, including odd-electron fragments.
Global particle counts are enforced when combining fragments. Orbital indices
remain in the original basis, avoiding an implicit fermionic reordering.
"""
from itertools import product
from collections import Counter
import numpy as np
from chemistry.teacher.sparse import validate_occupations


def local_spaces(alpha, beta, norb, nelec, fragments):
    validate_occupations(np.asarray(alpha), np.asarray(beta), norb, nelec)
    if sorted(p for fragment in fragments for p in fragment) != list(range(norb)):
        raise ValueError("fragments must partition every orbital exactly once")
    spaces = []
    for fragment in fragments:
        if not fragment or len(fragment) > 12:
            raise ValueError("pilot fragments require 1..12 spatial orbitals")
        mask = sum(1 << p for p in fragment)
        patterns = {(int(a & b) & mask, int(a ^ b) & mask) for a, b in zip(alpha, beta)}
        states = set()
        for doubly, singly in patterns:
            sub = singly
            while True:
                states.add((doubly | sub, doubly | (singly ^ sub)))
                if sub == 0:
                    break
                sub = (sub - 1) & singly
        spaces.append(sorted(states))
    return spaces


def sector_dimension(spaces, nelec):
    counts = {(0, 0): 1}
    for space in spaces:
        local = Counter((a.bit_count(), b.bit_count()) for a, b in space)
        updated = Counter()
        for (na, nb), count in counts.items():
            for (a, b), mult in local.items():
                if na + a <= nelec[0] and nb + b <= nelec[1]:
                    updated[na + a, nb + b] += count * mult
        counts = updated
    return int(counts.get(tuple(nelec), 0))


def reconstruct(alpha, beta, norb, nelec, fragments, max_determinants=1_000_000):
    spaces = local_spaces(alpha, beta, norb, nelec, fragments)
    dimension = sector_dimension(spaces, nelec)
    report = dict(method="exact-fragment-product", fragments=fragments,
                  local_dimensions=list(map(len, spaces)), sector_dimension=dimension,
                  max_determinants=max_determinants, compression="none", spin_completion="all local Ms")
    if dimension > max_determinants:
        return None, dict(report, status="capacity_gate", reason="product exceeds determinant cap; requires MPS backend")
    # Precompute suffix sector possibilities to avoid enumerating forbidden products.
    suffix = [{(0, 0)} for _ in range(len(spaces) + 1)]
    for i in range(len(spaces) - 1, -1, -1):
        local = {(a.bit_count(), b.bit_count()) for a, b in spaces[i]}
        suffix[i] = {(a + c, b + d) for a, b in local for c, d in suffix[i + 1]
                     if a + c <= nelec[0] and b + d <= nelec[1]}
    out = np.empty((dimension, 2), dtype=np.int64)
    cursor = 0

    def visit(i, alpha, beta, na, nb):
        nonlocal cursor
        if i == len(spaces):
            out[cursor] = alpha, beta
            cursor += 1
            return
        for a, b in spaces[i]:
            ca, cb = na + a.bit_count(), nb + b.bit_count()
            if (nelec[0] - ca, nelec[1] - cb) in suffix[i + 1]:
                visit(i + 1, alpha | a, beta | b, ca, cb)

    visit(0, 0, 0, 0, 0)
    if cursor != dimension:
        raise RuntimeError("fragment dimension/enumeration mismatch")
    return out[np.lexsort((out[:, 1], out[:, 0]))], dict(report, status="enumerated")
