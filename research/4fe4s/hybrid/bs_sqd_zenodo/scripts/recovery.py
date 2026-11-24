"""SQD-style configuration recovery (own implementation of the rule in Robledo-Moreno et al. 2025).

Each spin half with the wrong electron count is repaired by flipping bits. Excess electrons are
removed preferentially from orbitals with low average occupation n_p, missing electrons are added
preferentially to orbitals with high n_p: weight = |x_p - n_p| + delta, sampled without replacement
(Gumbel top-k). The occupation prior starts at the BS-UHF reference and is then updated from the
diagonalized state. This simplifies qiskit-addon-sqd's modified-ReLU weighting; it is not their code.

shuffle_rows() is the noise control: bits are permuted inside each half of each row, which keeps every
row's electron counts but removes all orbital information.
"""
import numpy as np


def bits_from_ints(x, n):
    return ((x[:, None] >> np.arange(n)[None, :]) & 1).astype(np.int8)


def ints_from_bits(b):
    return b.astype(np.int64) @ (1 << np.arange(b.shape[1], dtype=np.int64))


def recover(strings, n, ne, occ, rng, delta=0.01):
    """Repair integer strings (bit k = orbital k) to exactly ne electrons using occupations occ[n]."""
    b = bits_from_ints(strings, n)
    cnt = b.sum(axis=1)
    out = b.copy()
    g = -np.log(-np.log(rng.random(b.shape)))  # Gumbel noise
    # too many electrons: switch off occupied bits, weight (1 - n_p)
    hi = cnt > ne
    if hi.any():
        w = np.where(b[hi] == 1, np.log(np.abs(1 - occ)[None, :] + delta) + g[hi], -np.inf)
        order = np.argsort(-w, axis=1)
        k = cnt[hi] - ne
        rows = np.nonzero(hi)[0]
        mask = np.arange(n)[None, :] < k[:, None]
        r_idx = np.repeat(rows, k)
        c_idx = order[mask]
        out[r_idx, c_idx] = 0
    lo = cnt < ne
    if lo.any():
        w = np.where(b[lo] == 0, np.log(np.abs(occ)[None, :] + delta) + g[lo], -np.inf)
        order = np.argsort(-w, axis=1)
        k = ne - cnt[lo]
        rows = np.nonzero(lo)[0]
        mask = np.arange(n)[None, :] < k[:, None]
        out[np.repeat(rows, k), order[mask]] = 1
    assert (out.sum(axis=1) == ne).all()
    return ints_from_bits(out)


def shuffle_rows(strings, n, rng):
    b = bits_from_ints(strings, n)
    idx = np.argsort(rng.random(b.shape), axis=1)
    return ints_from_bits(np.take_along_axis(b, idx, axis=1))


def top_k(strings, k, keep=()):
    u, c = np.unique(strings, return_counts=True)
    order = np.lexsort((u, -c))
    sel = list(dict.fromkeys([int(x) for x in keep] + [int(x) for x in u[order]]))
    return np.asarray(sel[:k], dtype=np.int64)


def occupations(civ, strs, n):
    wa = (civ ** 2).sum(axis=1)
    wb = (civ ** 2).sum(axis=0)
    ba = ((strs[0][:, None] >> np.arange(n)[None, :]) & 1)
    bb = ((strs[1][:, None] >> np.arange(n)[None, :]) & 1)
    return wa @ ba / wa.sum(), wb @ bb / wb.sum()
