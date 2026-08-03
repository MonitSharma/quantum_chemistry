import numpy as np
from pyscf import fci
from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix

def _random_chem_eri(n, seed):
    rng=np.random.default_rng(seed); raw=rng.normal(size=(n,n,n,n))
    eri=np.zeros_like(raw)
    for p in range(n):
      for q in range(n):
       for r in range(n):
        for s in range(n):
         eri[p,q,r,s]=sum(raw[a,b,c,d] for a,b,c,d in ((p,q,r,s),(q,p,r,s),(p,q,s,r),(q,p,s,r),(r,s,p,q),(s,r,p,q),(r,s,q,p),(s,r,q,p)))/8
    return eri

def _compare_full_space(nelec, seed):
    n=4; rng=np.random.default_rng(seed); h=rng.normal(size=(n,n)); h=(h+h.T)/2; eri=_random_chem_eri(n,seed+10); ecore=.37
    sa=fci.cistring.gen_strings4orblist(range(n),nelec[0]); sb=fci.cistring.gen_strings4orblist(range(n),nelec[1]);
    dets=[Determinant(int(a),int(b)) for a in sa for b in sb]
    custom=build_hamiltonian_matrix(dets,n,h,eri,ecore)
    addr, ref=fci.direct_spin1.pspace(h,eri,n,nelec,np=len(dets)); ref=ref+np.eye(len(dets))*ecore
    assert np.max(np.abs(custom-ref)) < 1e-10
    assert np.allclose(custom,custom.T,atol=1e-12)

def test_random_closed_shell_oracle(): _compare_full_space((2,2), 1)
def test_random_open_shell_oracle(): _compare_full_space((2,1), 2)

def test_disconnected_determinants_have_zero_coupling():
    n=6; h=np.diag(np.arange(n,dtype=float)); eri=np.zeros((n,n,n,n));
    d0=Determinant.from_occ_list([0,1,2],[0,1,2]); d3=Determinant.from_occ_list([3,4,5],[3,4,5])
    assert build_hamiltonian_matrix([d0,d3],n,h,eri,0.)[0,1] == 0.
