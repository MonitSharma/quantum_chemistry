"""Legacy 2Fe-2S cost entry point with an explicit non-submitting default.

The old version executed a Nexus job at import time.  This replacement only emits
the local BUDGET-SQD preflight unless a separately approved submission workflow is
requested; the current task intentionally refuses that final provider call.
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
from chemistry.budget_sqd.compile_helios_metrics import preflight
from chemistry.budget_sqd.hardware_safety import check_submission_safety, sha256_file

def main():
    p=argparse.ArgumentParser(); p.add_argument("--target",default=None); p.add_argument("--shots",type=int,default=100); p.add_argument("--submit",action="store_true"); p.add_argument("--approval-file",default="docs/operations/approvals/ALLOW_FE2S2_BUDGET_SQD_HARDWARE.txt"); p.add_argument("--pending",default="results/budget_sqd_2fe2s/pending_hardware_submission.json")
    a=p.parse_args(); pf=preflight(); hqc=sum(x["hqc_estimate"][str(a.shots)] for x in pf["candidates"])
    gate=check_submission_safety(submit=a.submit,target=a.target,protocol_hash=sha256_file("docs/operations/protocols/FE2S2_BUDGET_SQD_PROTOCOL.yaml"),system_hash=sha256_file("results/fe2s2_classical/fe2s2_40q_rhf_basis.npz"),circuit_hash=sha256_file("results/budget_sqd_2fe2s/circuit_pool_manifest.json"),predicted_hqc=hqc,campaign_hqc=hqc,max_job_hqc=1000,pending_manifest=a.pending,approval_file=a.approval_file)
    print(json.dumps({"mode":"submit" if a.submit else "dry_run","submitted":False,"shots":a.shots,"predicted_hqc":hqc,"preflight_gate":pf["gate"],"safety":gate},indent=2))
    if a.submit: raise SystemExit("Provider submission is disabled in this task; no paid job was submitted.")
if __name__=="__main__": main()
