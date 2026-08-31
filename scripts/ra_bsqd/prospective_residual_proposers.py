"""Prospective residual proposers using only a frozen classical core."""
from __future__ import annotations
import argparse, hashlib, json, time
from pathlib import Path
import numpy as np
from pyscf.tools import fcidump
from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.dynamic_sci import _diagonal, connected_determinants, joint_matrix_element
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix

def main() -> int:
    ap=argparse.ArgumentParser(); ap.add_argument("--core",type=Path,required=True); ap.add_argument("--fcidump",type=Path,required=True); ap.add_argument("--h1",type=Path,required=True); ap.add_argument("--eri",type=Path,required=True); ap.add_argument("--output",type=Path,required=True); ap.add_argument("--candidate-cap",type=int,default=5000); ap.add_argument("--seed",type=int,default=20260826); args=ap.parse_args(); started=time.perf_counter()
    core_payload=json.loads(args.core.read_text()); core=[Determinant(int(x["alpha"]),int(x["beta"])) for x in core_payload["determinants"]]; c=np.asarray(core_payload["coefficients"],float); inp=fcidump.read(str(args.fcidump),verbose=0); h1=np.load(args.h1); eri=np.load(args.eri); norb=h1.shape[0]; sector=(core[0].alpha.bit_count(),core[0].beta.bit_count()); ecore=float(inp.get("ECORE",0.0))
    Hcc=build_hamiltonian_matrix(core,norb,h1,eri,ecore,nelec=sector); core_energy=float(np.linalg.eigvalsh(Hcc)[0]); vals,vecs=np.linalg.eigh(Hcc); c_core=vecs[:,0]
    # Candidate generation reads only core determinants, core coefficients, and integrals.
    generation_started=time.perf_counter(); candidates=set(); g={}; max_score={}
    for i,source in enumerate(core):
        for target in connected_determinants(source,norb):
            if target in core: continue
            hij=joint_matrix_element(source,target,norb,h1,eri,ecore); candidates.add(target); g[target]=g.get(target,0.0)+hij*float(c_core[i]); max_score[target]=max(max_score.get(target,0.0),abs(hij*float(c_core[i])))
    generation_seconds=time.perf_counter()-generation_started
    ordered=list(candidates); diag={d:float(_diagonal(d,norb,h1,eri,ecore)) for d in ordered}
    en_score={d:(g[d]**2/max(abs(core_energy-diag[d]),1e-8)) for d in ordered}; asci_score={d:abs(g[d]) for d in ordered}; rng=np.random.default_rng(args.seed); random_order=rng.permutation(len(ordered))
    methods={"multireference_en_pt2":sorted(ordered,key=lambda d:(-en_score[d],d.alpha,d.beta)),"hci_max_hc":sorted(ordered,key=lambda d:(-max_score[d],d.alpha,d.beta)),"asci_approx":sorted(ordered,key=lambda d:(-asci_score[d],d.alpha,d.beta)),"random_connected":[ordered[int(i)] for i in random_order]}
    budgets=[b for b in (100,250,500,1000) if b<=min(args.candidate_cap,len(ordered))]; results={}
    for name,order in methods.items():
        rows=[]
        for budget in budgets:
            selected=order[:budget]; H=build_hamiltonian_matrix(core+selected,norb,h1,eri,ecore,nelec=sector); energy=float(np.linalg.eigvalsh(H)[0]); rows.append({"budget":budget,"novel_determinants":len(set(selected)-set(core)),"energy_eh":energy,"delta_energy_vs_core_eh":energy-core_energy,"mha_gain_vs_core":(core_energy-energy)*1000})
        results[name]=rows
    payload={"status":"PASS","gate":"PROSPECTIVE_RESIDUAL_GENERATION","method":"core_only_connected_single_double_proposers","core_sha256":core_payload["core_sha256"],"core_k":len(core),"candidate_pool_size":len(ordered),"candidate_cap":args.candidate_cap,"candidate_generation_used_full_tail":False,"fcidump_sha256":hashlib.sha256(args.fcidump.read_bytes()).hexdigest(),"budgets":budgets,"core_energy_eh":core_energy,"proposals":results,"proposal_determinants":{"%s_%d"%(name,b):[{"alpha":d.alpha,"beta":d.beta} for d in order[:b]] for name,order in methods.items() for b in budgets},"candidate_generation_wall_seconds":generation_seconds,"wall_seconds":time.perf_counter()-started,"seed":args.seed,"resource_ledger":{"provider_calls":0,"emulator_hqc":0,"physical_hqc":0}}
    args.output.parent.mkdir(parents=True,exist_ok=True); args.output.write_text(json.dumps(payload,indent=2,sort_keys=True)+"\n"); print(json.dumps(payload,indent=2,sort_keys=True)); return 0
if __name__ == "__main__": raise SystemExit(main())
