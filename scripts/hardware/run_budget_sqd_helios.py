"""Explicitly gated BUDGET-SQD Helios entry point.

Default behavior is a dry run. This file does not submit in the current task; the
submission branch is retained only as a safety-tested boundary for a later human-
approved experiment.
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
from chemistry.budget_sqd.hardware_safety import check_submission_safety, sha256_file
from chemistry.budget_sqd.compile_helios_metrics import preflight

def main():
    p=argparse.ArgumentParser(); p.add_argument("--target",default=None); p.add_argument("--submit",action="store_true"); p.add_argument("--protocol",default="docs/operations/protocols/FE2S2_BUDGET_SQD_PROTOCOL.yaml"); p.add_argument("--system",default="results/fe2s2_classical/fe2s2_40q_rhf_basis.npz"); p.add_argument("--circuit-manifest",default="results/budget_sqd_2fe2s/circuit_pool_manifest.json"); p.add_argument("--pending",default="results/budget_sqd_2fe2s/pending_hardware_submission.json")
    a=p.parse_args(); pf=preflight(); protocol_hash=sha256_file(a.protocol); system_hash=sha256_file(a.system); circuit_hash=sha256_file(a.circuit_manifest)
    candidate_hqc=[float(x["hqc_estimate"]["10"]) for x in pf["candidates"]]
    predicted=float(max(candidate_hqc, default=0.0)); campaign=float(sum(candidate_hqc))
    gate=check_submission_safety(submit=a.submit,target=a.target,protocol_hash=protocol_hash,system_hash=system_hash,circuit_hash=circuit_hash,predicted_hqc=predicted,campaign_hqc=campaign,max_job_hqc=1000,pending_manifest=a.pending)
    result={"mode":"submit" if a.submit else "dry_run","submitted":False,"predicted_hqc_per_job":predicted,"campaign_hqc":campaign,"preflight":pf,"safety":gate,"protocol_sha256":protocol_hash,"system_sha256":system_hash,"circuit_manifest_sha256":circuit_hash}
    if a.submit:
        # Deliberately refuse in this repository task; no paid job is authorized.
        raise SystemExit("Submission branch is disabled for this task; obtain explicit human approval and implement the provider call in a separately reviewed change.")
    print(json.dumps(result,indent=2))
if __name__=="__main__": main()
