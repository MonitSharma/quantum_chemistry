"""Run the measured low-bond-dimension block2 smoke and write portable evidence."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
from chemistry.validate.dmrg import run_dmrg

def main():
    parser = argparse.ArgumentParser(description="Run a bounded, non-submitting block2 DMRG smoke.")
    parser.add_argument("--bond-dimensions", default="16,32", help="Ascending comma-separated bond dimensions")
    parser.add_argument("--minimum-sweeps", type=int, default=2)
    parser.add_argument("--maximum-sweeps", type=int, default=4)
    parser.add_argument("--sample-csf-count", type=int, default=1000)
    args = parser.parse_args()
    bond_dimensions = [int(value) for value in args.bond_dimensions.split(",") if value.strip()]
    if not bond_dimensions or bond_dimensions != sorted(set(bond_dimensions)):
        parser.error("--bond-dimensions must be a non-empty ascending list of unique integers")
    result=run_dmrg("results/budget_sqd_2fe2s/canonical_2fe2s.fcidump","2fe2s_local_smoke",bond_dimensions,symm="SU2",reorder="none",n_threads=4,scratch="/tmp/budget_sqd_dmrg",checkpoint_path="results/budget_sqd_2fe2s/dmrg_smoke_result.json",minimum_sweeps=args.minimum_sweeps,maximum_sweeps=args.maximum_sweeps,zero_noise_sweeps=1,n_stable_sweeps=2,energy_tolerance=1e-6,final_davidson_threshold=1e-5,early_davidson_threshold=1e-4,stack_mem_gb=2.0,compute_observables=False,sample_csf_count=args.sample_csf_count,iprint=0)
    data=result.to_dict(); data["fcidump_path"]="results/budget_sqd_2fe2s/canonical_2fe2s.fcidump"; data["scratch"]="not packaged (temporary WSL scratch)"; data["analysis_files"]={k:("results/budget_sqd_2fe2s/dmrg_smoke_result_analysis/"+Path(v).name if k=="mps_csf_samples" else v) for k,v in data.get("analysis_files",{}).items()}; data["execution_mode"]="measured WSL block2 smoke and CSF sampling; not a converged production reference"
    # The runner checkpoint is useful for resume, but result-package artifacts use
    # portable repository-relative paths by policy.
    Path("results/budget_sqd_2fe2s/dmrg_smoke_summary.json").write_text(json.dumps(data,indent=2)+"\n")
    Path("results/budget_sqd_2fe2s/dmrg_smoke_result.json").write_text(json.dumps(data,indent=2)+"\n")
    print(json.dumps({"status":data["status"],"converged":data["converged"],"latest_variational_energy":data["latest_variational_energy"],"completed_bond_dimensions":data["completed_bond_dimensions"],"peak_rss_bytes":data["peak_rss_bytes"]},indent=2))
if __name__=="__main__": main()
