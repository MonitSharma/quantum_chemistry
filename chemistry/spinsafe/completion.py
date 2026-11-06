"""Configuration (spatial-occupation) completion of Ms = 0 determinant sets.

A determinant (alpha, beta) has a spatial pattern: doubly occupied set ``d = alpha & beta`` and open
set ``o = alpha ^ beta``. S^2 maps a determinant only into determinants of the same pattern
with the open electrons redistributed, so the span of a set is S^2-invariant exactly when every kept
pattern carries all C(|o|, |o|/2) Ms = 0 spin distributions. A same-set alpha x beta product space
does not have this property; that is why no retained Stage A vector passes the singlet gate.

Sets are represented as boolean masks on the full PySCF FCI grid (``cistring.make_strings`` order),
which for 2Fe-2S (15,504 x 15,504) costs 240 MB. ``grid_index`` maps strings to grid indices.
"""
from __future__ import annotations

from itertools import combinations
from math import comb

import numpy as np


def check_grid(norb, nelec, max_entries=300_000_000):
    """Guard the legacy Ms=0, signed packed-word implementation before allocation."""
    if not 1 <= norb <= 31:
        raise ValueError("legacy full-grid backend supports at most 31 spatial orbitals")
    if len(nelec) != 2 or nelec[0] != nelec[1] or any(x < 0 or x > norb for x in nelec):
        raise ValueError("legacy full-grid backend requires a valid Ms=0 sector")
    entries = comb(norb, nelec[0]) * comb(norb, nelec[1])
    if entries > max_entries:
        raise MemoryError(f"full grid has {entries} entries; use sparse paired occupations or MPS")
    return entries


def full_strings(norb, nelec):
    check_grid(norb, nelec)
    from pyscf.fci import cistring
    A = np.asarray(cistring.make_strings(range(norb), nelec[0]), np.int64)
    B = A if nelec[1] == nelec[0] else np.asarray(cistring.make_strings(range(norb), nelec[1]), np.int64)
    return A, B


def grid_index(strings, full):
    i = np.searchsorted(full, strings)
    if np.any(i >= len(full)) or not np.array_equal(full[i], strings):
        raise ValueError("string not in the full list")
    return i


def popcount(x):
    x = np.asarray(x, np.int64).copy()
    c = np.zeros(x.shape, np.int64)
    while np.any(x):
        c += x & 1
        x >>= 1
    return c


def patterns_of_mask(mask, A, B, chunk=1 << 24):
    """Unique (d, o) patterns present in a grid mask, as two int64 arrays."""
    keys = []
    flat = np.flatnonzero(mask.ravel())
    nb = mask.shape[1]
    for s in range(0, len(flat), chunk):
        f = flat[s:s + chunk]
        a, b = A[f // nb], B[f % nb]
        keys.append(np.unique(((a & b) << 32) | (a ^ b)))
    k = np.unique(np.concatenate(keys)) if keys else np.zeros(0, np.int64)
    return k >> 32, k & 0xFFFFFFFF


def completed_size(o):
    """Number of Ms = 0 determinants spanned by patterns with open sets ``o``."""
    k = popcount(o)
    vals, counts = np.unique(k, return_counts=True)
    return int(sum(int(c) * comb(int(v), int(v) // 2) for v, c in zip(vals, counts)))


def complete_mask(mask, A, B, chunk=200_000):
    """Return the configuration-complete closure of ``mask`` (a new boolean grid) and pattern stats."""
    d, o = patterns_of_mask(mask, A, B)
    out = np.zeros_like(mask)
    k_all = popcount(o)
    stats = {}
    for k in np.unique(k_all):
        k = int(k)
        sel = np.flatnonzero(k_all == k)
        stats[str(k)] = dict(patterns=int(len(sel)), per_pattern=comb(k, k // 2))
        if k == 0:
            ia, ib = grid_index(d[sel], A), grid_index(d[sel], B)
            out[ia, ib] = True
            continue
        combos = np.array(list(combinations(range(k), k // 2)), np.int64)  # (ncomb, k/2)
        for s in range(0, len(sel), chunk):
            dd, oo = d[sel[s:s + chunk]], o[sel[s:s + chunk]]
            pos = _bit_positions(oo, k)                                    # (npat, k)
            sub = np.zeros((len(oo), len(combos)), np.int64)
            for c in range(combos.shape[1]):
                sub |= np.int64(1) << pos[:, combos[:, c]]
            alpha = (dd[:, None] | sub).ravel()
            beta = (dd[:, None] | (oo[:, None] ^ sub)).ravel()
            out[grid_index(alpha, A), grid_index(beta, B)] = True
    return out, dict(n_patterns=int(len(d)), by_open_count=stats)


def _bit_positions(o, k):
    pos = np.zeros((len(o), k), np.int64)
    x = o.copy()
    for j in range(k):
        low = x & -x
        pos[:, j] = np.log2(low).astype(np.int64)
        x ^= low
    if np.any(x):
        raise ValueError("pattern has more open orbitals than expected")
    return pos


def mask_from_determinants(alpha, beta, A, B):
    m = np.zeros((len(A), len(B)), bool)
    m[grid_index(np.asarray(alpha, np.int64), A), grid_index(np.asarray(beta, np.int64), B)] = True
    return m


def is_spin_closed(mask, A, B):
    """True when the mask is configuration complete (closure adds nothing)."""
    closed, _ = complete_mask(mask, A, B)
    return bool(np.array_equal(closed, mask))
