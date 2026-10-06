#!/usr/bin/env python3
"""Read-only Stage-0 diagnostics from a replay-certified Block2 MPS."""
from __future__ import annotations
import argparse,csv,hashlib,importlib.metadata,json,os,shutil,sys,time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from chemistry.embedding.core_hamiltonian import choose_closed_shell_environment,inverse_permutation,number_covariance_proxy,site_matrix_to_canonical,site_tensor4_to_canonical,single_orbital_entropy,single_orbital_probabilities
FC=ROOT/"results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
FC_SHA="bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7"
PHASEB_SHA="1afb972c2f3b8e255e9f55b8a9d095b30705511b1497741e9117817b39e2f347"
ORDER=[3,2,18,17,19,16,12,13,9,10,8,5,4,6,7,1,14,11,0,15]
E_REF=-116.60560912042881

def sha(path):
 h=hashlib.sha256()
 with open(path,"rb") as f:
  for b in iter(lambda:f.read(1048576),b""): h.update(b)
 return h.hexdigest()
def fingerprint(path,tag="KET_BEST"):
 p=Path(path); files=sorted(p.glob(f"F.MPS.{tag}.*"))+sorted(p.glob(f"F.MPS.INFO.{tag}.*"))
 info=p/f"{tag}-mps_info.bin"
 if info.exists(): files.append(info)
 if not files: raise RuntimeError(f"no MPS {tag} found in {p}")
 h=hashlib.sha256()
 for f in files: h.update(f.name.encode()); h.update(f.read_bytes())
 return h.hexdigest(),len(files),sum(f.stat().st_size for f in files)
def write_csv(path,rows,fields):
 with open(path,"w",newline="") as f:
  w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(rows)
def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--out",default="results/2fe2s_core_selection")
 ap.add_argument("--threads",type=int,default=18)
 a=ap.parse_args(); started=time.time(); out=(ROOT/a.out).resolve(); out.mkdir(parents=True,exist_ok=True)
 if sha(FC)!=FC_SHA: raise SystemExit("ABORT: canonical FCIDUMP hash mismatch")
 m2=ROOT/"results/2fe2s_dmrg_m2000_production"; source=m2/"replay_best"
 cert=json.loads((m2/"replay_certification.json").read_text()); replay=cert["checkpoints"]["KET_BEST"]
 if not cert.get("passed") or not replay.get("passed") or abs(float(replay["replayed_energy_eh"])+116.60554090347244)>1e-10: raise SystemExit("ABORT: M=2000 replay certificate failed")
 cfg=json.loads((m2/"configuration.json").read_text())
 if cfg["fcidump_sha256"]!=FC_SHA or cfg["ordering_indices"]!=ORDER: raise SystemExit("ABORT: MPS parent/order mismatch")
 fp,nfiles,nbytes=fingerprint(source)
 c4=json.loads((ROOT/"results/2fe2s_dmrg_m4000_production/configuration.json").read_text())
 if fp!=c4.get("source_mps_fingerprint"): raise SystemExit("ABORT: retained MPS differs from M=4000 seed fingerprint")
 work=out/"mps_work"
 if work.exists():
  oldfp,_,_=fingerprint(work)
  if oldfp!=fp: raise SystemExit("ABORT: existing analysis MPS copy has different fingerprint")
 else: shutil.copytree(source,work)
 if fingerprint(work)[0]!=fp: raise SystemExit("ABORT: copied MPS fingerprint mismatch")
 from pyblock2.driver.core import DMRGDriver,SymmetryTypes
 d=DMRGDriver(scratch=str(work),symm_type=SymmetryTypes.SU2,n_threads=a.threads,stack_mem=8000000000)
 try:
  d.read_fcidump(filename=str(FC),pg="c1",iprint=0)
  hs=np.asarray(d.h1e); gs=d.unpack_g2e(d.g2e,n_sites=int(d.n_sites))
  order=np.asarray(d.orbital_reordering(hs,gs,method="fiedler"),dtype=int).tolist()
  if order!=ORDER: raise SystemExit(f"ABORT: Fiedler ordering mismatch: {order}")
  if (int(d.n_sites),int(d.n_elec),int(d.spin))!=(20,30,0): raise SystemExit("ABORT: parent sector mismatch")
  syms=[int(x) for x in d.orb_sym] if d.orb_sym is not None else None
  if syms is not None: syms=[syms[i] for i in order]
  d.initialize_system(n_sites=20,n_elec=30,spin=0,orb_sym=syms)
  ket=d.load_mps("KET_BEST",nroots=1); d.fix_restarting_mps(ket)
  print("STAGE0: computing retained-state 1-RDM",flush=True)
  p1s=np.real_if_close(np.asarray(d.get_1pdm(ket)),tol=1000)
  print("STAGE0: computing retained-state 2-RDM",flush=True)
  p2s=np.real_if_close(np.asarray(d.get_2pdm(ket)),tol=1000)
  np.savez_compressed(out/"rdm_cache.npz",p1_site=p1s,p2_site=p2s)
  print("STAGE0: RDMs saved; validating true-MI API",flush=True)
  if np.iscomplexobj(p1s) or np.iscomplexobj(p2s): raise SystemExit("ABORT: unexpected complex RDM")
  p1s=np.asarray(p1s,dtype=float); p2s=np.asarray(p2s,dtype=float)
  if p1s.shape!=(20,20) or p2s.shape!=(20,20,20,20): raise SystemExit(f"ABORT: RDM shapes {p1s.shape},{p2s.shape}")
  if abs(np.trace(p1s)-30)>1e-6: raise SystemExit(f"ABORT: 1-RDM trace {np.trace(p1s)} != 30")
  mi=None; api_status="Block2 true-MI NPDM attempt failed; retained-state covariance fallback"
  try:
   m=np.asarray(d.get_orbital_interaction_matrix(ket,use_npdm=True,iprint=0),dtype=float)
   if m.shape!=(20,20) or not np.all(np.isfinite(m)): raise ValueError("shape/nonfinite")
   if not np.allclose(m,m.T,atol=1e-8): raise ValueError("not symmetric")
   if np.min(m)<-1e-8: raise ValueError("negative MI")
   if np.max(np.abs(np.diag(m)))>1e-8: raise ValueError("nonzero diagonal")
   mi=m; np.save(out/"true_mutual_information.npy",m); api_status="Block2 get_orbital_interaction_matrix(use_npdm=True); symmetry, positivity and zero diagonal validated"
  except Exception as e: api_status+=f" ({type(e).__name__}: {e})"
 finally: d.finalize()
 site_to_can=list(map(int,order))
 gamma=site_matrix_to_canonical(p1s,site_to_can)
 gamma=(gamma+gamma.T)/2
 p2=site_tensor4_to_canonical(p2s,site_to_can)
 occ=np.diag(gamma)
 if np.min(occ)<-1e-7 or np.max(occ)>2+1e-7: raise SystemExit("ABORT: occupations outside [0,2]")
 double=np.array([float(p2[i,i,i,i])/2 for i in range(20)])
 probs=[single_orbital_probabilities(occ[i],double[i]) for i in range(20)]
 entropy=np.array([single_orbital_entropy(occ[i],double[i]) for i in range(20)])
 metric="true_mutual_information" if mi is not None else "number_covariance_proxy"
 pair=site_matrix_to_canonical(mi,site_to_can) if mi is not None else number_covariance_proxy(gamma,p2)
 if not np.all(np.isfinite(pair)) or not np.allclose(pair,pair.T,atol=1e-8): raise SystemExit("ABORT: invalid pair metric")
 if mi is None: np.fill_diagonal(pair,0.)
 eig,vec=np.linalg.eigh(gamma); idx=np.argsort(eig)[::-1]; eig=eig[idx]; vec=vec[:,idx]
 np.save(out/"natural_orbital_rotation.npy",vec); np.save(out/"interaction_proxy.npy",pair)
 pairimp=pair.sum(axis=1); rank=sorted(range(20),key=lambda i:(-entropy[i],-pairimp[i],-abs(occ[i]-1),i))
 core10=sorted(rank[:10]); core12=sorted(rank[:12])
 c10=choose_closed_shell_environment(occ,core10); c12=choose_closed_shell_environment(occ,core12)
 rows=[]
 for i in range(20):
  rows.append({"canonical_orbital":i,"mps_site":inverse_permutation(site_to_can)[i],"occupation":float(occ[i]),"double_occupancy":float(double[i]),
   "p0":probs[i][0],"p_alpha":probs[i][1],"p_beta":probs[i][2],"p2":probs[i][3],"entropy_nats":float(entropy[i]),
   "pair_importance":float(pairimp[i]),"core10":i in core10,"core12":i in core12,"chemical_label":"unverified"})
 write_csv(out/"canonical_orbital_occupations.csv",[{"canonical_orbital":i,"mps_site":inverse_permutation(site_to_can)[i],"occupation":float(occ[i])} for i in range(20)],["canonical_orbital","mps_site","occupation"])
 write_csv(out/"single_orbital_entropies.csv",rows,list(rows[0]))
 write_csv(out/"natural_occupations.csv",[{"rank":i,"natural_occupation":float(x)} for i,x in enumerate(eig)],["rank","natural_occupation"])
 write_csv(out/"interaction_proxy.csv",[{"orbital_i":i,"orbital_j":j,"metric":float(pair[i,j]),"interaction_metric":metric} for i in range(20) for j in range(20)],["orbital_i","orbital_j","metric","interaction_metric"])
 def save_core(label,c):
  selected=set(c.core_orbitals); cross=sum(pair[i,j] for i in selected for j in range(20) if j not in selected)
  data={"candidate":label,"selection_rule":"top-k canonical single-orbital entropy; ties: pair row importance, |n-1|, then canonical index. No Davidson amplitudes used.",
   "canonical_orbitals":list(c.core_orbitals),"definition_sha256":hashlib.sha256(json.dumps(list(c.core_orbitals),separators=(",",":")).encode()).hexdigest(),
   "environment_orbitals":list(c.environment_orbitals),"environment_occupied_doubly":list(c.environment_occupied),"environment_empty":list(c.environment_empty),
   "nalpha_core":c.nalpha_core,"nbeta_core":c.nbeta_core,"core_electrons":c.nalpha_core+c.nbeta_core,
   "closed_shell_environment":{"max_abs_occupation_deviation":c.max_environment_deviation,"rms_occupation_deviation":c.rms_environment_deviation,
   "squared_deviation":c.squared_deviation,"threshold":0.25,"passes":c.max_environment_deviation<=0.25},
   "boundary_pair_metric_sum":float(cross),"interaction_metric":metric}
  (out/f"{label}.json").write_text(json.dumps(data,indent=2)+"\n"); return data
 d10=save_core("core10",c10); d12=save_core("core12",c12)
 import matplotlib
 matplotlib.use("Agg")
 import matplotlib.pyplot as plt
 figs=out/"figures"; figs.mkdir(exist_ok=True)
 colors=["#dd8452" if i in core10 else "#4c72b0" if i in core12 else "#999999" for i in range(20)]
 plt.figure(figsize=(10,4)); plt.bar(range(20),entropy,color=colors); plt.xticks(range(20)); plt.xlabel("Canonical orbital"); plt.ylabel("Single-orbital entropy (nats)"); plt.title("M=2000 retained MPS: single-orbital entropy (core10 orange; extra core12 blue)"); plt.tight_layout(); plt.savefig(figs/"single_orbital_entropy.png",dpi=180); plt.close()
 plt.figure(figsize=(10,4)); plt.bar(range(20),occ,color=colors); plt.axhline(1,color="black",lw=.8); plt.xticks(range(20)); plt.xlabel("Canonical orbital"); plt.ylabel("Canonical occupation"); plt.title("M=2000 retained MPS: canonical occupations (core10 orange; extra core12 blue)"); plt.tight_layout(); plt.savefig(figs/"canonical_occupations.png",dpi=180); plt.close()
 plt.figure(figsize=(7,6)); plt.imshow(pair,origin="lower",cmap="magma"); plt.colorbar(label=metric.replace("_"," ")); plt.xticks(range(20)); plt.yticks(range(20)); plt.xlabel("Canonical orbital"); plt.ylabel("Canonical orbital"); plt.title("M=2000 retained MPS: "+("true mutual information" if mi is not None else "number covariance proxy")); plt.tight_layout(); plt.savefig(figs/"pair_metric_heatmap.png",dpi=180); plt.close()
 mps={"checkpoint":"M=2000 KET_BEST","direct_energy_eh":float(replay["replayed_energy_eh"]),"replay_passed":True,"replay_certification":str(m2/"replay_certification.json"),
  "fingerprint_sha256":fp,"file_count":nfiles,"bytes":nbytes,"analysis_copy":str(work.relative_to(ROOT)),"site_to_canonical":site_to_can,"canonical_to_site":inverse_permutation(site_to_can),"matches_M4000_source_fingerprint":True}
 (out/"mps_source.json").write_text(json.dumps(mps,indent=2)+"\n")
 manifest={"stage":"0","status":"COMPLETE","elapsed_s":time.time()-started,"repository_start_sha":"371698cd60242d18bd20dad70bc52dc679771d77",
  "fcidump_path":str(FC.relative_to(ROOT)),"fcidump_sha256":FC_SHA,"sector":{"norb":20,"nelec":30,"nalpha":15,"nbeta":15,"ms2":0,"dimension":240374016},
  "full_space_reference":{"energy_eh":E_REF,"residual_eh":9.864908781775731e-8,"vector_sha256":PHASEB_SHA,"used_for_selection":False},
  "mps":mps,"interaction_metric":metric,"interaction_api_status":api_status,"threads":a.threads,"numa":"physical CPUs 0-17; NUMA node 0",
  "software":{"block2":importlib.metadata.version("block2"),"numpy":importlib.metadata.version("numpy"),"scipy":importlib.metadata.version("scipy"),"pyscf":importlib.metadata.version("pyscf")},
  "core10_sha256":d10["definition_sha256"],"core12_sha256":d12["definition_sha256"]}
 (out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
 report=["# 2Fe-2S retained-MPS orbital diagnostics","",
  "All Stage-0 quantities use the replay-certified M=2000 KET_BEST. No DMRG optimization was run. Indices are zero-based canonical FCIDUMP indices.",
  "",f"- Parent FCIDUMP SHA-256: {FC_SHA}",f"- MPS fingerprint: {fp}; replay energy {replay['replayed_energy_eh']:.14f} Eh.",
  f"- Fiedler site-to-canonical order: {site_to_can}.",f"- Pair metric: {metric}. {api_status}",
  "- Chemical labels: no verified canonical orbital mapping was located; the candidates are entanglement-selected correlated cores.","",
  "| Candidate | Canonical orbitals | Core electrons (alpha,beta) | Doubly occupied environment | Max |n-o| | RMS |n-o| | Environment gate |","|---|---|---:|---|---:|---:|---|",
  f"| core10 | {core10} | ({c10.nalpha_core},{c10.nbeta_core}) | {list(c10.environment_occupied)} | {c10.max_environment_deviation:.4f} | {c10.rms_environment_deviation:.4f} | {'pass' if c10.max_environment_deviation<=.25 else 'fail'} |",
  f"| core12 | {core12} | ({c12.nalpha_core},{c12.nbeta_core}) | {list(c12.environment_occupied)} | {c12.max_environment_deviation:.4f} | {c12.rms_environment_deviation:.4f} | {'pass' if c12.max_environment_deviation<=.25 else 'fail'} |","",
  "| Orbital | n_i | s_i (nats) | Pair importance | Core10 | Core12 |","|---:|---:|---:|---:|:---:|:---:|"]
 for r in rows: report.append(f"| {r['canonical_orbital']} | {r['occupation']:.6f} | {r['entropy_nats']:.6f} | {r['pair_importance']:.6g} | {'yes' if r['core10'] else ''} | {'yes' if r['core12'] else ''} |")
 report+=["","Figures: single_orbital_entropy.png, canonical_occupations.png, pair_metric_heatmap.png."]
 (out/"report.md").write_text("\n".join(report)+"\n")
 print(json.dumps({"stage":"STAGE0_COMPLETE","core10":core10,"core12":core12,"core10_closed":c10.max_environment_deviation<=.25,
  "core12_closed":c12.max_environment_deviation<=.25,"pair_metric":metric,"api_status":api_status,"elapsed_s":time.time()-started}),flush=True)
if __name__=="__main__": main()
