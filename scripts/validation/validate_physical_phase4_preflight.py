"""Fail-closed validation for the zero-HQC physical phase-four package."""
from __future__ import annotations
import hashlib, json, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]; OUT=ROOT/'results/budget_sqd_2fe2s/physical_phase4'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    errors=[]
    required=['frozen_inputs.json','frozen_hashes.json','program_manifest.json','fixed_k_emulator_job_results.csv','fixed_k_emulator_summary.csv','fixed_k_emulator_support_audit.csv','fixed_k_classical_comparison.csv','fixed_k_primary_endpoint.json','authorization/physical_campaign_authorization.json','authorization/physical_campaign_budget.json','costing/helios_1sc_cost_estimates.json','costing/helios_1sc_cost_estimates.csv','costing/HELIOS_1SC_COST_REPORT.md']
    for name in required:
        p=OUT/name
        if not p.exists() or p.stat().st_size==0: errors.append(f'missing_or_empty:{name}')
    if (OUT/'program_manifest.json').exists():
        programs=json.loads((OUT/'program_manifest.json').read_text())['programs'];
        if len(programs)!=5: errors.append('program_count')
        for p in programs:
            for key in ('source_sha256','parameter_sha256','mapping_sha256','hugr_sha256'):
                if not p.get(key): errors.append(f'missing_program_hash:{p["candidate_id"]}:{key}')
            for key in ('source_path','hugr_path'):
                path=ROOT/p[key]
                if not path.exists() or sha(path)!=p[key.replace('_path','_sha256')]: errors.append(f'program_hash_mismatch:{p["candidate_id"]}:{key}')
    if (OUT/'fixed_k_emulator_job_results.csv').exists():
        import csv
        with (OUT/'fixed_k_emulator_job_results.csv').open(newline='') as h: rows=list(csv.DictReader(h))
        if not rows: errors.append('no_fixed_k_rows')
        for r in rows:
            K=int(r['K']); rep=int(r['r'])
            if int(r['anchor_size'])!=K-rep or int(r['returned_r'])>rep or r['fallback_used']!='False' or r['support_source_is_explicit']!='True': errors.append('fixed_k_invariant')
    if (OUT/'costing/helios_1sc_cost_estimates.json').exists():
        cost=json.loads((OUT/'costing/helios_1sc_cost_estimates.json').read_text())
        if cost.get('physical_jobs_submitted')!=0: errors.append('physical_job_recorded')
        if cost.get('gate')!='COST_UNAVAILABLE_REQUIRES_COST_RETRY': errors.append('unexpected_cost_gate')
        if any(r.get('shots')==200 and r.get('status')=='ok' for r in cost.get('raw_cost_estimates',[])): errors.append('200_shot_cost_is_not_physical_submission')
    branch=subprocess.run(['git','branch','--show-current'],cwd=ROOT,text=True,capture_output=True).stdout.strip()
    if branch!='codex/budget-sqd-2fe2s-final-validation': errors.append(f'wrong_branch:{branch}')
    result={'schema_version':1,'status':'pass' if not errors else 'fail','errors':errors,'physical_jobs_submitted':0,'execution_authorized':False,'cost_gate':'COST_UNAVAILABLE_REQUIRES_COST_RETRY'}
    (OUT/'physical_phase4_preflight_validation.json').write_text(json.dumps(result,indent=2)+'\n'); print(json.dumps(result,indent=2)); return 0 if not errors else 1
if __name__=='__main__': raise SystemExit(main())
