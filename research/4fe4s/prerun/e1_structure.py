"""E1: Hamiltonian audit, RHF, Edmiston-Ruedenberg localization and orbital classes.

Only the active-space integrals are available (no geometry or AO basis), so
localization uses the ER criterion, which needs nothing but (pq|rs). Localized
orbitals are classified by self-repulsion and grouped into metal sites by their
mutual Coulomb interaction. Output: results/e1_structure.json and
results/localized_basis.npz (columns of U are localized orbitals in the
FCIDUMP basis).
"""
import time

import numpy as np
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import squareform

from common import (NELEC, NORB, RESULTS, attach_hamiltonian, environment, fake_mol,
                    load_hamiltonian, write_json)


def er_localize(eri, max_sweeps=200, tol=1e-10, seed=7):
    """Jacobi-sweep Edmiston-Ruedenberg localization: maximize sum_i (ii|ii)."""
    n = eri.shape[0]
    g = eri.copy()
    u = np.eye(n)
    rng = np.random.default_rng(seed)
    history = []
    for sweep in range(max_sweeps):
        pairs = [(i, j) for i in range(n) for j in range(i + 1, n)]
        rng.shuffle(pairs)
        gain = 0.0
        for i, j in pairs:
            idx = [i, j]
            sub = g[np.ix_(idx, idx, idx, idx)]

            def f(t):
                r = np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]])
                s = np.einsum("pqrs,pa,qa,ra,sa->a", sub, r, r, r, r)
                return s.sum()

            f0, f8, f4 = f(0.0), f(np.pi / 8), f(np.pi / 4)
            c = 0.5 * (f0 + f4)
            a, b = f0 - c, f8 - c
            theta = 0.25 * np.arctan2(b, a)
            delta = c + np.hypot(a, b) - f0
            if delta < 1e-14:
                continue
            gain += delta
            r = np.array([[np.cos(theta), -np.sin(theta)], [np.sin(theta), np.cos(theta)]])
            for ax in range(4):
                g = np.moveaxis(g, ax, 0)
                g[idx] = np.tensordot(r.T, g[idx], axes=1)
                g = np.moveaxis(g, 0, ax)
            u[:, idx] = u[:, idx] @ r
        obj = float(np.einsum("iiii->", g))
        history.append(obj)
        if gain < tol:
            break
    return u, g, history


def main():
    t0 = time.time()
    h1, eri, ecore, prov = load_hamiltonian()
    out = {"experiment": "E1 structure", "provenance": prov, "environment": environment()}

    # Integral audit
    sym_err = max(np.abs(eri - eri.transpose(1, 0, 2, 3)).max(),
                  np.abs(eri - eri.transpose(2, 3, 0, 1)).max())
    out["audit"] = {
        "h1_symmetric_maxdev": float(np.abs(h1 - h1.T).max()),
        "eri_8fold_maxdev": float(sym_err),
        "h1_diag": np.diag(h1).round(6),
        "J_diag": np.einsum("iiii->i", eri).round(6),
        "n_eri_abs_gt_1e-8": int((np.abs(eri) > 1e-8).sum()),
        "n_eri_total": int(eri.size),
    }

    # RHF and high-spin ROHF in the active space
    from pyscf import scf

    mol = fake_mol()
    rhf = attach_hamiltonian(scf.RHF(mol), h1, eri, ecore)
    rhf.conv_tol = 1e-10
    rhf.max_cycle = 300
    dm0 = np.diag([2.0] * (NELEC // 2) + [0.0] * (NORB - NELEC // 2))
    e_rhf = rhf.kernel(dm0)
    if not rhf.converged:
        rhf = rhf.newton()
        e_rhf = rhf.kernel(rhf.make_rdm1())
    fock = rhf.get_fock()
    off = fock - np.diag(np.diag(fock))
    out["rhf"] = {
        "energy": float(e_rhf), "converged": bool(rhf.converged),
        "mo_energy": rhf.mo_energy.round(6),
        "homo_lumo_gap_eh": float(rhf.mo_energy[NELEC // 2] - rhf.mo_energy[NELEC // 2 - 1]),
        "fcidump_basis_is_canonical_rhf_maxoffdiag_fock": float(np.abs(off).max()),
        "fcidump_basis_rhf_occupations": np.diag(rhf.make_rdm1()).round(4),
    }

    # ER localization over the full active space (energy invariant for full CAS)
    t1 = time.time()
    u, g_loc, hist = er_localize(eri)
    jloc = np.einsum("iiii->i", g_loc)
    order = np.argsort(-jloc)
    u, g_loc, jloc = u[:, order], g_loc[np.ix_(order, order, order, order)], jloc[order]
    occ_loc = np.diag(u.T @ rhf.make_rdm1() @ u)
    jmat = np.einsum("iijj->ij", g_loc)
    kmat = np.einsum("ijji->ij", g_loc)
    out["er_localization"] = {
        "sweeps": len(hist), "objective_start": float(np.einsum("iiii->", eri)),
        "objective_end": hist[-1], "seconds": round(time.time() - t1, 1),
        "J_self_sorted": jloc.round(5), "rhf_occupation_in_localized_basis": occ_loc.round(4),
    }

    # Classify by self-repulsion gap, then cluster the compact (metal-d-like) set
    gaps = np.diff(jloc)
    split = int(np.argmin(gaps)) + 1  # largest drop in sorted J_ii
    compact = list(range(split))
    diffuse = list(range(split, NORB))
    sites = {}
    if len(compact) >= 4:
        sub = jmat[np.ix_(compact, compact)]
        dist = sub.max() - sub
        np.fill_diagonal(dist, 0.0)
        z = linkage(squareform(dist, checks=False), method="average")
        labels = fcluster(z, t=4, criterion="maxclust")
        for lab in sorted(set(labels)):
            sites[f"site_{lab}"] = [compact[k] for k in np.where(labels == lab)[0]]
    # Mean Coulomb within / between sites
    site_lists = list(sites.values())
    within = [jmat[np.ix_(s, s)][~np.eye(len(s), dtype=bool)].mean() for s in site_lists if len(s) > 1]
    between = [jmat[np.ix_(a, b)].mean() for i, a in enumerate(site_lists) for b in site_lists[i + 1:]]
    # Ligand orbital attachment: which site each diffuse orbital is closest to
    lig_attach = {}
    for p in diffuse:
        scores = [float(jmat[p, s].mean()) for s in site_lists]
        lig_attach[int(p)] = {"site_coulomb": np.round(scores, 4), "occupation": round(float(occ_loc[p]), 4)}
    out["classification"] = {
        "split_index": split, "largest_J_gap_eh": float(-gaps[split - 1]),
        "n_compact": len(compact), "n_diffuse": len(diffuse),
        "compact_mean_J": float(jloc[compact].mean()), "diffuse_mean_J": float(jloc[diffuse].mean()),
        "compact_rhf_electrons": float(occ_loc[compact].sum()),
        "diffuse_rhf_electrons": float(occ_loc[diffuse].sum()),
        "sites": sites, "site_sizes": [len(s) for s in site_lists],
        "mean_J_within_site": np.round(within, 4), "mean_J_between_sites": np.round(between, 4),
        "max_abs_exchange_between_sites": float(max(
            np.abs(kmat[np.ix_(a, b)]).max() for i, a in enumerate(site_lists) for b in site_lists[i + 1:])),
        "diffuse_orbitals": lig_attach,
    }

    np.savez(RESULTS / "localized_basis.npz", u=u, J_self=jloc, occ_rhf=occ_loc,
             compact=np.array(compact), diffuse=np.array(diffuse),
             site_labels=np.array([next((k for k, s in enumerate(site_lists) if p in s), -1)
                                   for p in range(NORB)]))
    out["seconds_total"] = round(time.time() - t0, 1)
    print(write_json("e1_structure.json", out))
    print("RHF", e_rhf, "| ER sweeps", len(hist), "| split", split, "| sites", [len(s) for s in site_lists])
    print("J_self", jloc.round(3))
    print("occ", occ_loc.round(2))


if __name__ == "__main__":
    RESULTS.mkdir(exist_ok=True)
    main()
