import numpy as np, sys, time, json
from pyscf import gto, scf, ao2mo, symm
from pyblock2.driver.core import DMRGDriver, SymmetryTypes
R=float(sys.argv[1]); mode=sys.argv[2]  # mode: c1can | d2hcan | d2hno
Ms=[int(x) for x in sys.argv[3].split(',')]
mol=gto.M(atom=f'N 0 0 0; N 0 0 {R}',basis='cc-pvdz',symmetry='d2h' if mode!='c1can' else False,verbose=0)
mf=scf.RHF(mol).run(conv_tol=1e-12)
print('Enuc',mol.energy_nuc(),'E_RHF',mf.e_tot,flush=True)
C=mf.mo_coeff; n=C.shape[1]
orbsym=list(symm.label_orb_symm(mol,mol.irrep_id,mol.symm_orb,C)) if mode!='c1can' else [0]*n
h1=C.T@mf.get_hcore()@C; g2=ao2mo.restore(1,ao2mo.kernel(mol,C),n); ecore=mol.energy_nuc()
def run(h1,g2,orbsym,Ms,tag,nsweep=8):
    drv=DMRGDriver(scratch=f'./tmp_{tag}',symm_type=SymmetryTypes.SU2,n_threads=4,stack_mem=6*1024**3)
    drv.initialize_system(n_sites=n,n_elec=14,spin=0,orb_sym=orbsym)
    idx=drv.orbital_reordering(h1,g2)
    h1r=h1[np.ix_(idx,idx)]; g2r=g2[np.ix_(idx,idx,idx,idx)]; osr=[orbsym[i] for i in idx]
    drv.initialize_system(n_sites=n,n_elec=14,spin=0,orb_sym=osr)
    mpo=drv.get_qc_mpo(h1e=h1r,g2e=g2r,ecore=ecore,iprint=0)
    ket=drv.get_random_mps(tag='KET',bond_dim=Ms[0],nroots=1)
    res=[]
    for M in Ms:
        t=time.time()
        E=drv.dmrg(mpo,ket,n_sweeps=nsweep,bond_dims=[M]*nsweep,noises=[1e-4]*2+[1e-5]*(nsweep-4)+[0,0],thrds=[1e-7]*nsweep,iprint=0)
        dw=drv.get_dmrg_results()[1] if hasattr(drv,'get_dmrg_results') else None
        print(f'{tag} R={R} M={M} E={E:.10f} t={time.time()-t:.0f}s',flush=True); res.append((M,E))
    pdm=drv.get_1pdm(ket)  # in reordered basis
    inv=np.argsort(idx); pdm=pdm[np.ix_(inv,inv)]
    return res,pdm
if mode in ('c1can','d2hcan'):
    res,pdm=run(h1,g2,orbsym,Ms,mode)
else:
    res0,pdm=run(h1,g2,orbsym,[Ms[0]],'pre',nsweep=8)
    # natural orbitals within irreps
    U=np.zeros((n,n)); osym=np.array(orbsym); occ=np.zeros(n); new_sym=[0]*n; col=0
    for ir in sorted(set(orbsym)):
        ii=np.where(osym==ir)[0]
        w,v=np.linalg.eigh(pdm[np.ix_(ii,ii)])
        for k in np.argsort(-w):
            U[ii,col]=v[:,k]; occ[col]=w[k]; new_sym[col]=ir; col+=1
    print('NO occ',np.round(occ,4),flush=True)
    h1n=U.T@h1@U; g2n=np.einsum('pqrs,pa,qb,rc,sd->abcd',g2,U,U,U,U,optimize=True)
    res,_=run(h1n,g2n,new_sym,Ms,'d2hno')
json.dump(dict(R=R,mode=mode,res=res),open(f'n2_{mode}_{R}.json','w'))
