"""Generate the requested publication-oriented phase-three figures."""
from __future__ import annotations
import json, sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/"results"/"budget_sqd_2fe2s"
FIG=OUT/"figures"
FIG.mkdir(parents=True,exist_ok=True)
def load(n): return json.loads((OUT/n).read_text(encoding="utf-8"))
def save(name,title,x,y,xlabel,ylabel):
    fig,ax=plt.subplots(figsize=(6.4,4.2)); ax.plot(x,y,"o-",lw=1.6); ax.set_title(title); ax.set_xlabel(xlabel); ax.set_ylabel(ylabel); ax.grid(alpha=.25); fig.tight_layout(); fig.savefig(FIG/name,dpi=180); plt.close(fig)
def main():
    classical=load("matched_classical_continuations_v3.json")["rows"]; q=load("fixed_budget_quantum_reanalysis.json")["rows"]; p3=load("helios_1e_phase3_jobs.json")["jobs"]; scaling=load("shot_scaling_analysis_v2.json")["rows"]; overlap=load("support_overlap_analysis_v2.json")["rows"]; validity=load("invalid_sector_analysis_v2.json")["deviation_rows"]; asci=load("asci_convergence_study.json")["rows"]
    rows=sorted([r for r in classical if r["family"]=="common_asci_anchor" and r["method"]=="hf_coupling" and int(r["K"])==100],key=lambda r:int(r["r"])); save("01_classical_continuation_gain_vs_r.png","Classical continuation gain vs r",[int(r["r"]) for r in rows],[float(r["gain_Eh"]) for r in rows],"r","gain (Eh)")
    qr=[r for r in q if r.get("primary_valid") and r["candidate_id"]=="generation_2_hybrid_angle_3" and r["anchor_family"]=="common_asci_anchor" and int(r["K"])==100 and int(r["r"])==10]; save("02_corrected_quantum_gain_by_job.png","Corrected fixed-budget gain by job",list(range(1,len(qr)+1)),[float(r["quantum_gain_Eh"]) for r in qr],"job index","quantum gain (Eh)")
    save("03_excess_gain_strongest_classical.png","Excess gain vs strongest classical",list(range(1,len(qr)+1)),[float(r["excess_gain_Eh"]) for r in qr],"job index","excess gain (Eh)")
    save("04_gain_distribution_jobs.png","Gain distribution across jobs",list(range(1,len(qr)+1)),[float(r["quantum_gain_Eh"]) for r in qr],"job index","gain (Eh)")
    for K in (100,250,500,1000):
        rr=[r for r in q if r.get("primary_valid") and r["candidate_id"]=="generation_2_hybrid_angle_3" and r["anchor_family"]=="common_asci_anchor" and int(r["K"])==K and int(r["r"])==10]; save(f"05_result_vs_K_{K}.png",f"Result vs K={K}",list(range(1,len(rr)+1)),[float(r["excess_gain_Eh"]) for r in rr],"job index","excess gain (Eh)")
    rr=sorted([r for r in q if r.get("primary_valid") and r["candidate_id"]=="generation_2_hybrid_angle_3" and r["anchor_family"]=="common_asci_anchor" and int(r["K"])==100],key=lambda r:int(r["r"])); save("06_result_vs_r.png","Result vs r",[int(r["r"]) for r in rr],[float(r["excess_gain_Eh"]) for r in rr],"r","excess gain (Eh)")
    for field,title,ylab,name in (("unique_valid_support","Unique support vs shots","unique valid support","07_unique_support_vs_shots.png"),("novel_valid_support","Novel support vs shots","novel valid support","08_novel_support_vs_shots.png")):
        rr=[r for r in scaling if r.get(field) is not None]; save(name,title,[int(r["prefix_shots"]) for r in rr[:20]],[float(r[field]) for r in rr[:20]],"prefix shots",ylab)
    rr=[r for r in scaling if r.get("fixed_budget_gain_Eh") is not None]; save("09_fixed_budget_gain_vs_shots.png","Fixed-budget gain vs shots",[int(r["prefix_shots"]) for r in rr[:20]],[float(r["fixed_budget_gain_Eh"]) for r in rr[:20]],"prefix shots","gain (Eh)")
    save("10_gain_per_HQC.png","Gain per HQC",list(range(1,len(qr)+1)),[float(r["quantum_gain_Eh"])/max(float(r.get("actual_hqc",1)),1e-9) for r in qr],"job index","gain/HQC (Eh)")
    save("11_support_overlap_heatmap.png","Support-overlap heatmap",list(range(1,len(overlap)+1)),[float(r["jaccard_support"]) for r in overlap],"job pair","Jaccard overlap")
    ab=[r for r in p3 if r["status"]=="completed" and r["shots"]==100 and r.get("fixed_budget_gain_Eh") is not None]; save("12_chemistry_vs_ablations.png","Chemistry-informed candidate vs ablations",list(range(1,len(ab)+1)),[float(r["fixed_budget_gain_Eh"]) for r in ab],"job index","gain (Eh)")
    vr=load("invalid_sector_analysis_v2.json")["control_summary"]; save("13_particle_validity_controls.png","Particle validity by control",list(range(1,len(vr)+1)),[float(r["particle_valid_rate"]) for r in vr],"control-seed index","joint validity")
    save("14_invalid_sector_distribution.png","Invalid-sector delta distribution",list(range(1,min(100,len(validity))+1)),[abs(int(r["delta_N_alpha"]))+abs(int(r["delta_N_beta"])) for r in validity[:100]],"shot index","|delta N|")
    save("15_asci_convergence.png","ASCI convergence",[int(r["iterations"]) for r in asci],[float(r["energy_Eh"]) for r in asci],"iterations","energy (Eh)")
    old=load("superseded_expanded_space_analysis.json")["historical_rows"]; oldvals=[float(r["strict_no_fallback_gain_Eh"]) for r in old if r.get("strict_no_fallback_gain_Eh") is not None]; fixed=[float(r["quantum_gain_Eh"]) for r in qr]; save("16_expanded_vs_fixed_budget.png","Enlarged-space vs fixed-budget result",[1,2],[float(np.mean(oldvals)) if oldvals else 0,float(np.mean(fixed)) if fixed else 0],"metric (1 expanded, 2 fixed)","gain (Eh)")
    jobs=load("emulator_budget_ledger_phase3.json")["jobs"]; counts=[sum(j["status"]==s for j in jobs) for s in ("completed","failed")]; save("17_provider_success_failure.png","Provider success/failure summary",[1,2],counts,"status (1 success, 2 failure)","job count")
    print(json.dumps({"figures":len(list(FIG.glob("*.png"))),"directory":str(FIG)}))
if __name__=="__main__": main()
