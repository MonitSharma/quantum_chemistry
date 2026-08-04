"""Repair non-numerical provenance fields without recomputing eigensolutions."""
from __future__ import annotations
import csv, json, math
from pathlib import Path
import sys
import numpy as np
ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from chemistry.budget_sqd.determinants import Determinant
OUT=ROOT/"results"/"budget_sqd_2fe2s"
def load(n): return json.loads((OUT/n).read_text(encoding="utf-8"))
def main():
    payload=load("fixed_budget_quantum_reanalysis.json"); jobs={}
    pilot=load("helios_1e_jobs.json"); pc={x["candidate_id"]:x for x in pilot.get("candidates",[])}
    for job in pilot.get("completed_jobs",[]): jobs[("pilot",job["candidate_id"],job["label"],job["shots"])]=({**job,**pc.get(job["candidate_id"],{})})
    ledger=load("emulator_budget_ledger_phase2.json")
    for job in ledger.get("jobs",[]):
        if job.get("status")=="completed": jobs[("phase2",job["candidate_id"],job["independent_label"],job["shots"])]=job
    metadata={}
    for key,job in jobs.items():
        ordering,meta=rank_quantum_samples(np.load(ROOT/job["raw_path"] if key[0]=="pilot" else ROOT/job["sample_path"])["samples"])
        metadata[key]=(job,meta)
    for row in payload["rows"]:
        job,meta=metadata[(row["phase"],row["candidate_id"],row["independent_job_label"],row["shots"])]
        row["hugr_hash"]=job.get("hugr_sha256"); row["parameter_hash"]=job.get("parameter_hash"); row["frequency_ordering"]=meta["frequency_ordering"]; row["empirical_entropy"]=-sum((n/max(meta["valid_shots"],1))*math.log(n/max(meta["valid_shots"],1)) for n in meta["frequency"].values()); row["frequency_ordering_hash"]=__import__("hashlib").sha256(json.dumps(meta["frequency"],sort_keys=True).encode()).hexdigest()
    (OUT/"fixed_budget_quantum_reanalysis.json").write_text(json.dumps(payload,indent=2)+"\n",encoding="utf-8")
    fields=sorted({k for r in payload["rows"] for k,v in r.items() if not isinstance(v,(list,dict))})
    with (OUT/"fixed_budget_quantum_reanalysis.csv").open("w",newline="",encoding="utf-8") as h:
        w=csv.DictWriter(h,fieldnames=fields,extrasaction="ignore"); w.writeheader(); w.writerows(payload["rows"])
    print(json.dumps({"rows":len(payload["rows"]),"jobs":len(metadata)}))
if __name__=="__main__": main()
