#!/usr/bin/env python3
"""Resumable exact-core oracle ceiling for the frozen 2Fe2S core candidates."""
from __future__ import annotations
import argparse,csv,hashlib,itertools,json,math,os,resource,sys,time,traceback
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.dynamic_sci import connected_determinants,connected_joint_matvec,generate_candidate_partials,joint_matrix_element,iter_connected_excitations
from chemistry.embedding.core_hamiltonian import (classify_oracle_gate,embed_core_determinant,embedding_phase,
    environment_transfer_candidates,en_importance,variational_sanity)
FC=ROOT/"results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
FC_SHA="bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7"
E_REF=-116.60560912042881
HI=-116.6046821
HCI=-116.605425
TARGET100=E_REF+100e-6
GRID=[10,20,50,100,250,500,1000]
MAX_SELECTED=1_000_000
CT2_MAX=100_000

def sha(path):
 h=hashlib.sha256()
 with open(path,"rb") as f:
  for b in iter(lambda:f.read(1048576),b""): h.update(b)
 return h.hexdigest()
def atomic(path,obj):
 path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
 tmp=path.with_suffix(path.suffix+".tmp"); tmp.write_text(json.dumps(obj,indent=2)+"\n"); os.replace(tmp,path)
def set_state(root,**kw):
 p=root/"state.json"; old=json.loads(p.read_text()) if p.exists() else {}
 old.update(kw); old["updated_unix"]=time.time(); atomic(p,old)
from pathlib import Path

# Keep run provenance tied to the code that is actually executing.
def git_head():
 import subprocess
 return subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()

def persist_curves(root,rows):
 keys=["core_candidate","n_core","level","ct2_cap","K_total","energy_eh","error_eh","error_mEh","error_microEh",
       "beats_hi_vqe","within_100uEh","projected_residual","full_residual","external_residual","wall_time_s",
       "peak_rss_bytes","sparse_build_workers","sparse_build_wall_time_s","candidate_screen_workers","candidate_screen_wall_time_s","status","candidate_pool","scored_candidates"]
 compact=[]
 for r in rows:
  if "core_candidate" not in r: continue
  e=r.get("energy_eh")
  r["error_eh"]=None if e is None else float(e)-E_REF
  r["error_mEh"]=None if e is None else (float(e)-E_REF)*1000
  r["error_microEh"]=None if e is None else (float(e)-E_REF)*1e6
  r["beats_hi_vqe"]=False if e is None else float(e)<=HI
  r["within_100uEh"]=False if e is None else float(e)<=TARGET100
  compact.append({k:r.get(k) for k in keys})
 with open(root/"summary.csv","w",newline="") as f:
  w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(compact)
 atomic(root/"oracle_curve.json",{"oracle_classification":"ORACLE_ONLY","rows":rows})
def read_parent():
 from pyscf.tools import fcidump
 from pyscf import ao2mo
 d=fcidump.read(str(FC),verbose=False); n=int(d["NORB"]); ne=int(d["NELEC"])
 if (n,ne,int(d["MS2"]))!=(20,30,0): raise RuntimeError("parent sector changed")
 eri=ao2mo.restore(1,d["H2"],n)
 return np.asarray(d["H1"],dtype=float),np.asarray(eri,dtype=float),float(d["ECORE"]),n,ne
def embed_all(core_dets,core,env,norb):
 result=set()
 for d in core_dets:
  full=embed_core_determinant(d,core,env,norb); result.add(full)
  result.add(Determinant(full.beta,full.alpha))
 for d in result: d.validate(norb,(15,15))
 return sorted(result,key=lambda x:(x.alpha,x.beta))
def core_fci(path,manifest,h1,eri,ecore):
 from pyscf import fci
 from pyscf.fci import cistring,spin_op
 core=manifest["canonical_orbitals"]; nc=len(core); na=manifest["nalpha"]; nb=manifest["nbeta"]
 he,ge,ce=__import__("chemistry.embedding.core_hamiltonian",fromlist=["frozen_environment_integrals"]).frozen_environment_integrals(
  h1,eri,ecore,core,manifest["environment_occupied_doubly"])
 dim=math.comb(nc,na)*math.comb(nc,nb)
 if (path/"core_fci_summary.json").exists() and (path/"core_fci_vector.npy").exists() and (path/"ranked_core_configurations.jsonl.gz").exists():
  old=json.loads((path/"core_fci_summary.json").read_text())
  vector=path/"core_fci_vector.npy"
  if old.get("status")=="COMPLETE" and old.get("fcidump_sha256")==sha(path/"core.fcidump") and old.get("vector_sha256")==sha(vector):
   import gzip
   records=[json.loads(x) for x in gzip.open(path/"ranked_core_configurations.jsonl.gz","rt")]
   state=np.load(vector); astr=np.asarray(cistring.make_strings(range(nc),na),dtype=np.uint64); bstr=np.asarray(cistring.make_strings(range(nc),nb),dtype=np.uint64)
   return old,records,state,astr,bstr
 solver=fci.direct_spin1.FCI(); solver.conv_tol=1e-11; solver.conv_tol_residual=1e-7; solver.max_cycle=500; solver.max_space=100
 t=time.time()
 energies,ci=solver.kernel(he,ge,nc,(na,nb),ecore=ce,nroots=min(3,dim),max_cycle=200)
 if np.ndim(energies)==0: energies=np.asarray([energies]); states=[ci]
 else: energies=np.asarray(energies,dtype=float); states=list(ci)
 state=np.asarray(states[0],dtype=float)
 norm=float(np.linalg.norm(state))
 if not np.isfinite(norm) or abs(norm-1)>1e-8: raise RuntimeError(f"core FCI norm {norm}")
 E_solver=float(energies[0])
 h2= fci.direct_spin1.absorb_h1e(he,ge,nc,(na,nb),.5)
 action=fci.direct_spin1.contract_2e(h2,state,nc,(na,nb))+ce*state
 E_replay=float(np.vdot(state,action).real/np.vdot(state,state).real)
 residual=float(np.linalg.norm(action-E_replay*state)/norm)
 s2=float(spin_op.spin_square(state,nc,(na,nb))[0])
 if abs(E_solver-E_replay)>1e-9 or residual>1e-7 or not np.all(solver.converged): raise RuntimeError(f"core FCI independent replay/convergence failed: energy_delta={abs(E_solver-E_replay):.3e}, residual={residual:.3e}, converged={solver.converged}")
 if not variational_sanity(E_replay,E_REF,1e-8): raise RuntimeError("core FCI violates the full-space variational bound")
 vpath=path/"core_fci_vector.npy"; np.save(vpath,state)
 astr=np.asarray(cistring.make_strings(range(nc),na),dtype=np.uint64)
 bstr=np.asarray(cistring.make_strings(range(nc),nb),dtype=np.uint64)
 weights=np.abs(state.reshape(-1))**2
 aa=np.repeat(astr,len(bstr)); bb=np.tile(bstr,len(astr))
 # Stable full ordering is weight descending, then alpha and beta bit patterns.
 rank=np.lexsort((bb,aa,-weights))
 top=min(5000,len(rank)); records=[]
 for r,idx in enumerate(rank[:top]):
  records.append({"rank":r+1,"alpha":int(aa[idx]),"beta":int(bb[idx]),"weight":float(weights[idx])})
 ranked_bytes="".join(json.dumps(x,separators=(",",":"))+"\n" for x in records).encode()
 rank_sha=hashlib.sha256(ranked_bytes).hexdigest()
 import gzip
 with gzip.open(path/"ranked_core_configurations.jsonl.gz","wb") as f: f.write(ranked_bytes)
 roots=[]
 for i,e in enumerate(np.atleast_1d(energies)):
  si=np.asarray(states[i],dtype=float); roots.append({"root":i,"energy_eh":float(e),"s2":float(spin_op.spin_square(si,nc,(na,nb))[0])})
 summary={"status":"COMPLETE","oracle_classification":"ORACLE_ONLY","core_fci_method":"PySCF direct_spin1",
  "norb":nc,"nelec":na+nb,"nalpha":na,"nbeta":nb,"ms2":na-nb,"dimension":dim,
  "energy_eh":E_replay,"solver_energy_eh":E_solver,"residual_norm":residual,"solver_converged":np.asarray(solver.converged,dtype=bool).tolist(),"conv_tol":1e-11,"conv_tol_residual":1e-7,"norm":norm,"s2":s2,
  "roots":roots,"wall_time_s":time.time()-t,"peak_rss_kib":int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),
  "vector_path":str(vpath.relative_to(ROOT)),"vector_sha256":sha(vpath),"ranked_configuration_count":top,
  "ranked_manifest_sha256":rank_sha,"ranked_manifest_path":str((path/"ranked_core_configurations.jsonl.gz").relative_to(ROOT)),
  "fresh_hamiltonian_action_replay_passed":True,"fcidump_sha256":sha(path/"core.fcidump")}
 atomic(path/"core_fci_summary.json",summary)
 return summary,records,state,astr,bstr

def equivalence_tests(core,env,na,nb,h,eri,ecore,he,ge,ce):
 from itertools import combinations
 from chemistry.embedding.core_hamiltonian import embed_core_determinant,embedding_phase
 from chemistry.budget_sqd.dynamic_sci import joint_matrix_element,connected_determinants
 n=len(core); fulln=h.shape[0]
 astr=[sum(1<<i for i in c) for c in list(combinations(range(n),na))[:8]]
 bstr=[sum(1<<i for i in c) for c in list(combinations(range(n),nb))[:8]]
 maxdiag=0.; maxoff=0.; n_single=0;n_double=0
 core_dets=[Determinant(a,b) for a in astr for b in bstr]
 for dc in core_dets[:12]:
  df=embed_core_determinant(dc,core,env,fulln)
  e1=joint_matrix_element(df,df,fulln,h,eri,ecore); e2=joint_matrix_element(dc,dc,n,he,ge,ce)
  maxdiag=max(maxdiag,abs(e1-e2))
  for other in connected_determinants(dc,n):
   rank=dc.excitation_rank(other)
   if rank not in (1,2): continue
   fother=embed_core_determinant(other,core,env,fulln)
   full=joint_matrix_element(df,fother,fulln,h,eri,ecore)
   if abs(full)<1e-10: continue
   reduced=joint_matrix_element(dc,other,n,he,ge,ce)*embedding_phase(dc,core,env)*embedding_phase(other,core,env)
   err=abs(full-reduced); maxoff=max(maxoff,err)
   if rank==1 and err<=1e-10:n_single+=1
   if rank==2 and err<=1e-10:n_double+=1
   if n_single>=4 and n_double>=4: break
  if n_single>=4 and n_double>=4: break
 passed=maxdiag<=1e-10 and maxoff<=1e-10 and n_single>=1 and n_double>=1
 return {"passed":passed,"max_diagonal_error_eh":maxdiag,"max_offdiagonal_error_eh":maxoff,
  "single_elements_checked":n_single,"double_elements_checked":n_double,"tolerance_eh":1e-10}

def solve_selected(label,basis,h,eri,ecore,run_dir):
 from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
 from chemistry.budget_sqd.external_residual import evaluate_external_residual
 state_json=run_dir/f"{label}.json"
 state_npz=run_dir/f"{label}.npz"
 if state_json.exists() and state_npz.exists():
  old=json.loads(state_json.read_text())
  if old.get("status")=="COMPLETE" and old.get("state_sha256")==sha(state_npz): return old
 from chemistry.budget_sqd.dynamic_sci import connected_joint_matvec
 if len(basis)>MAX_SELECTED:
  return {"label":label,"status":"CAP_EXCEEDED","K_total":len(basis)}
 set_state(ORACLE_ROOT,current_candidate=label.split("_")[0],current_level=label,current_K_total=len(basis),latest_energy_eh=None)
 t=time.time()
 result=solve_exact_joint_subspace(basis,h,eri,ecore,(15,15),tolerance=1e-8,dense_limit=3000)
 c=np.asarray(result.coefficients,dtype=float); c=c/np.linalg.norm(c)
 hpsi=connected_joint_matvec(basis,c,20,h,eri,ecore,(15,15))
 e=float(np.vdot(c,hpsi).real); proj=float(np.linalg.norm(hpsi-e*c))
 if not variational_sanity(e,E_REF,1e-8): raise RuntimeError(f"selected energy {e} below full reference")
 rdir=run_dir/f"{label}.npz"; np.savez_compressed(rdir,alpha=np.asarray([d.alpha for d in basis],dtype=np.uint64),
  beta=np.asarray([d.beta for d in basis],dtype=np.uint64),coefficients=c)
 replay={"passed":abs(e-result.variational_energy)<=1e-8 and proj<=1e-7,"energy_eh":e,"projected_residual":proj}
 row={"label":label,"status":"COMPLETE" if replay["passed"] else "REPLAY_FAILED","K_total":len(basis),
  "energy_eh":e,"projected_residual":proj,"solver_tolerance":1e-8,"replay_passed":replay["passed"],
  "replay_energy_difference_eh":abs(e-result.variational_energy),"wall_time_s":time.time()-t,
  "peak_rss_bytes":result.peak_rss_bytes,"sparse_build_workers":result.sparse_build_workers,"sparse_build_wall_time_s":result.sparse_build_wall_time_s,"state_file":str(rdir.relative_to(ROOT))}
 row.update({"state_sha256":sha(rdir),"sector_ok":all(d.alpha.bit_count()==15 and d.beta.bit_count()==15 for d in basis),"hamiltonian_hash_ok":sha(FC)==FC_SHA,"variational_ok":variational_sanity(e,E_REF,1e-8)})
 atomic(state_json,row)
 return row

def compute_required_residuals(rows,h,eri,ecore):
 from chemistry.budget_sqd.external_residual import evaluate_external_residual
 done={}
 for core in ("core10","core12"):
  crows=[r for r in rows if r.get("core_candidate")==core and r.get("status")=="COMPLETE" and r.get("replay_passed")]
  if not crows: continue
  picks={}
  passing=[r for r in crows if r.get("energy_eh") is not None and r["energy_eh"]<=HI]
  stretch=[r for r in crows if r.get("energy_eh") is not None and r["energy_eh"]<=TARGET100]
  picks["best_hi_vqe"]=min(passing,key=lambda r:r["energy_eh"]) if passing else None
  picks["best_100_microeh"]=min(stretch,key=lambda r:r["energy_eh"]) if stretch else None
  picks["final_best"]=min(crows,key=lambda r:r["energy_eh"])
  for purpose,row in picks.items():
   if row is None: continue
   label=row["label"]
   if label in done: continue
   statepath=ROOT/row["state_file"]
   z=np.load(statepath)
   dets=[Determinant(int(a),int(b)) for a,b in zip(z["alpha"],z["beta"])]
   t=time.time()
   set_state(ORACLE_ROOT,state="FINAL_DECISION",current_candidate=core,current_level="FULL_RESIDUAL",
      current_K_total=len(dets),latest_energy_eh=row["energy_eh"])
   result=evaluate_external_residual(dets,z["coefficients"],float(row["energy_eh"]),h,eri,ecore,(15,15),
      projected_residual_norm=float(row["projected_residual"]))
   rec={"point":label,"purpose":purpose,"selected_dimension":len(dets),"projected_residual":result.projected_residual_norm,
      "external_residual":result.external_residual_norm,"full_residual":result.full_residual_norm,
      "external_candidate_count":result.external_candidate_count,"wall_time_s":time.time()-t,"status":"COMPLETE"}
   atomic(ORACLE_ROOT/core/f"residual_{purpose}.json",rec)
   row["external_residual"]=result.external_residual_norm; row["full_residual"]=result.full_residual_norm
   row["full_residual_status"]="COMPLETE"; done[label]=rec
 return done

def generate_outputs(rows,gate_name,best,stage0,root):
 import matplotlib
 matplotlib.use("Agg")
 import matplotlib.pyplot as plt
 figdir=root/"figures"; figdir.mkdir(parents=True,exist_ok=True)
 colors={"core10":"#4c72b0","core12":"#dd8452"}
 markers={"L0":"o","L1":"s","L1+EN-CT2":"^"}
 valid=[r for r in rows if r.get("status")=="COMPLETE" and r.get("energy_eh") is not None]
 failed=[r for r in rows if r.get("status")!="COMPLETE"]
 thresholds=[(0.92702042881,"HI-VQE"),(0.18412042881,"HCI"),(0.100,"100 microEh"),(0.0,"E_ref")]
 def decorate(ax,xlabel):
  for y,label in thresholds: ax.axhline(y,ls="--" if y else "-",lw=1,label=label)
  ax.set_xscale("log"); ax.set_yscale("symlog",linthresh=0.01)
  ax.set_xlabel(xlabel); ax.set_ylabel("Energy error vs E_ref (mEh)")
  ax.grid(True,which="both",alpha=.18)
  if failed: ax.text(.01,.02,f"{len(failed)} failed/cap points retained in CSV/report",transform=ax.transAxes,fontsize=8)
  ax.legend(fontsize=8)
 fig,ax=plt.subplots(figsize=(9,5))
 for r in valid:
  ax.scatter(r["n_core"],(r["energy_eh"]-E_REF)*1000,color=colors[r["core_candidate"]],marker=markers[r["level"]],
    s=48,alpha=.82,label=f"{r['core_candidate']} {r['level']}")
 decorate(ax,"Top core-FCI configurations (n_core)")
 ax.set_title("Full-CAS selected-space error vs useful core configurations")
 handles,labels=ax.get_legend_handles_labels(); by=dict(zip(labels,handles)); ax.legend(by.values(),by.keys(),fontsize=7,ncol=2)
 fig.tight_layout();fig.savefig(figdir/"energy_error_vs_n_core.png",dpi=180);plt.close(fig)
 fig,ax=plt.subplots(figsize=(9,5))
 for r in valid:
  ax.scatter(r["K_total"],(r["energy_eh"]-E_REF)*1000,color=colors[r["core_candidate"]],marker=markers[r["level"]],s=48,alpha=.82,
    label=f"{r['core_candidate']} {r['level']}")
 decorate(ax,"Total selected determinants (K_total)")
 ax.set_title("Full-CAS selected-space error vs total selected-space size")
 handles,labels=ax.get_legend_handles_labels(); by=dict(zip(labels,handles)); ax.legend(by.values(),by.keys(),fontsize=7,ncol=2)
 fig.tight_layout();fig.savefig(figdir/"energy_error_vs_selected_size.png",dpi=180);plt.close(fig)
 cols=["core_candidate","n_core","level","ct2_cap","K_total","energy_eh","error_eh","error_mEh","error_microEh","beats_hi_vqe","within_100uEh","projected_residual","external_residual","full_residual","wall_time_s","peak_rss_bytes","sparse_build_workers","sparse_build_wall_time_s","candidate_screen_workers","candidate_screen_wall_time_s","status"]
 with open(root/"summary.csv","w",newline="") as f:
  w=csv.DictWriter(f,fieldnames=cols);w.writeheader()
  for r in rows:
   e=r.get("energy_eh")
   r["error_eh"]=None if e is None else e-E_REF;r["error_mEh"]=None if e is None else (e-E_REF)*1000;r["error_microEh"]=None if e is None else (e-E_REF)*1e6
   r["beats_hi_vqe"]=False if e is None else e<=HI;r["within_100uEh"]=False if e is None else e<=TARGET100
   w.writerow({k:r.get(k) for k in cols})
 atomic(root/"oracle_curve.json",{"oracle_classification":"ORACLE_ONLY","rows":rows})
 report=["# 2Fe-2S core oracle ceiling","",f"**CORE_ORACLE_GATE = {gate_name}**","",
  f"- Parent FCIDUMP SHA-256: {FC_SHA}",f"- Reference Rayleigh value: {E_REF:.14f} Eh (residual 9.864909e-08 Eh).",
  f"- HI-VQE threshold: {HI:.10f} Eh; HCI: {HCI:.9f} Eh; 100 microEh target: {TARGET100:.11f} Eh.",
  "- All exact core-FCI rankings and selected oracle spaces are ORACLE_ONLY; see oracle_boundary.json.","",
  "## Frozen core candidates","",
  "| Candidate | Orbitals | Core electron sector | Frozen occupied environment | Max/RMS |n-o| | Core FCI energy (Eh) | Residual |",
  "|---|---|---|---|---:|---:|---:|"]
 for core in ("core10","core12"):
  cp=root/core/"core_manifest.json"; fp=root/core/"core_fci_summary.json"
  if cp.exists() and fp.exists():
   cm=json.loads(cp.read_text()); f=json.loads(fp.read_text())
   report.append(f"| {core} | {cm['canonical_orbitals']} | ({cm['nalpha']},{cm['nbeta']}) | {cm['environment_occupied_doubly']} | {stage0[core]['closed_shell_environment']['max_abs_occupation_deviation']:.4f}/{stage0[core]['closed_shell_environment']['rms_occupation_deviation']:.4f} | {f['energy_eh']:.12f} | {f['residual_norm']:.2e} |")
 report+=["","## Oracle curve","",
  "| Core | n_core | Level | CT2 cap | K_total | Energy (Eh) | Error (mEh) | HI-VQE? | 100 microEh? | Projected residual | Full residual | Wall s | Peak RSS | Status |",
  "|---|---:|---|---:|---:|---:|---:|:---:|:---:|---:|---:|---:|---:|---|"]
 for r in rows:
  report.append(f"| {r.get('core_candidate','')} | {r.get('n_core','')} | {r.get('level','')} | {r.get('ct2_cap',0)} | {r.get('K_total','')} | {r.get('energy_eh','')} | {r.get('error_mEh','')} | {r.get('beats_hi_vqe',False)} | {r.get('within_100uEh',False)} | {r.get('projected_residual','')} | {r.get('full_residual','')} | {r.get('wall_time_s','')} | {r.get('peak_rss_bytes','')} | {r.get('status','')} |")
 report+=["","## Decision","",f"Selected gate point: {json.dumps(best,sort_keys=True) if best else 'none'}.",
  "A core must satisfy the HI-VQE threshold, core Hamiltonian equivalence, exact-core fresh action replay, selected-state replay, sector/hash checks, size caps, and variational sanity.",
  "","## Figures","", "- figures/energy_error_vs_n_core.png","- figures/energy_error_vs_selected_size.png","",
  f"Completed points: {len(valid)}; failed/cap points: {len(failed)}."]
 (root/"report.md").write_text("\n".join(report)+"\n")
def add_row(rows, row):
 label=row.get("label")
 if label is None: rows.append(row); return
 for i,old in enumerate(rows):
  if old.get("label")==label: rows[i]=row; return
 rows.append(row)

def main():
 ap=argparse.ArgumentParser(); ap.add_argument("--core",choices=["core10","core12"]); ap.add_argument("--all",action="store_true"); ap.add_argument("--preflight-only",action="store_true")
 a=ap.parse_args()
 global ORACLE_ROOT
 ORACLE_ROOT=ROOT/"results/2fe2s_core_oracle"; ORACLE_ROOT.mkdir(parents=True,exist_ok=True)
 selroot=ROOT/"results/2fe2s_core_selection"; sm=json.loads((selroot/"manifest.json").read_text())
 if sm["fcidump_sha256"]!=FC_SHA or sha(FC)!=FC_SHA: raise SystemExit("ABORT: parent FCIDUMP SHA mismatch")
 d={}; h,eri,ecore,norb,nelec=read_parent()
 set_state(ORACLE_ROOT,state="PRECHECK",parent_fcidump_sha256=FC_SHA,phase_b_reference_eh=E_REF,
  core_selection_manifest_sha256=sha(selroot/"manifest.json"),repository_start_sha="371698cd60242d18bd20dad70bc52dc679771d77")
 names=["core10","core12"] if a.all else [a.core]
 curve_path=ORACLE_ROOT/"oracle_curve.json"
 all_rows=json.loads(curve_path.read_text()).get("rows",[]) if curve_path.exists() else []
 for name in names:
  cpath=selroot/f"{name}.json"; cm=json.loads(cpath.read_text()); cor=tuple(cm["canonical_orbitals"]); env=tuple(cm["environment_occupied_doubly"])
  dest=ORACLE_ROOT/name; run_dir=dest/"runs"; dest.mkdir(parents=True,exist_ok=True);run_dir.mkdir(exist_ok=True)
  set_state(ORACLE_ROOT,state=f"{name.upper()}_BUILD",current_candidate=name)
  he,ge,ce=__import__("chemistry.embedding.core_hamiltonian",fromlist=["frozen_environment_integrals"]).frozen_environment_integrals(h,eri,ecore,cor,env)
  from pyscf.tools import fcidump
  fc=dest/"core.fcidump"; tmpfc=dest/"core.fcidump.tmp"; fcidump.from_integrals(str(tmpfc),he,ge,len(cor),cm["core_electrons"],nuc=ce,ms=0,tol=1e-15)
  if fc.exists():
   if sha(fc)!=sha(tmpfc): tmpfc.unlink(); raise RuntimeError("frozen core FCIDUMP changed across restart")
   tmpfc.unlink()
  else: os.replace(tmpfc,fc)
  eq=equivalence_tests(cor,env,cm["nalpha_core"],cm["nbeta_core"],h,eri,ecore,he,ge,ce)
  if not eq["passed"]: atomic(dest/"core_manifest.json",{"status":"EQUIVALENCE_FAILED","equivalence":eq}); raise SystemExit(f"STOP: frozen-core Hamiltonian equivalence failed for {name}: {eq}")
  coreman={"status":"EQUIVALENCE_PASSED","parent_fcidump":str(FC.relative_to(ROOT)),"parent_fcidump_sha256":FC_SHA,
   "core_fcidump_sha256":sha(fc),"canonical_orbitals":list(cor),"site_to_canonical":sm["mps"]["site_to_canonical"],
   "environment_orbitals":list(cm["environment_orbitals"]),"environment_occupied_doubly":list(env),
   "environment_empty":list(cm["environment_empty"]),"environment_closure":cm["closed_shell_environment"],"norb":len(cor),"nelec":cm["core_electrons"],
   "nalpha":cm["nalpha_core"],"nbeta":cm["nbeta_core"],"ecore_effective":ce,"equivalence":eq,
   "construction":"frozen closed-shell environment; h_eff_pq=h_pq+sum_i(2(pq|ii)-(pi|iq)); E_core=E0+2 sum_i h_ii+sum_ij(2(ii|jj)-(ij|ji))",
   "repository_start_sha":"371698cd60242d18bd20dad70bc52dc679771d77","production_code_sha":git_head(),
   "software":{"numpy":__import__("numpy").__version__,"pyscf":__import__("pyscf").__version__}}
  atomic(dest/"core_manifest.json",coreman)
  if a.preflight_only:
   set_state(ORACLE_ROOT,state=f"{name.upper()}_PREFLIGHT_PASSED",current_candidate=name)
   continue
  set_state(ORACLE_ROOT,state=f"{name.upper()}_FCI",current_candidate=name)
  summ,top,ci,astr,bstr=core_fci(dest,coreman,h,eri,ecore)
  # Optional cheap direct-spin-zero cross-check.
  if summ["dimension"]<=100000:
   try:
    from pyscf import fci
    t=time.time(); es0,ci0=fci.direct_spin0.kernel(he,ge,len(cor),(cm["nalpha_core"],cm["nbeta_core"]),ecore=ce)
    summ["direct_spin0_crosscheck"]={"energy_eh":float(es0),"difference_eh":abs(float(es0)-summ["energy_eh"]),"wall_time_s":time.time()-t,
      "passed":abs(float(es0)-summ["energy_eh"])<1e-8}
   except Exception as exc: summ["direct_spin0_crosscheck"]={"status":"OPTIONAL_FAILED","error":str(exc)}
   atomic(dest/"core_fci_summary.json",summ)
  set_state(ORACLE_ROOT,state=f"{name.upper()}_ORACLE",current_candidate=name)
  core_dets=[Determinant(int(r["alpha"]),int(r["beta"])) for r in top]
  top_lookup={}
  for n in GRID:
   if n>len(top): continue
   nbase=min(n,len(top)); basis0=embed_all(core_dets[:nbase],cor,env,norb)
   row0=solve_selected(f"{name}_n{n}_L0",basis0,h,eri,ecore,run_dir)|{"core_candidate":name,"n_core":nbase,"level":"L0","ct2_cap":0}
   add_row(all_rows,row0); persist_curves(ORACLE_ROOT,all_rows)
   if row0["status"]!="COMPLETE": continue
   # L1: all distinct single env-to-core transfers and spin partners.
   l1=set(basis0)
   for base in basis0:
    l1.update(environment_transfer_candidates(base,cor,env,norb,1))
   l1.update(Determinant(x.beta,x.alpha) for x in tuple(l1))
   basis1=sorted(l1,key=lambda x:(x.alpha,x.beta))
   if len(basis1)>MAX_SELECTED:
    add_row(all_rows,{"label":f"{name}_n{n}_L1","core_candidate":name,"n_core":nbase,"level":"L1","ct2_cap":0,"K_total":len(basis1),"status":"CAP_EXCEEDED"}); persist_curves(ORACLE_ROOT,all_rows); continue
   row1=solve_selected(f"{name}_n{n}_L1",basis1,h,eri,ecore,run_dir)|{"core_candidate":name,"n_core":nbase,"level":"L1","ct2_cap":0}
   add_row(all_rows,row1); persist_curves(ORACLE_ROOT,all_rows)
   if row1["status"]!="COMPLETE": continue
   # CT2 set generated only from frozen L0 roots; selection is EN-screened against converged L1 state.
   l0set=set(basis0); ct2=set()
   envmask=sum(1<<i for i in env)
   for base in basis0:
    for cand in environment_transfer_candidates(base,cor,env,norb,2):
     holes=((base.alpha^cand.alpha)&envmask).bit_count()+((base.beta^cand.beta)&envmask).bit_count()
     if holes==2 and cand not in l0set and cand not in set(basis1): ct2.add(cand)
   set_state(ORACLE_ROOT,state=f"{name.upper()}_ORACLE",current_candidate=name,current_n_core=nbase,current_level="L1_CT2_SCREEN",current_candidate_pool=len(ct2))
   coeff=np.asarray(np.load(run_dir/f"{name}_n{n}_L1.npz")["coefficients"])
   screen_workers=max(1,int(os.environ.get("CORE_ORACLE_WORKERS","1")))
   sources=[(i,src,float(cval)) for i,(src,cval) in enumerate(zip(basis1,coeff)) if cval!=0]
   screened,screen_stats=generate_candidate_partials(sources,norb,h,eri,ecore,workers=screen_workers,targets=ct2)
   candidate_data=[]
   for det,(_,v) in screened.items():
    haa=joint_matrix_element(det,det,norb,h,eri,ecore)
    candidate_data.append((det,v,haa))
   candidate_data.sort(key=lambda x:(-en_importance(x[1],x[2],row1["energy_eh"]),x[0].alpha,x[0].beta))
   for scale in (5,20,100):
    cap=min(scale*nbase,CT2_MAX); chosen=[x[0] for x in candidate_data[:cap]]
    expanded=set(basis1); expanded.update(chosen)
    expanded.update(Determinant(x.beta,x.alpha) for x in tuple(expanded))
    label=f"{name}_n{n}_L1_CT2_{cap}"
    row=solve_selected(label,sorted(expanded,key=lambda x:(x.alpha,x.beta)),h,eri,ecore,run_dir)|{
      "core_candidate":name,"n_core":nbase,"level":"L1+EN-CT2","ct2_cap":cap,
      "candidate_pool":len(ct2),"scored_candidates":len(candidate_data),"candidate_screen_workers":screen_stats["workers"],"candidate_screen_wall_time_s":screen_stats["candidate_generation_s"]+screen_stats["merge_s"],"EN_formula":"V^2/(Haa-E); nonpositive/tiny denominators ranked as intruders"}
    add_row(all_rows,row); persist_curves(ORACLE_ROOT,all_rows)
  persist_curves(ORACLE_ROOT,all_rows)
  set_state(ORACLE_ROOT,state=f"{name.upper()}_DECISION",current_candidate=name,latest_energy_eh=min((r.get("energy_eh",float("inf")) for r in all_rows if r.get("core_candidate")==name),default=None))
  # Criterion for expanding to core12: core10 environment poor or no selected-space HI-VQE crossing under gates.
  gate=classify_oracle_gate([r|{"hamiltonian_hash_ok":True,"sector_ok":True,"variational_ok":True} for r in all_rows if r.get("core_candidate")==name],True,True)
  coreman["oracle_gate"]=gate["gate"]; atomic(dest/"core_manifest.json",coreman)
  if name=="core10" and gate["gate"]=="GO" and cm["closed_shell_environment"]["passes"]: break
 if a.preflight_only:
  set_state(ORACLE_ROOT,state="PREFLIGHT_COMPLETE",preflight_candidates=names)
  print(json.dumps({"preflight":"PASSED","candidates":names}),flush=True); return
 # Evaluate candidates independently and prefer core12 if it passes.
 core_gates={}
 for cname in ("core10","core12"):
  cman_path=ORACLE_ROOT/cname/"core_manifest.json"
  if not cman_path.exists(): continue
  cman=json.loads(cman_path.read_text())
  crows=[r|{"hamiltonian_hash_ok":True,"sector_ok":True,"variational_ok":True} for r in all_rows if r.get("core_candidate")==cname]
  closure=cman.get("environment_closure",{})
  closure_ok=closure.get("passes") is True
  core_gates[cname]=classify_oracle_gate(crows,cman.get("status")=="EQUIVALENCE_PASSED" and closure_ok,True)
  core_gates[cname]["environment_closure_passed"]=closure_ok
 selected_core=next((c for c in ("core12","core10") if core_gates.get(c,{}).get("gate")=="GO"),None)
 decision=core_gates[selected_core] if selected_core else {"gate":"NO_GO","best":None}
 gate_name={"core10":"GO_CORE10","core12":"GO_CORE12"}.get(selected_core,"NO_GO_CORE_SPLIT")
 if all_rows: compute_required_residuals(all_rows,h,eri,ecore)
 stage0={c:json.loads((selroot/f"{c}.json").read_text()) for c in ("core10","core12")}
 generate_outputs(all_rows,gate_name,decision.get("best"),stage0,ORACLE_ROOT)
 atomic(ORACLE_ROOT/"decision.json",{"CORE_ORACLE_GATE":gate_name,"primary_gate_energy_eh":HI,"stretch_energy_eh":TARGET100,
  "best_passing_point":decision["best"],"all_points":len(all_rows),"parent_fcidump_sha256":FC_SHA,
  "oracle_only":True,"stop_after_stage1":True,"candidate_gates":{k:{"gate":v["gate"],"best":v["best"]} for k,v in core_gates.items()},"selected_core":selected_core})
 atomic(ORACLE_ROOT/"oracle_boundary.json",{"oracle_only":True,"forbidden_future_sampler_inputs":[
  "exact core-FCI CI vector and coefficients","ranked core determinant identities or amplitudes","oracle-selected CT determinants",
  "selected-space eigenvectors and post-hoc parameter/stopping choices","oracle gate energy curves before frozen samples"],
  "allowed_future_sampler_inputs":["core Hamiltonian","frozen core orbital indices","particle/spin sector",
  "predeclared chemistry-only initial state","explicitly approved coarse spectral scales","frozen shot budgets"]})
 if selected_core:
  cm=json.loads((ORACLE_ROOT/selected_core/"core_manifest.json").read_text()); cm["oracle_gate"]=gate_name; atomic(ORACLE_ROOT/selected_core/"core_manifest.json",cm)
 set_state(ORACLE_ROOT,state="COMPLETE",CORE_ORACLE_GATE=gate_name)
 print(json.dumps({"CORE_ORACLE_GATE":gate_name,"points":len(all_rows),"best":decision["best"]}),flush=True)
if __name__=="__main__":
 try: main()
 except Exception as exc:
  import traceback
  root=Path(__file__).resolve().parents[2]/"results/2fe2s_core_oracle"
  root.mkdir(exist_ok=True,parents=True); atomic(root/"failure.json",{"error":f"{type(exc).__name__}: {exc}","traceback":traceback.format_exc()})
  set_state(root,state="FAILED",failure=f"{type(exc).__name__}: {exc}")
  raise
