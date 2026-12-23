"""Reconstruct a real two-pair state from shallow hardware Z, X, and Y readouts.

Z fixes the six amplitudes' magnitudes. X and Y resolve their signs without
consulting the Hamiltonian. This is a variational, model-constrained hybrid
estimate; report the directly measured energy alongside it.
"""
import argparse
import itertools
import json

import numpy as np

from analyze_pathways_n2_followup import OUT, read_shots
from quote_tracks_bc_helios1sc import build_n2_4q_core, pauli_op


SECTOR=[s for s in range(16) if s.bit_count()==2]
PAIRS=list(itertools.combinations(range(4),2))
SIGNS=np.array([(1,)+s for s in itertools.product((1,-1),repeat=5)])
OPS=np.array([pauli_op("".join(b if i in pair else "I" for i in range(4)))[np.ix_(SECTOR,SECTOR)].real
              for b in "XY" for pair in PAIRS])


def fit(z_counts, xy):
    amplitudes=SIGNS*np.sqrt(z_counts/z_counts.sum())
    predicted=np.einsum("ai,kij,aj->ak",amplitudes,OPS,amplitudes,optimize=True)
    loss=np.mean((predicted-xy)**2,axis=1)
    best=np.argmin(loss)
    return amplitudes[best],predicted[best],int(best)


def correlations(arr):
    return np.array([1.-2.*((arr[:,i]^arr[:,j]).mean()) for i,j in PAIRS])


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("stage",choices=["emu","hw","prior"])
    args=cli.parse_args()
    n={"hw":4000,"emu":20,"prior":500}[args.stage]
    if args.stage=="prior":
        archive=OUT.parent/"hardware_bundle_a_helios1"
        paths=[next(archive.glob(f"tc_m0_phys_4q_{b}_helios1_raw*.tsv.gz")) for b in "ZXY"]
    else:
        paths=[OUT/f"n2_shallow_{b}_{args.stage}.tsv.gz" for b in "ZXY"]
    z,x,y=[read_shots(path,4,n) for path in paths]
    counts=np.bincount(z@np.array([8,4,2,1]),minlength=16)[SECTOR]
    rng=np.random.default_rng(14122026)
    ix,iy=rng.permutation(n),rng.permutation(n)
    train=np.r_[correlations(x[ix[:n//2]]),correlations(y[iy[:n//2]])]
    test=np.r_[correlations(x[ix[n//2:]]),correlations(y[iy[n//2:]])]
    _,pred,_=fit(counts,train)
    validation_rms=float(np.sqrt(np.mean((pred-test)**2)))
    all_xy=np.r_[correlations(x),correlations(y)]
    psi,pred,opt=fit(counts,all_xy)
    # Construct H only after freezing the fitted wavefunction.
    core=build_n2_4q_core([5,7,6,8],0b1010)
    h=core["H4"][np.ix_(SECTOR,SECTOR)].real
    energy=float(psi@h@psi)
    E,vec=np.linalg.eigh(h)
    assert energy>=E[0]-1e-11 and abs(float(psi@psi)-1)<1e-12
    boot=[]
    sign_counts=[]
    for _ in range(600):
        zc=rng.multinomial(int(counts.sum()),counts/counts.sum())
        cx=correlations(x[rng.integers(n,size=n)])
        cy=correlations(y[rng.integers(n,size=n)])
        v,_,s=fit(zc,np.r_[cx,cy])
        boot.append(float(v@h@v))
        sign_counts.append(s)
    diffs=(np.array(boot)-E[0])*1000
    out=dict(stage=args.stage,shots_per_basis=n,z_kept=int(counts.sum()),z_sector_counts=counts.tolist(),
        sector_strings=[format(i,"04b") for i in SECTOR],amplitudes=psi.tolist(),exact_reduced_energy_eh=float(E[0]),
        fitted_variational_energy_eh=energy,fitted_error_meh=(energy-E[0])*1000,
        overlap_squared=float(abs(psi@vec[:,0])**2),heldout_pair_correlation_rmse=validation_rms,
        same_sign_fraction_bootstrap=float(np.mean(np.array(sign_counts)==opt)),
        bootstrap_error_meh_percentiles_2p5_50_97p5=np.percentile(diffs,[2.5,50,97.5]).tolist(),
        supported_subspace_dimension=int(np.count_nonzero(counts)),
        supported_subspace_ritz_eh=float(np.linalg.eigvalsh(h[np.ix_(counts>0,counts>0)])[0]),
        bootstrap_interpretation="shot resampling conditional on model; omits hardware drift and model bias")
    (OUT/("n2_"+args.stage+"_reconstruction.json")).write_text(json.dumps(out,indent=2))
    print(json.dumps(out,indent=2))

if __name__=="__main__":
    main()
