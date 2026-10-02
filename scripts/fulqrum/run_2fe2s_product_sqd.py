#!/usr/bin/env python3
"""Fulqrum Cartesian alpha-beta product-space SQD comparison for 2Fe-2S."""
from __future__ import annotations
import hashlib, json, os, platform, resource, subprocess, sys, time
from collections import Counter
from pathlib import Path
import numpy as np
import scipy
import scipy.sparse.linalg as spla
from pyscf import fci
from pyscf.fci import cistring
from pyscf.tools import fcidump
import fulqrum as fq
ROOT=Path(__file__).resolve().parents[2]
FCI=ROOT/"results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
SAMPLES=ROOT/"results/qat_phase_b5_2fe2s/local_sampling/canonical_givens_double_sparse_g8_d32_10k.npz"
META=ROOT/"results/qat_phase_b5_2fe2s/local_sampling/canonical_givens_double_sparse_g8_d32_10k.json"
OUT=ROOT/"results/fulqrum_sqd_2fe2s/fulqrum_product_curve.json"
HF_REF=-116.60560912042881
HASH_FCI="bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7"
HASH_SAMPLES="98535891b5c3ecb98acdb5cc59c7a90fd969122a4cbd694f998f79f1eefe5ec8"
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,d):
 t=p.with_suffix(p.suffix+".tmp"); t.write_text(json.dumps(d,indent=2,sort_keys=True)+"\n"); t.replace(p)
def peak(): return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024

def main():
 import argparse
 ap=argparse.ArgumentParser()
 ap.add_argument("--half-sizes",type=int,nargs="+",default=[25,50,75,100,150,200])
 ap.add_argument("--tol",type=float,default=1e-8)
 ap.add_argument("--maxiter",type=int,default=2000)
 a=ap.parse_args()
 if sha(FCI)!=HASH_FCI or sha(SAMPLES)!=HASH_SAMPLES: raise ValueError("input hash mismatch")
 meta=json.loads(META.read_text())
 if meta.get("fcidump_sha256")!=HASH_FCI or meta.get("provider_calls")!=0: raise ValueError("sample metadata mismatch")
 with np.load(SAMPLES,allow_pickle=False) as z: rows=np.asarray(z[z.files[0]],dtype=np.uint8)
 norb=20; nelec=(15,15); ca=Counter(); cb=Counter()
 firsta={}; firstb={}
 for i,row in enumerate(rows):
  b="".join(map(str,map(int,row[:norb]))); aa="".join(map(str,map(int,row[norb:])))
  if b.count("1")!=15 or aa.count("1")!=15: raise ValueError("invalid particle sector sample")
  ca[aa]+=1; cb[b]+=1; firsta.setdefault(aa,i); firstb.setdefault(b,i)
 ahf=format((1<<15)-1,"020b"); bhf=ahf
 ra=sorted(ca,key=lambda s:(-ca[s],firsta[s],s)); rb=sorted(cb,key=lambda s:(-cb[s],firstb[s],s))
 if ahf not in ca: ra.append(ahf)
 if bhf not in cb: rb.append(bhf)
 na=len(set(ra)); nb=len(set(rb)); half_sizes=sorted(set(min(x,max(na,nb)) for x in a.half_sizes if x>0)|{max(na,nb)})
 data=fcidump.read(str(FCI),verbose=0); h1=np.asarray(data["H1"]); h2=np.asarray(data["H2"]); ecore=float(data["ECORE"])
 strings=cistring.make_strings(range(norb),15); hfint=(1<<15)-1; hi=cistring.str2addr(norb,15,hfint)
 ci=np.zeros((len(strings),len(strings))); ci[hi,hi]=1
 pyscf_hf=float(fci.direct_spin1.energy(h1,h2,ci,norb,nelec)+ecore)
 t=time.perf_counter(); fop=fq.FermionicOperator.from_fcidump(str(FCI)); op=fop.extended_jw_transformation(); opt=time.perf_counter()-t
 hf=fq.Subspace([[bhf+ahf]]); hsub=fq.SubspaceHamiltonian(op,hf); fq_hf=float(hsub.diagonal_vector()[0])
 if abs(fq_hf-pyscf_hf)>2e-8: raise ValueError("Fulqrum HF mismatch")
 out={"schema_version":1,"status":"running","study":"Fulqrum alpha-beta Cartesian-product SQD support curve","host":platform.node(),"python":sys.version,"numpy":np.__version__,"scipy":scipy.__version__,"fulqrum_version":getattr(fq,"__version__","unknown"),"inputs":{"fcidump_sha256":HASH_FCI,"sample_sha256":HASH_SAMPLES,"shots":len(rows),"unique_alpha":len(ca),"unique_beta":len(cb),"alpha_support_includes_hf":ahf in ca,"beta_support_includes_hf":bhf in cb,"norb":20,"nelec_alpha_beta":[15,15],"provider_calls":0,"hardware_calls":0},"reference":{"energy_eh":HF_REF,"label":"Matched-hash Phase B Rayleigh value; one-sided reference"},"convention_check":{"pyscf_hf_eh":pyscf_hf,"fulqrum_hf_eh":fq_hf,"absolute_difference_eh":abs(pyscf_hf-fq_hf)},"operator":{"terms":int(fop.size()),"qubit_width":int(op.width),"build_seconds":opt},"settings":{"mode":"Fulqrum alpha-list x beta-list Cartesian product; strings combine as beta+alpha","support_ranking":"independent half-string empirical frequency, first-seen tie break","requested_half_list_sizes":half_sizes,"eigensolver":"scipy.sparse.linalg.eigsh SA","tol":a.tol,"maxiter":a.maxiter,"omp_num_threads":os.environ.get("OMP_NUM_THREADS")},"points":[]}
 save(OUT,out); print(f"unique alpha={len(ca)} beta={len(cb)} full product={na*nb}; operator built {opt:.2f}s",flush=True)
 for n in half_sizes:
  al=sorted(set([ahf,*ra[:min(n,na)]])); be=sorted(set([bhf,*rb[:min(n,nb)]])); sub=fq.Subspace([al,be]); hsub.update_subspace(sub)
  t=time.perf_counter(); A=hsub.to_csr_linearoperator_fast(); projection=time.perf_counter()-t
  diag=np.asarray(hsub.diagonal_vector()); v0=np.zeros(len(sub)); v0[int(np.argmin(diag))]=1
  t=time.perf_counter(); ev,vec=spla.eigsh(A,k=1,which="SA",tol=a.tol,maxiter=a.maxiter,v0=v0); solve=time.perf_counter()-t
  e=float(ev[0]); v=np.asarray(vec[:,0]); residual=float(np.linalg.norm(A@v-e*v))
  point={"half_support_size":n,"alpha_strings":len(al),"beta_strings":len(be),"actual_product_dimension":int(len(sub)),"projection_seconds":projection,"eigensolve_seconds":solve,"csr_memory_bytes":int(A.memory_size),"process_peak_rss_mib":peak(),"energy_eh":e,"error_vs_matched_phase_b_rayleigh_mEh":(e-HF_REF)*1000,"eigenpair_residual_eh":residual,"below_reference_by_more_than_1_microEh":bool(e<HF_REF-1e-6)}
  out["points"].append(point); save(OUT,out); print(json.dumps(point,sort_keys=True),flush=True)
 out["status"]="completed"; out["completed_at_unix"]=time.time(); save(OUT,out); print(f"completed: {OUT}",flush=True)
if __name__=="__main__": main()
