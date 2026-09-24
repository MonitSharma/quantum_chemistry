"""Exact selected-subspace eigensolver backends and frozen-core block cache."""
from __future__ import annotations
from dataclasses import dataclass, field
import time
from typing import Sequence
import numpy as np
from scipy.linalg import eigh
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import LinearOperator,eigsh
from .determinants import Determinant,hash_determinant_set
from .dynamic_sci import connected_joint_matvec,build_sparse_hamiltonian,solve_sparse_ground_state
from .slater_condon import build_hamiltonian_matrix,build_hamiltonian_block

BACKENDS=('matrix_free_legacy','dense_numba','csr_numba','sparse_connected')

def connected_excitation_counts(norb:int,nelec:tuple[int,int])->dict[str,int]:
    """Analytic spin-preserving singles/doubles targets per determinant."""
    na,nb=nelec; va=norb-na; vb=norb-nb
    counts={'alpha_singles':na*va,'beta_singles':nb*vb,
            'alpha_doubles':(na*(na-1)//2)*(va*(va-1)//2),
            'beta_doubles':(nb*(nb-1)//2)*(vb*(vb-1)//2),
            'mixed_doubles':(na*va)*(nb*vb)}
    counts['total']=sum(counts.values())
    return counts

@dataclass
class ProjectedSolve:
    backend:str; energy:float; coefficients:np.ndarray; residual_norm:float
    matrix_build_seconds:float; eigensolver_seconds:float; wall_seconds:float; cpu_seconds:float
    matrix_build_cpu_seconds:float; eigensolver_cpu_seconds:float
    matrix_nnz:int|None; matrix_bytes:int|None; matvec_count:int|None; ncv:int|None
    converged:bool; warm_start_used:bool

def _start_vector(size,v0):
    if v0 is None: x=np.ones(size,dtype=float)
    else:
        x=np.asarray(v0,dtype=float).copy()
        if x.shape!=(size,): raise ValueError('warm start shape mismatch')
    norm=np.linalg.norm(x)
    if not np.isfinite(norm) or norm==0: raise ValueError('initial vector must have finite nonzero norm')
    return x/norm

def solve_projected(determinants:Sequence[Determinant],norb:int,h1e:np.ndarray,eri:np.ndarray,ecore:float,
                    nelec:tuple[int,int],*,backend:str,tolerance:float=1e-9,v0=None,
                    dense_matrix:np.ndarray|None=None,ncv:int=200)->ProjectedSolve:
    if backend not in BACKENDS: raise ValueError(f'backend must be one of {BACKENDS}')
    if not determinants or len(set(determinants))!=len(determinants): raise ValueError('determinants must be nonempty and unique')
    k=len(determinants); t0=time.perf_counter(); c0=time.process_time(); build_s=0.; build_cpu=0.; eig_s=0.; eig_cpu=0.; matvecs=0; mat=None
    if backend=='matrix_free_legacy':
        def mv(x):
            nonlocal matvecs; matvecs+=1
            return connected_joint_matvec(determinants,x,norb,h1e,eri,ecore,nelec)
        op=LinearOperator((k,k),matvec=mv,dtype=float); use_v0=v0 is not None
        x0=None if v0 is None else _start_vector(k,v0); ncv_use=min(k-1,max(40,min(ncv,k//2))) if k>2 else None
        t=time.perf_counter(); tc=time.process_time()
        if k<=2:
            # Safe tiny reference implementation.
            mat=build_hamiltonian_matrix(determinants,norb,h1e,eri,ecore,nelec); e,v=eigh(mat,subset_by_index=[0,0]); coeff=v[:,0]
        else:
            vals,vecs=eigsh(op,k=1,which='SA',tol=min(tolerance*0.01,1e-12),v0=x0,ncv=ncv_use); e=float(vals[0]); coeff=vecs[:,0]
        eig_s=time.perf_counter()-t; eig_cpu=time.process_time()-tc
        residual=float(np.linalg.norm(mv(coeff)-e*coeff))
    elif backend=='dense_numba':
        if dense_matrix is None:
            t=time.perf_counter(); tc=time.process_time(); mat=build_hamiltonian_matrix(determinants,norb,h1e,eri,ecore,nelec); build_s=time.perf_counter()-t; build_cpu=time.process_time()-tc
        else: mat=np.asarray(dense_matrix,dtype=float)
        if mat.shape!=(k,k): raise ValueError('dense matrix shape mismatch')
        t=time.perf_counter(); tc=time.process_time(); vals,vecs=eigh(mat,subset_by_index=[0,0],driver='evr'); eig_s=time.perf_counter()-t; eig_cpu=time.process_time()-tc
        e=float(vals[0]); coeff=np.asarray(vecs[:,0]); residual=float(np.linalg.norm(mat@coeff-e*coeff)); matvecs=None; ncv_use=None
    elif backend=='csr_numba':
        if dense_matrix is None:
            t=time.perf_counter(); tc=time.process_time(); dense=build_hamiltonian_matrix(determinants,norb,h1e,eri,ecore,nelec); build_s=time.perf_counter()-t; build_cpu=time.process_time()-tc
        else: dense=np.asarray(dense_matrix,dtype=float)
        if dense.shape!=(k,k): raise ValueError('dense matrix shape mismatch')
        t=time.perf_counter(); tc=time.process_time(); mat=csr_matrix(dense); build_s+=time.perf_counter()-t; build_cpu+=time.process_time()-tc
        x0=_start_vector(k,v0); ncv_use=min(k-1,max(40,min(ncv,k//2))) if k>2 else None
        def mv_csr(x):
            nonlocal matvecs; matvecs+=1; return mat@x
        op=LinearOperator((k,k),matvec=mv_csr,dtype=float)
        t=time.perf_counter(); tc=time.process_time()
        if k<=2: vals,vecs=eigh(dense,subset_by_index=[0,0]); e=float(vals[0]); coeff=vecs[:,0]
        else: vals,vecs=eigsh(op,k=1,which='SA',tol=min(tolerance*0.01,1e-12),v0=x0,ncv=ncv_use); e=float(vals[0]); coeff=vecs[:,0]
        eig_s=time.perf_counter()-t; eig_cpu=time.process_time()-tc; residual=float(np.linalg.norm(mat@coeff-e*coeff))
    else:
        t=time.perf_counter(); tc=time.process_time(); mat,stats=build_sparse_hamiltonian(determinants,norb,h1e,eri,ecore,nelec); build_s=time.perf_counter()-t; build_cpu=time.process_time()-tc
        x0=_start_vector(k,v0); ncv_use=min(k-1,max(40,min(ncv,k//2))) if k>2 else None
        t=time.perf_counter(); tc=time.process_time()
        e,coeff,_=solve_sparse_ground_state(mat,min(tolerance*0.01,1e-12),v0=x0,ncv=ncv_use)
        eig_s=time.perf_counter()-t; eig_cpu=time.process_time()-tc; residual=float(np.linalg.norm(mat@coeff-e*coeff)); matvecs=None
    coeff=np.asarray(coeff,dtype=float); coeff/=np.linalg.norm(coeff)
    residual=float(np.linalg.norm((mat@coeff if mat is not None else connected_joint_matvec(determinants,coeff,norb,h1e,eri,ecore,nelec))-e*coeff))
    nnz=int(mat.nnz) if hasattr(mat,'nnz') else int(np.count_nonzero(mat)) if mat is not None else None
    nbytes=int(mat.data.nbytes+mat.indices.nbytes+mat.indptr.nbytes) if hasattr(mat,'indptr') else int(mat.nbytes) if mat is not None else None
    return ProjectedSolve(backend,float(e),coeff,residual,build_s,eig_s,time.perf_counter()-t0,time.process_time()-c0,
                          build_cpu,eig_cpu,nnz,nbytes,matvecs,ncv_use,residual<=tolerance,v0 is not None and backend!='dense_numba')

@dataclass
class FrozenCoreProjectedHamiltonian:
    determinants:tuple[Determinant,...]; h1e:np.ndarray; eri:np.ndarray; ecore:float; nelec:tuple[int,int]
    h_cc:np.ndarray; core_energy:float; core_coefficients:np.ndarray; core_hash:str; hamiltonian_hash:str
    backend_metadata:dict
    assembly_metadata:dict=field(default_factory=dict)
    @classmethod
    def build(cls,determinants,norb,h1e,eri,ecore,nelec,*,hamiltonian_hash,tolerance=1e-9,backend='csr_numba'):
        dets=tuple(determinants); t=time.perf_counter(); c=time.process_time(); hcc=build_hamiltonian_matrix(dets,norb,h1e,eri,ecore,nelec); build_s=time.perf_counter()-t; build_cpu=time.process_time()-c
        solved=solve_projected(dets,norb,h1e,eri,ecore,nelec,backend=backend,tolerance=tolerance,dense_matrix=hcc)
        if not solved.converged: raise RuntimeError('frozen core eigensolver residual failed acceptance')
        return cls(dets,h1e,eri,ecore,nelec,hcc,solved.energy,solved.coefficients,hash_determinant_set(dets),hamiltonian_hash,
                   {'backend':backend,'version':'projected-backend-v1','H_CC_build_seconds':build_s,'H_CC_build_cpu_seconds':build_cpu,
                    'core_eigensolver_seconds':solved.eigensolver_seconds,'core_eigensolver_cpu_seconds':solved.eigensolver_cpu_seconds,
                    'core_residual_norm':solved.residual_norm,'core_matrix_bytes':hcc.nbytes})
    def build_maximum_augmented(self,additions:Sequence[Determinant]):
        adds=tuple(additions)
        if len(set(adds))!=len(adds) or set(adds)&set(self.determinants): raise ValueError('additions must be unique and novel')
        t=time.perf_counter(); c=time.process_time(); cross=build_hamiltonian_block(self.determinants,adds,len(self.h1e),self.h1e,self.eri,self.ecore,self.nelec); cross_wall=time.perf_counter()-t; cross_cpu=time.process_time()-c
        t=time.perf_counter(); c=time.process_time(); haa=build_hamiltonian_matrix(adds,len(self.h1e),self.h1e,self.eri,self.ecore,self.nelec); haa_wall=time.perf_counter()-t; haa_cpu=time.process_time()-c
        self.assembly_metadata={'H_CA_build_wall_seconds':cross_wall,'H_CA_build_cpu_seconds':cross_cpu,
                                'H_AA_build_wall_seconds':haa_wall,'H_AA_build_cpu_seconds':haa_cpu}
        return np.block([[self.h_cc,cross],[cross.T,haa]])
    def solve_nested(self,additions_by_budget:dict[int,Sequence[Determinant]],*,tolerance=1e-9):
        budgets=sorted(additions_by_budget)
        if not budgets: return {}
        maximum=tuple(additions_by_budget[budgets[-1]])
        for b in budgets:
            if tuple(maximum[:b])!=tuple(additions_by_budget[b]): raise ValueError('decoded supports must be exact prefixes across nested B')
        full=self.build_maximum_augmented(maximum); out={}; warm=np.concatenate([self.core_coefficients,np.zeros(len(maximum))])
        for b in budgets:
            size=len(self.determinants)+b; principal=full[:size,:size]
            result=solve_projected(self.determinants+maximum[:b],len(self.h1e),self.h1e,self.eri,self.ecore,self.nelec,
                backend='csr_numba',tolerance=tolerance,v0=warm[:size],dense_matrix=principal)
            if not result.converged: raise RuntimeError(f'nested solver residual failed at B={b}')
            out[b]=result; warm=np.zeros(len(self.determinants)+len(maximum)); warm[:size]=result.coefficients
        return out
