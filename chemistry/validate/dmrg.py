"""Reusable block2 DMRG driver for FCIDUMP-based variational-problem instances.

All energies are variational upper bounds (largest-M sweep). We additionally
record per-sweep discarded weights so a discarded-weight -> 0 extrapolation can
be performed downstream. Nothing here fabricates or extrapolates a number that
was not computed by block2.
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field, asdict
from typing import Optional

import numpy as np


@dataclass
class DMRGResult:
    instance: str
    symm: str
    n_sites: int
    n_elec: int
    spin: int
    reorder: str
    bond_dims: list
    # per max-bond-dim: final variational energy and the discarded weight at
    # that bond dimension (largest-noise-free sweep).
    energies: dict = field(default_factory=dict)          # {M: energy}
    discarded_weights: dict = field(default_factory=dict)  # {M: dw}
    block_wall_s: dict = field(default_factory=dict)       # {M: wall seconds}
    final_energy: Optional[float] = None       # largest-M variational upper bound
    extrapolated_energy: Optional[float] = None
    extrapolation_error: Optional[float] = None
    wall_time_s: Optional[float] = None
    peak_ram_mb: Optional[float] = None
    hardware: str = "Apple M3 Pro, 36 GB"
    seed: Optional[int] = None
    n_threads: Optional[int] = None
    reorder_idx: Optional[list] = None
    notes: str = ""

    def to_json(self, path):
        with open(path, "w") as f:
            json.dump(asdict(self), f, indent=2)


def run_dmrg(
    fcidump_path: str,
    instance: str,
    bond_dims: list,
    *,
    symm: str = "SU2",
    reorder: str = "fiedler",
    n_threads: Optional[int] = None,
    scratch: str = "./scratch",
    seed: int = 1234,
    n_sweeps_per_M: int = 8,
    tol: float = 1e-9,
    iprint: int = 1,
    stack_mem_gb: float = 24.0,
    checkpoint_path: Optional[str] = None,
) -> DMRGResult:
    """Run a staged DMRG (increasing bond dimension) reading an FCIDUMP.

    bond_dims is the schedule of *max* bond dimensions, e.g. [250,500,1000,2000].
    Returns a DMRGResult with the variational energy at each stage and the
    discarded weight, enabling discarded-weight extrapolation.
    """
    from pyblock2.driver.core import DMRGDriver, SymmetryTypes

    if n_threads is None:
        n_threads = int(os.environ.get("OMP_NUM_THREADS", os.cpu_count() or 4))

    np.random.seed(seed)
    symm_type = SymmetryTypes.SU2 if symm.upper() == "SU2" else SymmetryTypes.SZ

    os.makedirs(scratch, exist_ok=True)
    t0 = time.time()

    driver = DMRGDriver(
        scratch=scratch,
        symm_type=symm_type,
        n_threads=n_threads,
        stack_mem=int(stack_mem_gb * 1e9),
    )
    driver.read_fcidump(filename=fcidump_path, pg="c1", iprint=iprint)

    n_sites = int(driver.n_sites)
    h1e = np.asarray(driver.h1e)
    g2e = driver.unpack_g2e(driver.g2e, n_sites=n_sites)  # -> full 4-index
    ecore = driver.ecore
    orb_sym = list(driver.orb_sym) if driver.orb_sym is not None else None

    reorder_used = reorder
    if reorder and reorder.lower() != "none":
        # Fiedler ordering from the integral connectivity graph, then permute
        # the integral arrays (orb_sym is trivial C1, so it is invariant).
        idx = np.asarray(driver.orbital_reordering(h1e, g2e, method=reorder.lower()))
        h1e = h1e[np.ix_(idx, idx)]
        g2e = g2e[np.ix_(idx, idx, idx, idx)]
        if orb_sym is not None:
            orb_sym = [orb_sym[i] for i in idx]
        res_reorder_idx = idx.tolist()
    else:
        res_reorder_idx = None

    driver.initialize_system(
        n_sites=n_sites,
        n_elec=driver.n_elec,
        spin=driver.spin,
        orb_sym=orb_sym,
    )

    mpo = driver.get_qc_mpo(
        h1e=h1e, g2e=g2e, ecore=ecore, unpack_g2e=False, iprint=iprint
    )

    res = DMRGResult(
        instance=instance,
        symm=symm.upper(),
        n_sites=int(driver.n_sites),
        n_elec=int(driver.n_elec),
        spin=int(driver.spin),
        reorder=reorder_used,
        bond_dims=list(bond_dims),
        seed=seed,
        n_threads=n_threads,
    )

    res.reorder_idx = res_reorder_idx
    ket = driver.get_random_mps(tag="KET", bond_dim=bond_dims[0], nroots=1)

    # Run each bond-dimension block as a SEPARATE dmrg() call (block2 reuses and
    # grows the same MPS across calls). This gives per-M wall timing, lets us
    # capture the true converged discarded weight per M, and — crucially — writes
    # a checkpoint after every block so a crash at the largest M never discards
    # the completed lower-M variational bounds. Davidson thresholds are graduated
    # (loose early, tight only at the final M); noise is on for early sweeps of a
    # block and off for the last two so the reported dw is the real truncation
    # error at that bond dimension.
    n = n_sweeps_per_M
    energy = None
    peak_ram = 0.0
    try:
        import psutil
        proc = psutil.Process()
    except Exception:
        proc = None

    for i, M in enumerate(bond_dims):
        is_last = i == len(bond_dims) - 1
        base_noise = 1e-4 if not is_last else 1e-5
        noises = [base_noise] * (n - 2) + [0.0, 0.0]
        thrds = ([1e-7] * (n - 2) + [tol, tol]) if is_last else [1e-6] * n
        tblk = time.time()
        energy = driver.dmrg(
            mpo, ket, n_sweeps=n,
            bond_dims=[M] * n, noises=noises, thrds=thrds,
            iprint=iprint, tol=tol,
        )
        blk_wall = time.time() - tblk

        # per-M energy + discarded weight from this block's sweep history
        try:
            bdims, dws, ens = driver.get_dmrg_results()
            dws = np.asarray(dws, dtype=float).ravel()
            ens = np.asarray(ens, dtype=float)
            ens = ens[:, 0] if ens.ndim > 1 else ens.ravel()
            res.energies[int(M)] = float(ens[-1])
            res.discarded_weights[int(M)] = float(dws[-1])
        except Exception as e:  # pragma: no cover
            res.notes += f"[warn parse M={M}: {e}] "
            res.energies[int(M)] = float(energy)
        res.block_wall_s[int(M)] = round(blk_wall, 1)

        if proc is not None:
            peak_ram = max(peak_ram, proc.memory_info().rss / 1e6)
            res.peak_ram_mb = round(peak_ram, 1)

        res.final_energy = float(energy)
        res.wall_time_s = round(time.time() - t0, 1)
        if checkpoint_path is not None:
            res.notes = (res.notes + f"[checkpoint after M={M}]").strip()
            res.to_json(checkpoint_path)

    return res


def extrapolate_discarded_weight(discarded_weights: dict, energies: dict):
    """Linear E vs discarded-weight extrapolation to dw -> 0.

    Standard reverse-schedule extrapolation (Chan/Sharma). Uses only points with
    dw>0. Returns (E_inf, half_gap_uncertainty, fit) or (None, None, None) if
    fewer than 2 usable points. The uncertainty is the standard |E_inf - E_last|/5
    heuristic is NOT used here; instead we report the fit's extrapolation distance
    as a conservative error: |E_extrap - E_smallest_dw|.
    """
    # Only points in the CONVERGED / linear regime are valid for a discarded-
    # weight extrapolation. Under-converged low-M points (large dw, energy far
    # from the tail) make E linear-in-dw fail and give absurd extrapolations.
    # Rule: keep points whose discarded weight is within `dw_factor` of the
    # smallest dw (the converged tail), require >=2, and never let a kept point
    # sit more than `e_window` Ha above the best energy.
    dw_factor = 8.0
    e_window = 0.02  # Ha
    pts = [(discarded_weights[M], energies[M]) for M in sorted(set(discarded_weights) & set(energies))
           if discarded_weights[M] is not None and discarded_weights[M] > 0]
    if len(pts) < 2:
        return None, None, None
    dw_min = min(p[0] for p in pts)
    e_best = min(p[1] for p in pts)
    kept = [(dw, e) for dw, e in pts if dw <= dw_factor * dw_min and e <= e_best + e_window]
    if len(kept) < 2:
        # fall back to the two smallest-dw points (the most converged tail)
        kept = sorted(pts, key=lambda p: p[0])[:2]
    xs = np.asarray([k[0] for k in kept])
    ys = np.asarray([k[1] for k in kept])
    A = np.vstack([xs, np.ones_like(xs)]).T
    coef, *_ = np.linalg.lstsq(A, ys, rcond=None)
    slope, intercept = coef
    E_inf = float(intercept)
    # conservative uncertainty: distance from best variational point to extrap
    E_best = ys[np.argmin(xs)]
    err = abs(E_best - E_inf)
    return E_inf, err, {"slope": float(slope), "intercept": float(intercept),
                        "dw": xs.tolist(), "E": ys.tolist()}
