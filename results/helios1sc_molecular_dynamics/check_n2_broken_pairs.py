"""Test the frozen N2 pulse with broken pairs and an enlarged frontier space."""
import itertools

import numpy as np
from scipy.linalg import expm
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import expm_multiply

from quote import ROOT, OUT, read, write
from n2_core_logical_422_qpe import read_fcidump_numpy, build_n2_4q_core


def apply_ops(det, ops):
    sign = 1
    for site, create in ops:
        occupied = bool(det & (1 << site))
        if create == occupied:
            return None, 0
        if (det & ((1 << site)-1)).bit_count() % 2:
            sign *= -1
        det ^= 1 << site
    return det, sign


def full_model(path, orbitals):
    _, nelec, ecore, one, two, _ = read_fcidump_numpy(path)
    frozen = [i for i in range(nelec//2) if i not in orbitals]
    scalar = ecore + sum(2*one[i,i] for i in frozen)
    scalar += sum(2*two[i,i,j,j]-two[i,j,j,i] for i in frozen for j in frozen)
    h = one + sum(2*two[:,:,i,i]-two[:,i,i,:] for i in frozen)
    h = h[np.ix_(orbitals, orbitals)]
    g = two[np.ix_(orbitals,orbitals,orbitals,orbitals)]
    n = len(orbitals)
    n_spin = nelec//2 - len(frozen)
    masks = [sum(1<<q for q in occ) for occ in itertools.combinations(range(n),n_spin)]
    dets = [a | (b<<n) for a in masks for b in masks]
    index = {d:i for i,d in enumerate(dets)}
    matrix = np.eye(len(dets))*scalar
    for col,d in enumerate(dets):
        for p,q in itertools.product(range(n),repeat=2):
            for spin in [0,n]:
                dest, sign = apply_ops(d, [(q+spin,False),(p+spin,True)])
                if sign:
                    matrix[index[dest],col] += sign*h[p,q]
            for r,s in itertools.product(range(n),repeat=2):
                if abs(g[p,q,r,s]) < 1e-14:
                    continue
                for spin,other in itertools.product([0,n],repeat=2):
                    dest, sign = apply_ops(d, [(q+spin,False),(s+other,False),(r+other,True),(p+spin,True)])
                    if sign:
                        matrix[index[dest],col] += 0.5*sign*g[p,q,r,s]
    assert np.max(abs(matrix-matrix.T)) < 1e-11
    return matrix, dets


def main():
    result = {}
    expanded = {}
    for geom, receipt, prefix in [("1-10","n2_equilibrium_sc.json","n2_pair_1p10"),
                                  ("2-00","n2_sc.json","n2_2p00")]:
        entries = read(OUT/receipt)
        design = entries[prefix+"_2_pos"]["design"]
        path = ROOT / f"benchmarks/hamiltonians/qat_n2_ccpvdz/n2_{geom}_14e_28o.fcidump"
        order = design["orbital_order"]
        h, dets = full_model(path, order)
        # Release the nearest frozen occupied and the first omitted virtual in the pinned ordering.
        extra = [4,9]
        h6, dets6 = full_model(path, order+extra)
        index6 = {d:i for i,d in enumerate(dets6)}
        embed = [index6[((d%16)|16) | (((d>>4)|16)<<6)] for d in dets]
        assert np.max(abs(h6[np.ix_(embed,embed)]-h)) < 1e-10
        ant6 = np.array([((d%64 & 10).bit_count()+((d>>6) & 10).bit_count())/2 for d in dets6])
        prop6 = csr_matrix(h6 - h6[0,0]*np.eye(len(h6)))
        paired = [j for j,d in enumerate(dets) if d>>4==d%16]
        logical = [int(f"{dets[j]%16:04b}"[::-1],2) for j in paired]
        core = build_n2_4q_core(order,10,path)["H4"]
        assert np.max(abs(h[np.ix_(paired,paired)]-core[np.ix_(logical,logical)])) < 1e-11
        # Antibonding electron count / 2 extends the pair-count observable outside the paired space.
        anti = np.array([(d & 0b10101010).bit_count()/2 for d in dets])
        bonding = 2 - anti
        theta = design["theta"]
        psi = np.zeros(36)
        for p,q in itertools.product([0,1],[2,3]):
            a = (1<<p) | (1<<q)
            psi[dets.index(a | (a<<4))] = (np.sin(theta) if p==1 else np.cos(theta)) * (
                np.sin(theta) if q==3 else np.cos(theta))
        assert abs(psi@psi-1) < 1e-12
        for step in [2,4]:
            values, broken, wider = [], [], []
            for arm in ["neg","pos"]:
                d = entries[f"{prefix}_{step}_{arm}"]["design"]
                initial = psi * np.exp(1j*d["phase_radians"]*bonding)
                limited = expm(-1j*d["time_au"]*h[np.ix_(paired,paired)]) @ initial[paired]
                assert abs(abs(limited)**2 @ anti[paired] - d["exact_antibonding_pairs"]) < 1e-9
                evolved = expm(-1j*d["time_au"]*h) @ initial
                values.append(float(abs(evolved)**2 @ anti))
                broken.append(float(1-np.sum(abs(evolved[paired])**2)))
                initial6 = np.zeros(len(h6),dtype=complex)
                initial6[embed] = initial
                state6 = expm_multiply(-1j*d["time_au"]*prop6, initial6)
                assert abs(np.sum(abs(state6)**2)-1) < 1e-10
                wider.append(float(abs(state6)**2 @ ant6))
            result[f"{geom}_{step}"] = dict(full_response=values[0]-values[1], populations=values,
                                             broken_pair_probability=broken)
            expanded[f"{geom}_{step}"] = dict(active_orbitals=order+extra, nelec=[3,3],
                determinants=len(dets6), response=wider[0]-wider[1], populations=wider)
    write(OUT/"helios2e"/"n2_full_four_orbital_check.json",result)
    write(OUT/"helios2e"/"n2_six_orbital_check.json",expanded)
    print(expanded)


if __name__ == "__main__":
    main()
