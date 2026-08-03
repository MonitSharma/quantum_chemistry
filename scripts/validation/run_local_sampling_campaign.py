"""Run the non-submitting ideal/noisy local sampling and frozen S-CORE ablation."""
from __future__ import annotations
import argparse, json, time
from pathlib import Path
import sys
import numpy as np
ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
from chemistry.budget_sqd.system import CanonicalSystem
from chemistry.budget_sqd.build_circuit_pool import build_circuit_pool
from chemistry.budget_sqd.local_sampling import sample_pool
from chemistry.budget_sqd.sample_schema import analyze_samples
from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.augmentation_benchmark import augment, evaluate_augmentation, evaluate_strict_augmentation, select_novel
from chemistry.budget_sqd.matched_proposal_baselines import generate_diagonal_connected_proposals, generate_uniform_proposals
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace

OUT=Path("results/budget_sqd_2fe2s")

def _dets(stream):
    rows = stream["samples"] if isinstance(stream, dict) else stream
    return [Determinant.from_sqd_convention(np.asarray(row, dtype=bool)) for row in rows]

def _raw_alpha_beta(stream):
    return np.asarray([d.to_bool_array(20) for d in _dets(stream)], dtype=bool)

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--system",default="results/fe2s2_classical/fe2s2_40q_rhf_basis.npz"); ap.add_argument("--shots",type=int,default=10); ap.add_argument("--noise",type=float,default=0.05); args=ap.parse_args()
    OUT.mkdir(parents=True,exist_ok=True); system=CanonicalSystem.load(args.system); pool=build_circuit_pool()
    ideal=sample_pool(pool,args.shots,41,0.0,system.sha256); noisy=sample_pool(pool,args.shots,1041,args.noise,system.sha256)
    analyses=[]
    for mode, streams in (("ideal",ideal),("noisy",noisy)):
        for s in streams:
            a=analyze_samples(s, classical_sets={}); a.update({"mode":mode,"candidate_id":s["circuit_hash"],"backend":s["backend"],"raw_data_hash":s["raw_data_hash"]}); analyses.append(a)
    payload={"schema_version":1,"system_hash":system.sha256,"shots_per_circuit":args.shots,"noise_bit_flip_probability":args.noise,"submitted_jobs":0,"streams":analyses}
    (OUT/"local_sampling_results.json").write_text(json.dumps(payload,indent=2)+"\n")

    # One frozen S-CORE iteration, with raw, particle-postselected, and recovered
    # supports reported separately.  The addon is optional but installed in WSL.
    s=np.concatenate([np.asarray(x["samples"], dtype=bool) for x in noisy],axis=0); all_dets=_dets(s); valid=[d for d in all_dets if d.is_valid(15,15)]
    score={"status":"unavailable","iterations":1,"raw_unique":len(set(all_dets)),"particle_postselected_unique":len(set(valid))}
    if valid:
        valid_basis=list(dict.fromkeys(valid));
        if valid_basis[0].is_valid(*system.nelec):
            try:
                score["particle_postselected_energy_Eh"]=float(solve_exact_joint_subspace(valid_basis,system.h1e,system.eri,system.ecore,system.nelec).variational_energy)
            except Exception as exc: score["particle_postselected_energy_error"]=f"{type(exc).__name__}: {exc}"
    try:
        from chemistry.sqd.sqd_recovery import score_recovery
        t=time.perf_counter(); e,hist,dim=score_recovery(_raw_alpha_beta(s),system.h1e,system.eri,20,system.nelec,system.ecore,n_iter=1,seed=0,initialization="hf",determinant_cap=2000)
        score.update({"status":"ok","one_iteration":{"energy_Eh":float(e),"energy_history_Eh":[float(x) for x in hist],"recovered_cartesian_dimension":int(dim)},"wall_time_s":time.perf_counter()-t})
        e3,hist3,dim3=score_recovery(_raw_alpha_beta(s),system.h1e,system.eri,20,system.nelec,system.ecore,n_iter=3,seed=0,initialization="hf",determinant_cap=2000)
        score["multi_iteration_ablation"]={"iterations":3,"energy_Eh":float(e3),"energy_history_Eh":[float(x) for x in hist3],"recovered_cartesian_dimension":int(dim3)}
    except Exception as exc:
        score["error"]=f"{type(exc).__name__}: {exc}"
    (OUT/"score_ablation.json").write_text(json.dumps(score,indent=2)+"\n")

    # Matched exact-joint augmentation at K=100.  The anchor is frozen from the
    # diagonal-connected baseline; candidates are ranked in their fixed generator order.
    common=dict(norb=20,nelec=system.nelec,h1e=system.h1e,eri=system.eri,ecore=system.ecore)
    anchor_prop=generate_diagonal_connected_proposals(k_max=100,**common); anchor_full=[x.determinant for x in anchor_prop.items]
    classical=generate_uniform_proposals(norb=20,nelec=system.nelec,k_max=100,seed=9001).items
    classical=[x.determinant for x in classical]
    q_raw=list(dict.fromkeys(d for d in all_dets if d.is_valid(15,15)))
    q_score=q_raw
    # Recovery is an ablation; the qiskit-addon output is not currently exposed as
    # ordered determinants, so raw and recovered energy are kept separate.
    out=[]
    strict_out=[]
    for r in (1,2,5,10,20,50):
        anchor=anchor_full[:100-r]
        qadd=augment(anchor,q_raw,r,fallback=classical,mode="diagnostic_with_fallback")
        cadd=augment(anchor,classical,r,fallback=q_raw,mode="diagnostic_with_fallback")
        row=evaluate_augmentation(anchor,qadd,cadd,r,system.h1e,system.eri,system.ecore,system.nelec)
        row.update({"target_K":100,"quantum_source":"noisy_raw_valid_with_uniform_fallback","classical_source":"uniform_seed_9001","fallback_used":True}); out.append(row)
        strict_q=evaluate_strict_augmentation(anchor,q_raw,r,system.h1e,system.eri,system.ecore,system.nelec,proposal_source="noisy_raw_valid",anchor_method="diagonal_connected")
        strict_q.update({"target_K":100,"quantum_stream":"noisy","postselection":"particle_sector","s_core_status":"not_applied"})
        strict_out.append(strict_q)
    (OUT/"augmentation_diagnostic_with_fallback.json").write_text(json.dumps({"schema_version":1,"mode":"diagnostic_with_fallback","K":100,"rows":out,"submitted_jobs":0},indent=2)+"\n")
    (OUT/"strict_no_fallback_augmentation.json").write_text(json.dumps({"schema_version":1,"mode":"strict_primary","K":100,"rows":strict_out,"submitted_jobs":0},indent=2)+"\n")
    (OUT/"strict_no_fallback_augmentation.md").write_text("# Strict no-fallback augmentation\n\nRows with insufficient novel quantum support are reported as `support_shortfall`; no determinant padding is used. The prior fallback campaign is retained separately as `augmentation_diagnostic_with_fallback.json`.\n")

if __name__=="__main__": main()
