"""Deployable Arm A core: spatial patterns from a cheap low-M SU(2) DMRG (block2) of the FCIDUMP.

Only the Hamiltonian is used (canonical FCIDUMP orbitals; no teacher). The MPS configurations are taken
with ``get_csf_coefficients`` above a cutoff. Each one is reduced to its spatial pattern (empty,
singly or doubly occupied per orbital), and patterns are ranked by summed CSF weight. They are kept
until the configuration-complete dimension reaches ``--core-dim``. Signs and the CSF spin-coupling
labels are discarded on purpose: spin completion and the Arm A eigensolve rebuild the state, so block2
sign and spin-ordering conventions cannot leak into the core.

Writes <out>/dmrg_core_M<M>.npz (alpha, beta strings in canonical orbitals, one Ms = 0 representative per
pattern; complete before use) and a JSON record with the DMRG energy and timing.

  python scripts/phase0/dmrg_core.py <fcidump> --bond-dims 50,100,200 --core-dim 205491 --out <dir>
"""
import argparse
import json
import os
import shutil
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
import numpy as np  # noqa: E402

from chemistry.spinsafe import completion  # noqa: E402
from chemistry.teacher.basis import basis_identity, provenance
from chemistry.teacher.package import sha256_file  # noqa: E402


def run_dmrg(fcidump, M, scratch, threads, sweeps, reorder, seed):
    from pyblock2.driver.core import DMRGDriver, SymmetryTypes
    import block2
    block2.Random.rand_seed(seed)
    np.random.seed(seed)
    driver = DMRGDriver(scratch=scratch, symm_type=SymmetryTypes.SU2, n_threads=threads, stack_mem=int(8e9))
    driver.read_fcidump(filename=fcidump, pg="c1", iprint=0)
    n = int(driver.n_sites)
    h1e = np.asarray(driver.h1e)
    g2e = driver.unpack_g2e(driver.g2e, n_sites=n)
    order = list(range(n))
    if reorder != "none":
        order = [int(i) for i in driver.orbital_reordering(h1e, g2e, method=reorder)]
        h1e = h1e[np.ix_(order, order)]
        g2e = g2e[np.ix_(order, order, order, order)]
    driver.initialize_system(n_sites=n, n_elec=int(driver.n_elec), spin=int(driver.spin))
    mpo = driver.get_qc_mpo(h1e=h1e, g2e=g2e, ecore=float(driver.ecore), unpack_g2e=False, iprint=0)
    ket = driver.get_random_mps(tag=f"KET{M}", bond_dim=M, nroots=1)
    nsw = sweeps
    bdims = [M] * nsw
    noises = [1e-4] * (nsw // 2) + [1e-5] * (nsw // 4) + [0.0] * (nsw - nsw // 2 - nsw // 4)
    thrds = [1e-6] * (nsw // 2) + [1e-8] * (nsw - nsw // 2)
    energy = float(driver.dmrg(mpo, ket, n_sweeps=nsw, bond_dims=bdims, noises=noises, thrds=thrds, iprint=0))
    return driver, ket, energy, order, n, int(driver.n_elec)


def patterns_from_csfs(confs, weights, order, n):
    """Spatial pattern per configuration in *orbital* order: (doubly occupied bits, open bits)."""
    if not 1 <= n <= 31:
        raise ValueError("legacy DMRG core packing supports at most 31 spatial orbitals")
    confs = np.asarray(confs, np.int64)
    bits = np.int64(1) << np.asarray(order, np.int64)  # site k is orbital order[k]
    dbl = ((confs == 3) * bits).sum(1)
    opn = (((confs == 1) | (confs == 2)) * bits).sum(1)
    key = (dbl << 32) | opn
    uniq, inv = np.unique(key, return_inverse=True)
    w = np.bincount(inv, weights=weights)
    return uniq >> 32, uniq & 0xFFFFFFFF, w


def representatives(d, o):
    """One Ms = 0 determinant per pattern: the lower half of the open orbitals alpha, the rest beta."""
    alpha, beta = [], []
    for dd, oo in zip(d.tolist(), o.tolist()):
        opens = [p for p in range(64) if (oo >> p) & 1]
        half = len(opens) // 2
        a = dd | sum(1 << p for p in opens[:half])
        b = dd | sum(1 << p for p in opens[half:])
        alpha.append(a)
        beta.append(b)
    return np.array(alpha, np.int64), np.array(beta, np.int64)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fcidump")
    ap.add_argument("--bond-dims", default="50,100,200")
    ap.add_argument("--core-dim", type=int, default=205491, help="completed dimension to stop adding patterns")
    ap.add_argument("--cutoff", type=float, default=1e-4, help="get_csf_coefficients amplitude cutoff")
    ap.add_argument("--max-csf", type=int, default=2_000_000)
    ap.add_argument("--sweeps", type=int, default=16)
    ap.add_argument("--reorder", default="fiedler", choices=["none", "fiedler", "gaopt"])
    ap.add_argument("--threads", type=int, default=18)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    for M in (int(x) for x in a.bond_dims.split(",")):
        t0 = time.time()
        scratch = os.path.join(a.out, f"scratch_M{M}")
        driver, ket, energy, order, n, ne = run_dmrg(a.fcidump, M, scratch, a.threads, a.sweeps, a.reorder, a.seed)
        t1 = time.time()
        confs, coefs = driver.get_csf_coefficients(ket, cutoff=a.cutoff, max_print=a.max_csf, iprint=0)
        coefs = np.asarray(coefs)
        t2 = time.time()
        d, o, w = patterns_from_csfs(confs, coefs ** 2, order, n)
        nel = 2 * completion.popcount(d) + completion.popcount(o)
        if np.any(nel != ne):
            raise SystemExit("CSF occupation decoding gives the wrong electron count; check block2 encoding")
        rank = np.argsort(-w, kind="stable")
        k = completion.popcount(o[rank])
        from math import comb
        table = np.array([comb(j, j // 2) for j in range(n + 1)], np.int64)
        sizes = table[k]
        keep = rank[: max(1, int(np.searchsorted(np.cumsum(sizes), a.core_dim, side="right")))]
        alpha, beta = representatives(d[keep], o[keep])
        A, B = completion.full_strings(n, (ne // 2, ne // 2))
        m = completion.mask_from_determinants(alpha, beta, A, B)
        cm, stats = completion.complete_mask(m, A, B)
        npz = os.path.join(a.out, f"dmrg_core_M{M}.npz")
        prov = provenance("su2-dmrg-core", sha256_file(a.fcidump), a.seed)
        bid = basis_identity(sha256_file(a.fcidump), np.eye(n), n, (ne // 2, ne // 2))
        np.savez(npz, basis_identity_json=json.dumps(bid), provenance_json=json.dumps(prov), alpha=alpha, beta=beta, pattern_weight=w[keep], fcidump_sha256=sha256_file(a.fcidump))
        rec = dict(seed=a.seed, provenance=prov, basis_identity=bid, bond_dim=M, sweeps=a.sweeps, reorder=a.reorder, site_to_orbital=order, dmrg_energy_eh=energy,
                   csf_cutoff=a.cutoff, n_csf=int(len(coefs)), csf_weight=float(np.sum(coefs ** 2)),
                   n_patterns_found=int(len(w)), n_patterns_kept=int(len(keep)), kept_csf_weight=float(w[keep].sum()),
                   completed_dimension=int(cm.sum()), completion=stats, core=os.path.abspath(npz),
                   core_sha256=sha256_file(npz), fcidump=os.path.abspath(a.fcidump), fcidump_sha256=sha256_file(a.fcidump),
                   lane="deployable", dmrg_wall_s=t1 - t0, extract_wall_s=t2 - t1, wall_s=time.time() - t0)
        with open(os.path.join(a.out, f"dmrg_core_M{M}.json"), "w") as f:
            json.dump(rec, f, indent=1)
        print(time.strftime("%H:%M:%S"), f"M={M} E_DMRG={energy:.10f} csf={len(coefs)} patterns kept {len(keep)}"
              f"/{len(w)} completed {int(cm.sum())} weight {w[keep].sum():.6f} ({time.time() - t0:.0f}s)", flush=True)
        shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    main()
