"""Shared steps for the Phase 0 scripts: selections, completion, solve, save.

A selection is a boolean mask on the full grid of the teacher's orbital basis:
  ``support``     every determinant of the teacher grid (S x S for a product-space teacher)
  ``top:K``       the K determinants of largest |c| in the teacher
  ``shots:T:s``   the distinct determinants in T ideal shots from |c|^2 with seed s (WP0.3 control)
"""
from __future__ import annotations

import json
import os
import time

import numpy as np

from chemistry.spinsafe import completion
from chemistry.spinsafe.solver import solve
from chemistry.teacher.package import embed_full, sha256_file


def log(*x):
    print(time.strftime("%Y-%m-%dT%H:%M:%S"), *x, flush=True)


class Context:
    """Teacher, rotated Hamiltonian, full strings and the teacher embedded in the full grid."""

    def __init__(self, teacher, h1, eri, ecore):
        self.teacher, self.h1, self.eri, self.ecore = teacher, h1, eri, ecore
        self.A, self.B = completion.full_strings(teacher.norb, teacher.nelec)
        self.full = embed_full(teacher)
        self._cdf = None

    def mask_support(self):
        m = np.zeros(self.full.shape, bool)
        from chemistry.teacher.sparse import SparseTeacher
        if isinstance(self.teacher, SparseTeacher):
            m[completion.grid_index(self.teacher.alpha, self.A), completion.grid_index(self.teacher.beta, self.B)] = True
            return m
        ia = completion.grid_index(self.teacher.alpha_strings, self.A)
        ib = completion.grid_index(self.teacher.beta_strings, self.B)
        m[np.ix_(ia, ib)] = True
        return m

    def mask_top(self, k):
        a, b, _ = self.teacher.top_determinants(k)
        return completion.mask_from_determinants(a, b, self.A, self.B)

    def mask_shots(self, shots, seed):
        if self._cdf is None:
            p = self.full.ravel() ** 2
            self._cdf = np.cumsum(p / p.sum())
        rng = np.random.default_rng(seed)
        u = np.sort(rng.random(int(shots)))
        flat = np.minimum(np.searchsorted(self._cdf, u, side="right"), self._cdf.size - 1)
        m = np.zeros(self.full.size, bool)
        m[flat] = True
        return m.reshape(self.full.shape)

    def mask(self, spec):
        kind, *args = spec.split(":")
        if kind == "support":
            return self.mask_support()
        if kind == "top":
            return self.mask_top(int(float(args[0])))
        if kind == "shots":
            return self.mask_shots(int(float(args[0])), int(args[1]) if len(args) > 1 else 0)
        raise ValueError(f"unknown selection {spec}")

    def weight(self, mask):
        return float(np.sum(self.full[mask] ** 2))


def describe(ctx, spec, complete=True):
    """Counts for a selection and its configuration-complete closure (no solve)."""
    t = time.time()
    m = ctx.mask(spec)
    rec = dict(selection=spec, selected_dimension=int(m.sum()), selected_teacher_weight=ctx.weight(m))
    cm = None
    if complete:
        cm, stats = completion.complete_mask(m, ctx.A, ctx.B)
        rec.update(completed_dimension=int(cm.sum()), completion_ratio=float(cm.sum() / max(m.sum(), 1)),
                   completed_teacher_weight=ctx.weight(cm), already_closed=bool(np.array_equal(cm, m)), **stats)
    rec["wall_s"] = time.time() - t
    return m, cm, rec


def run_solve(ctx, mask, *, spin_closed, penalty, warm_start, tol, maxsub, out_npz=None, label="", backend="auto",
              keep=3):
    x0 = ctx.full if warm_start == "teacher" else None
    x, op, rec = solve(ctx.h1, ctx.eri, ctx.teacher.norb, ctx.teacher.nelec, mask, ctx.ecore,
                       spin_closed=spin_closed, penalty=penalty, x0_full=x0, tol=tol, maxsub=maxsub, keep=keep,
                       backend=backend, log=lambda s: log(label, s))
    rec["warm_start_source"] = warm_start
    rec["lane"] = ctx.teacher.lane
    full_x = np.zeros(ctx.full.size)
    full_x[op.idx] = x
    rec["overlap_with_teacher"] = float(abs(full_x @ ctx.full.ravel()))
    if out_npz:
        np.savez(out_npz, idx=op.idx, x=x, energy_eh=rec["energy_eh"], fcidump_sha256=ctx.teacher.fcidump_sha256,
                 U=ctx.teacher.U, norb=ctx.teacher.norb, nelec=np.array(ctx.teacher.nelec))
        rec["vector"] = os.path.abspath(out_npz)
        rec["vector_sha256"] = sha256_file(out_npz)
    return rec


def gate(rec, residual_tol=1e-7, s2_tol=1e-5):
    """Helios Stage 1 tolerances on a solved state (replay is checked separately)."""
    checks = dict(physical_residual=rec["physical_residual_eh"] < residual_tol, singlet=abs(rec["s2"]) < s2_tol,
                  converged=bool(rec["solver"]["converged"]))
    return dict(checks=checks, passed=all(checks.values()), tolerances=dict(residual_eh=residual_tol, s2=s2_tol))


def write_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1)
    os.replace(tmp, path)
