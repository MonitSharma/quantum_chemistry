"""LUCJ ansatz construction + CCSD seeding (ffsim), with S/D1/D2 screening.

Builds the local unitary cluster Jastrow (LUCJ) ansatz for an active space,
seeded from CCSD t2 amplitudes, in three correlation-screened variants:

  S  (sparse)         : nearest-orbital same-spin + on-site opposite-spin pairs
  D1 (screened dense) : pairs ranked above a threshold by |diagonal-Coulomb| coupling
  D2 (expanded dense)  : the next tier of pairs

The `interaction_pairs=(pairs_aa, pairs_ab)` argument of ffsim's
`UCJOpSpinBalanced.from_t_amplitudes` *is* the screening mechanism — we pass the
selected same-spin / opposite-spin orbital pairs. Everything here is classical
(polynomial cost on the active space) — no qubit simulation. The resulting
operator (orbital rotations + diagonal-Coulomb `RZZ` layers) is what the Guppy
emitter turns into a Helios HUGR circuit.
"""
from __future__ import annotations
import numpy as np
import ffsim


# ---------- 1. active space + CCSD seed ----------

def molecular_data_from_molecule(atom, basis="sto-3g", spin=0, active_space=None):
    from pyscf import gto, scf
    mol = gto.M(atom=atom, basis=basis, spin=spin, symmetry=False, verbose=0)
    mf = scf.RHF(mol).run()
    return ffsim.MolecularData.from_scf(mf, active_space=active_space)


def molecular_data_from_fcidump(path, active_space=None):
    """Build ffsim MolecularData from a tracker FCIDUMP (e.g. 4Fe-4S)."""
    from pyscf.tools import fcidump
    mf = fcidump.to_scf(path, molpro_orbsym=False)
    mf.run()
    return ffsim.MolecularData.from_scf(mf, active_space=active_space)


def ccsd_amplitudes(mol_data):
    """Run CCSD on the active space; return (t1, t2). Must request storage."""
    mol_data.run_ccsd(store_t1=True, store_t2=True)
    return mol_data.ccsd_t1, mol_data.ccsd_t2


# ---------- 2. pair screening (S / D1 / D2) ----------

def _coupling_importance(t1, t2, norb):
    """Per orbital-pair importance |J_ij| from a reference full LUCJ's diagonal
    Coulomb matrices (averaged over repetitions). Higher = more correlated pair."""
    ref = ffsim.UCJOpSpinBalanced.from_t_amplitudes(t2, t1=t1, n_reps=1)
    J = np.abs(np.asarray(ref.diag_coulomb_mats)).mean(axis=0)  # (n_mats?, norb, norb)-> (norb,norb)
    J = J.reshape(-1, norb, norb).mean(axis=0) if J.ndim == 3 else J
    np.fill_diagonal(J, 0.0)
    return J


def screen_pairs(t1, t2, norb, variant="D1", frac=None, mi=None):
    """Return (pairs_aa, pairs_ab) for the requested variant.

    variant: 'S' sparse | 'D1' screened dense | 'D2' expanded dense.
    Same-spin (aa=bb) and opposite-spin (ab) pair lists of (i,j), i<j (ab also
    includes on-site (i,i)).

    `mi`: optional norb x norb correlation matrix (DMRG density-density covariance
    from chemistry/screening/dmrg_mutual_info.py). If given, pairs are ranked by the
    *physical* DMRG correlation (Fe-Fe/Fe-S/opposite-spin) rather than the bare
    diagonal-Coulomb |J| from CCSD t2 — the recommended screening for D1/D2.
    """
    if variant == "S":
        # topology-conscious baseline: nearest-orbital same-spin chain + on-site ab
        aa = [(i, i + 1) for i in range(norb - 1)]
        ab = [(i, i) for i in range(norb)]
        return aa, ab

    M = np.abs(np.asarray(mi)) if mi is not None else _coupling_importance(t1, t2, norb)
    iu = np.triu_indices(norb, k=1)
    scores = M[iu]
    order = np.argsort(scores)[::-1]
    npairs_all = len(order)
    if frac is None:
        frac = 0.30 if variant == "D1" else 0.60   # D2 = next tier
    k = max(1, int(round(frac * npairs_all)))
    keep = order[:k]
    aa = [(int(iu[0][t]), int(iu[1][t])) for t in keep]
    # opposite-spin: on-site + the strongest cross pairs (fewer, they're expensive)
    kab = max(1, k // 2)
    ab = [(i, i) for i in range(norb)] + [
        (int(iu[0][t]), int(iu[1][t])) for t in order[:kab]]
    return aa, ab


def spanning_pairs(t1, t2, norb, mi=None):
    """Return a maximum-weight spanning interaction graph.

    The same-spin pairs form a maximum spanning tree, so every orbital is
    connected using only ``norb - 1`` edges.  Opposite-spin interactions retain
    the on-site pairs plus those same tree edges.  This is a real sparse,
    system-spanning architecture rather than an alias for D1.
    """
    matrix = (
        np.abs(np.asarray(mi))
        if mi is not None
        else _coupling_importance(t1, t2, norb)
    )
    edges = sorted(
        (
            (float(matrix[i, j]), i, j)
            for i in range(norb)
            for j in range(i + 1, norb)
        ),
        reverse=True,
    )
    parent = list(range(norb))

    def find(node):
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    tree = []
    for _, left, right in edges:
        root_left, root_right = find(left), find(right)
        if root_left == root_right:
            continue
        parent[root_right] = root_left
        tree.append((left, right))
        if len(tree) == norb - 1:
            break
    if norb > 1 and len(tree) != norb - 1:
        raise RuntimeError("Could not construct a spanning interaction graph")
    return tree, [(i, i) for i in range(norb)] + tree


# ---------- 3. build the LUCJ operator ----------

def build_lucj(
    t1,
    t2,
    norb,
    n_reps=1,
    variant="D1",
    interaction_pairs=None,
    mi=None,
    *,
    optimize=False,
    optimize_options=None,
):
    if interaction_pairs is None:
        interaction_pairs = screen_pairs(t1, t2, norb, variant=variant, mi=mi)
    op = ffsim.UCJOpSpinBalanced.from_t_amplitudes(
        t2,
        t1=t1,
        n_reps=n_reps,
        interaction_pairs=interaction_pairs,
        optimize=optimize,
        options=optimize_options,
    )
    return op, interaction_pairs


# ---------- 4. classical validation (small systems only) ----------

def validate(mol_data, op, label=""):
    """Apply the LUCJ to the HF state, return energy + particle-number check.
    Only feasible for small active spaces (this is a real statevector)."""
    norb = mol_data.norb
    nelec = mol_data.nelec
    ham = mol_data.hamiltonian
    vec = ffsim.hartree_fock_state(norb, nelec)
    vec = ffsim.apply_unitary(vec, op, norb=norb, nelec=nelec)
    linop = ffsim.linear_operator(ham, norb=norb, nelec=nelec)
    energy = float(np.real(np.vdot(vec, linop @ vec)))
    # particle number is conserved by construction (ffsim works in the (na,nb) sector)
    return {
        "label": label, "norb": norb, "nelec": tuple(nelec),
        "n_reps": op.n_reps, "n_params": int(len(op.to_parameters())),
        "E_LUCJ": energy,
    }


if __name__ == "__main__":
    # smoke: H2O / STO-3G (full valence) — textbook CCSD, clean HF>CCSD~FCI ordering.
    # CCSD-seeded LUCJ should sit below HF and approach FCI; denser variants no worse.
    md = molecular_data_from_molecule("O 0 0 0.117; H 0 0.757 -0.470; H 0 -0.757 -0.470",
                                      "sto-3g")
    t1, t2 = ccsd_amplitudes(md)
    md.run_fci()
    print(f"H2O STO-3G ({sum(md.nelec)}e,{md.norb}o)  HF={md.hf_energy:.6f}  "
          f"CCSD={md.ccsd_energy:.6f}  FCI={md.fci_energy:.6f}")
    for variant in ("S", "D1", "D2"):
        for L in (2, 4):
            op, pairs = build_lucj(t1, t2, md.norb, n_reps=L, variant=variant)
            r = validate(md, op, label=variant)
            naa, nab = len(pairs[0]), len(pairs[1])
            print(f"  {variant} L={L}: pairs(aa={naa},ab={nab}) n_params={r['n_params']:4d} "
                  f"E_LUCJ={r['E_LUCJ']:.6f}  corr_recovered="
                  f"{100*(r['E_LUCJ']-md.hf_energy)/(md.fci_energy-md.hf_energy):5.1f}%")
