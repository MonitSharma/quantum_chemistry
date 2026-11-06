"""Arm A baseline: Hamiltonian-driven, spin-complete growth of a selected space.

From a core space V (a configuration-complete mask), repeat:
  1. solve the physical Hamiltonian on V (lowest singlet, ``solver.solve``);
  2. form the exact residual on the whole Ms = 0 space, r = (H c) outside V, with one full-grid PySCF
     sigma (affordable for 2Fe-2S, 2.4e8 points; larger systems need a screened version);
  3. score every outside determinant by its Epstein-Nesbet second-order contribution
     s_a = r_a^2 / max(|H_aa - E|, delta);
  4. add whole spatial patterns (so V stays configuration complete) in order of score per
     determinant until V reaches the next size on the growth schedule.
Every step records the variational energy, <S^2>, the projected residual and the EN-PT2 estimate
sum_a r_a^2 / (E - H_aa). The variational energy and the PT2-corrected estimate are reported separately.
"""
from __future__ import annotations

import time

import numpy as np

from chemistry.spinsafe import completion
from chemistry.spinsafe.solver import solve


class FullSpace:
    """Full Ms = 0 grid for one Hamiltonian: strings, diagonal, full sigma and spatial-pattern ids."""

    def __init__(self, h1, eri, norb, nelec, ecore):
        completion.check_grid(norb, nelec)
        from pyscf.fci import cistring, direct_spin1
        self.h1, self.eri, self.norb, self.nelec, self.ecore = h1, eri, norb, tuple(nelec), float(ecore)
        self.A, self.B = completion.full_strings(norb, self.nelec)
        self.shape = (len(self.A), len(self.B))
        self._ds1 = direct_spin1
        self.h2e = direct_spin1.absorb_h1e(h1, eri, norb, self.nelec, 0.5)
        la = cistring.gen_linkstr_index_trilidx(range(norb), self.nelec[0])
        self.link = (la, la if self.nelec[1] == self.nelec[0] else
                     cistring.gen_linkstr_index_trilidx(range(norb), self.nelec[1]))
        self.hdiag = np.asarray(direct_spin1.make_hdiag(h1, eri, norb, self.nelec)).ravel()
        self._pattern = None

    def sigma(self, full_vec):
        return np.asarray(self._ds1.contract_2e(self.h2e, full_vec.reshape(self.shape), self.norb, self.nelec,
                                                link_index=self.link)).ravel()

    def patterns(self):
        """(pattern id per flat grid index, determinants per pattern). Computed once."""
        if self._pattern is None:
            nA, nB = self.shape
            pid = np.empty(nA * nB, np.int64)
            keys = []
            for i in range(nA):  # row by row keeps peak memory at one row of keys
                a = self.A[i]
                keys.append(((a & self.B) << 32) | (a ^ self.B))
            k = np.concatenate(keys)
            uniq, inv = np.unique(k, return_inverse=True)
            pid[:] = inv
            self._pattern = (pid, np.bincount(inv), uniq)
        return self._pattern

    def hf_mask(self):
        """The single lowest-diagonal determinant, completed (a closed shell: dimension 1)."""
        m = np.zeros(self.shape, bool)
        m.ravel()[int(np.argmin(self.hdiag))] = True
        cm, _ = completion.complete_mask(m, self.A, self.B)
        return cm


def score_outside(fs, mask, x, idx, energy_eh, delta=1e-4):
    """EN scores of every determinant outside the mask, and the EN-PT2 energy estimate."""
    full = np.zeros(fs.shape[0] * fs.shape[1])
    full[idx] = x
    r = fs.sigma(full)
    r[mask.ravel()] = 0.0
    e = energy_eh - fs.ecore
    den = e - fs.hdiag
    r2 = r * r
    s = r2 / np.maximum(np.abs(den), delta)
    pt2 = float(np.sum(r2 / np.where(np.abs(den) < delta, -delta, den)))
    return s, pt2


def grow(fs, mask, s, target_dim):
    """Add outside patterns by EN score per determinant until the mask holds at most ``target_dim``."""
    pid, size, _ = fs.patterns()
    flat = mask.ravel()
    inside = np.zeros(size.size, bool)
    inside[pid[flat]] = True
    pscore = np.bincount(pid, weights=s, minlength=size.size)
    cand = np.flatnonzero(~inside & (pscore > 0))
    order = cand[np.argsort(-pscore[cand] / size[cand], kind="stable")]
    room = target_dim - int(flat.sum())
    selected = []
    for candidate in order:
        if size[candidate] <= room:
            selected.append(candidate)
            room -= int(size[candidate])
        if room == 0:
            break
    take = np.asarray(selected, dtype=np.int64)
    add = np.zeros(size.size, bool)
    add[take] = True
    new = flat | add[pid]
    return new.reshape(mask.shape), dict(patterns_added=int(take.size), determinants_added=int(size[take].sum()),
                                          candidate_patterns=int(cand.size),
                                          captured_score_fraction=float(pscore[take].sum() / max(pscore[cand].sum(), 1e-300)))


def schedule(start, target, growth):
    if start < 1 or target < start or not np.isfinite(growth) or growth <= 1:
        raise ValueError("require 1 <= start <= target and finite growth > 1")
    sizes = []
    d = int(start)
    while max(d + 1, int(d * growth)) < target:
        d = max(d + 1, int(d * growth))
        sizes.append(d)
    sizes.append(int(target))
    return sizes


def expand(fs, core_mask, targets, *, growth=2.0, penalty=0.05, tol=1e-8, maxsub=30, keep=8, log=None,
           on_step=None, max_bytes=64 * 2 ** 30):
    """Grow from ``core_mask`` through a geometric schedule, recording a full solve at each final
    size in ``targets`` (ascending). ``core_mask`` must be configuration complete."""
    if not completion.is_spin_closed(core_mask, fs.A, fs.B):
        raise ValueError("core must be configuration complete")
    mask = core_mask
    steps = []
    x_prev = None
    for target in sorted(int(t) for t in targets):
        for size in schedule(int(mask.sum()), target, growth) if mask.sum() < target else []:
            t0 = time.time()
            x, op, rec = solve(fs.h1, fs.eri, fs.norb, fs.nelec, mask, fs.ecore, spin_closed=True, penalty=penalty,
                               x0_full=x_prev, tol=tol, maxsub=maxsub, keep=keep, log=log, max_bytes=max_bytes)
            idx = op.idx
            del op  # free the CSR matrices before the full-space residual
            s, pt2 = score_outside(fs, mask, x, idx, rec["energy_eh"])
            rec.update(pt2_en_eh=pt2, energy_plus_pt2_eh=rec["energy_eh"] + pt2, step_wall_s=time.time() - t0)
            steps.append(rec)
            if on_step:
                on_step(rec)
            x_prev = np.zeros(mask.size)
            x_prev[idx] = x
            mask, info = grow(fs, mask, s, size)
            info["grown_to"] = int(mask.sum())
            rec["growth"] = info
            if log:
                log(f"dim {rec['dimension']} E={rec['energy_eh']:.10f} PT2={pt2:.6f} -> grown to {info['grown_to']}")
        t0 = time.time()
        x, op, rec = solve(fs.h1, fs.eri, fs.norb, fs.nelec, mask, fs.ecore, spin_closed=True, penalty=penalty,
                           x0_full=x_prev, tol=tol, maxsub=maxsub, keep=keep, log=log, max_bytes=max_bytes)
        idx = op.idx
        del op
        s, pt2 = score_outside(fs, mask, x, idx, rec["energy_eh"])
        rec.update(pt2_en_eh=pt2, energy_plus_pt2_eh=rec["energy_eh"] + pt2, step_wall_s=time.time() - t0,
                   final_for_target=target)
        steps.append(rec)
        if on_step:
            on_step(rec)
        x_prev = np.zeros(mask.size)
        x_prev[idx] = x
    return steps, mask, x_prev
