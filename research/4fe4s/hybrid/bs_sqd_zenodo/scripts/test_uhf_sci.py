import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
from pyscf import ao2mo
from pyscf.fci import direct_uhf, cistring
from uhf_sci import UHFHam
rng=np.random.default_rng(1)
n,ne=6,(3,2)
def sym4(x):
    x=x+x.transpose(1,0,2,3); x=x+x.transpose(0,1,3,2); return x
h1=rng.normal(size=(n,n)); h1=h1+h1.T
A=rng.normal(size=(n,n,n,n))*0.1; eri=sym4(A); eri=eri+eri.transpose(2,3,0,1)
Ua=np.linalg.qr(rng.normal(size=(n,n)))[0]; Ub=np.linalg.qr(rng.normal(size=(n,n)))[0]
from uhf_sci import from_rhf_integrals
H=from_rhf_integrals(h1,eri,Ua,Ub,n,ne)
eris=(H.eaa,H.eab,H.ebb)
efci,_=direct_uhf.kernel((H.h1a,H.h1b),eris,n,ne,tol=1e-12)
sa=cistring.make_strings(range(n),ne[0]); sb=cistring.make_strings(range(n),ne[1])
e,c,_,r=H.solve((sa,sb),tol=1e-12)
print('full space', efci, e, abs(efci-e))
# full H matrix
na,nb=len(sa),len(sb); N=na*nb
h2=direct_uhf.absorb_h1e((H.h1a,H.h1b),eris,n,ne,.5)
Hm=np.array([direct_uhf.contract_2e(h2,np.eye(N)[i].reshape(na,nb),n,ne).ravel() for i in range(N)])
print('herm', abs(Hm-Hm.T).max())
# subspace
ia=rng.choice(na,12,replace=False); ib=rng.choice(nb,9,replace=False)
idx=(ia[:,None]*nb+ib[None,:]).ravel()
eref=np.linalg.eigvalsh(Hm[np.ix_(idx,idx)])[0]
e2,_,_,_=H.solve((sa[ia],sb[ib]),tol=1e-12)
print('subspace', eref, e2, abs(eref-e2))
hd=H.hdiag((np.sort(sa[ia]),np.sort(sb[ib])))
o=np.argsort(sa[ia]); p=np.argsort(sb[ib])
idx2=(ia[o][:,None]*nb+ib[p][None,:]).ravel()
print('hdiag', abs(hd-np.diag(Hm)[idx2]).max())
