"""Reconstruct variational coefficients for frozen final spaces only."""
from __future__ import annotations
import argparse, hashlib, json, platform, subprocess, sys, time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2]; sys.path.insert(0,str(ROOT))
from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.dynamic_sci import build_sparse_hamiltonian, solve_sparse_ground_state
from scripts.qat_phase_b2.run_phase_b2 import load_integrals
from chemistry.budget_sqd.fixed_budget import ordered_determinant_hash
FINALS={'G128_K10':'results/qat_phase_b7_2fe2s/b6_reference/k10/s1_g128_k10000_determinants.json','C5_K10':'results/qat_phase_b7_2fe2s/server_results/C5_DICE_TRAINING_ATTRIBUTION_seed0_determinants.json','C4_K10':'results/qat_phase_b7_2fe2s/server_results/C4_ASCI_CIPSI_seed0_determinants.json'}
def load(rel):
 d=json.loads((ROOT/rel).read_text()); return [Determinant(int(x['alpha']),int(x['beta'])) for x in d['determinants']]
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 ap=argparse.ArgumentParser(); ap.add_argument('--output-dir',type=Path,default=ROOT/'results/qat_phase_b8_2fe2s/final_coefficients'); ap.add_argument('--names',nargs='+',default=list(FINALS)); args=ap.parse_args(); out=(args.output_dir if args.output_dir.is_absolute() else ROOT/args.output); out.mkdir(parents=True,exist_ok=True); h1e,eri,ecore=load_integrals(); meta={}; arrays={}; started=time.perf_counter()
 for name in args.names:
  dets=load(FINALS[name]); matrix,stats=build_sparse_hamiltonian(dets,20,h1e,eri,ecore,(15,15)); energy,c,residual=solve_sparse_ground_state(matrix); c=np.asarray(c,dtype=float); arrays[name]=c; meta[name]={'count':len(dets),'basis_hash':ordered_determinant_hash(dets),'energy_Eh':float(np.dot(c,matrix@c)),'residual_norm':float(residual),'matrix_build_s':float(stats.wall_time_s),'elapsed_s':time.perf_counter()-started}; print(json.dumps({'name':name,**meta[name]}),flush=True)
 np.savez_compressed(out/'B8_FINAL_COEFFICIENTS.npz',**arrays); payload={'schema_version':1,'status':'B8_FINAL_COEFFICIENTS_RECONSTRUCTED','spaces':meta,'archive':'results/qat_phase_b8_2fe2s/final_coefficients/B8_FINAL_COEFFICIENTS.npz','archive_sha256':sha(out/'B8_FINAL_COEFFICIENTS.npz'),'method':'exact project sparse Hamiltonian plus eigsh on frozen determinant manifests','provider_calls':0,'emulator_hqc':0,'physical_hqc':0,'source_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()}; (out/'B8_FINAL_COEFFICIENTS.json').write_text(json.dumps(payload,indent=2,sort_keys=True)+'\n')
if __name__=='__main__': main()
