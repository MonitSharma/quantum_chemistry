from __future__ import annotations
import hashlib
import numpy as np
from ipie.hamiltonians.generic import GenericRealChol
from ipie.systems.generic import Generic as IpieSystem

HAMILTONIAN_SHA256 = "60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba"

def sha256_file(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for b in iter(lambda:f.read(1<<20),b""): h.update(b)
    return h.hexdigest()

def factorize_pyscf_eri(eri, tolerance=1e-11):
    """Factor ERI in the (i,k)|(j,l) convention consumed by ipie GenericRealChol."""
    eri=np.asarray(eri,dtype=np.float64)
    n=eri.shape[0]
    pair=eri.reshape(n*n,n*n)
    pair=(pair+pair.T)*0.5
    vals, vecs=np.linalg.eigh(pair)
    if vals.min() < -max(1e-10,abs(vals.max())*1e-10):
        raise ValueError(f"ERI pair matrix is not positive semidefinite: min eigenvalue {vals.min():.3e}")
    keep=vals>tolerance
    chol=(vecs[:,keep]*np.sqrt(np.maximum(vals[keep],0))[None,:]).reshape(n,n,-1)
    recon=np.einsum("ikp,jlp->ikjl",chol,chol,optimize=True)
    target=eri
    delta=recon-target
    return chol.reshape(n*n,-1), {"tolerance_eigenvalue":float(tolerance),"nchol":int(keep.sum()),
      "min_pair_eigenvalue":float(vals.min()),"max_pair_eigenvalue":float(vals.max()),
      "reconstruction_max_abs":float(np.max(np.abs(delta))),"reconstruction_frobenius":float(np.linalg.norm(delta)),
      "integral_frobenius":float(np.linalg.norm(target))}

def make_ipie_hamiltonian(problem, tolerance=1e-11):
    chol, info=factorize_pyscf_eri(problem.eri,tolerance)
    h1=np.stack((problem.h1e,problem.h1e),axis=0).astype(np.float64,copy=False)
    ham=GenericRealChol(h1,chol,ecore=problem.ecore,verbose=False)
    system=IpieSystem(problem.nelec,verbose=False)
    return system,ham,chol,info
