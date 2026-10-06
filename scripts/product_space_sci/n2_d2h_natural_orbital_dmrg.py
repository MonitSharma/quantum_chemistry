"""N2/cc-pVDZ CAS(14e,28o) = full basis. D2h-symmetric SU2 DMRG in natural orbitals.
Stage 1: canonical D2h orbitals, M=250->500 ; NOs from M=500 1-RDM (irrep-blocked).
Stage 2: NO basis, Fiedler order, warm ladder Ms (state carried between M)."""
import numpy as np, sys, time, json
from pyscf import gto, scf, ao2mo, symm
from pyblock2.driver.core import DMRGDriver, SymmetryTypes
R=float(sys.argv[1]); Ms=[int(x) for x in sys.argv[2].split(',')]; nth=int(sys.argv[3]) if len(sys.argv)>3 else 4
mol=gto.M(atom=f'N 0 0 0; N 0 0 {R}',basis='cc-pvdz',symmetry='d2h',verbose=0)
mf=scf.RHF(mol).run(conv_tol=1e-12); n=mf.mo_coeff.shape[1]
print('Enuc',mol.energy_nuc(),'E_RHF',mf.e_tot,flush=True)
C=mf.mo_coeff; orbsym=list(symm.label_orb_symm(mol,mol.irrep_id,mol.symm_orb,C))
h1=C.T@mf.get_hcore()@C; g2=ao2mo.restore(1,ao2mo.kernel(mol,C),n); ecore=mol.energy_nuc()
def dmrg(h1,g2,orbsym,sched,tag):
    drv=DMRGDriver(scratch=f'./tmp_{tag}',symm_type=SymmetryTypes.SU2,n_threads=nth,stack_mem=8*1024**3)
    drv.initialize_system(n_sites=n,n_elec=14,spin=0,orb_sym=orbsym)
    idx=drv.orbital_reordering(h1,g2)
    drv.initialize_system(n_sites=n,n_elec=14,spin=0,orb_sym=[orbsym[i] for i in idx])
    mpo=drv.get_qc_mpo(h1e=h1[np.ix_(idx,idx)],g2e=g2[np.ix_(idx,idx,idx,idx)],ecore=ecore,iprint=0)
    ket=drv.get_random_mps(tag='KET',bond_dim=sched[0][0],nroots=1)
    out=[]
    for M,ns in sched:
        t=time.time()
        noises=[1e-4]*min(2,ns-2)+[1e-5]*max(0,ns-4)+[0,0]
        E=drv.dmrg(mpo,ket,n_sweeps=ns,bond_dims=[M]*ns,noises=noises[:ns],thrds=[1e-8]*ns,iprint=0)
        dws=drv.get_dmrg_results() if hasattr(drv,'get_dmrg_results') else None
        print(f'{tag} R={R} M={M} sweeps={ns} E={E:.10f} t={time.time()-t:.0f}s',flush=True); out.append((M,E,time.time()-t))
    inv=np.argsort(idx); pdm=drv.get_1pdm(ket)[np.ix_(inv,inv)]
    return out,pdm
_,pdm=dmrg(h1,g2,orbsym,[(250,10),(500,6)],'can')
U=np.zeros((n,n)); osym=np.array(orbsym); new=[0]*n; col=0; occ=[]
for ir in sorted(set(orbsym)):
    ii=np.where(osym==ir)[0]; w,v=np.linalg.eigh(pdm[np.ix_(ii,ii)])
    for k in np.argsort(-w): U[ii,col]=v[:,k]; new[col]=ir; occ.append(w[k]); col+=1
print('NO occ',np.round(occ,4),flush=True)
h1n=U.T@h1@U; g2n=np.einsum('pqrs,pa,qb,rc,sd->abcd',g2,U,U,U,U,optimize=True)
res,_=dmrg(h1n,g2n,new,[(250,8)]+[(M,6) for M in Ms],'no')
json.dump(dict(R=R,res=res),open(f'n2_ladder_{R}.json','w'))
