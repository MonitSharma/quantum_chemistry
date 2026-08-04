"""Combine promoted local ablations and validity controls for phase-three execution."""
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]; OUT=ROOT/"results"/"budget_sqd_2fe2s"
def main():
    ab=json.loads((OUT/"circuit_ablation_manifest_v2.json").read_text(encoding="utf-8")); controls=json.loads((OUT/"emulator_validity_control_manifest.json").read_text(encoding="utf-8")); primary=next(row for row in ab["candidates"] if row["candidate_id"]=="generation_2_hybrid_angle_3"); promoted=[row for row in ab["candidates"] if row.get("promoted")]; rows=[primary]+promoted+controls["controls"]
    (OUT/"phase3_candidate_manifest.json").write_text(json.dumps({"schema_version":1,"target":"Helios-1E","candidates":rows,"promoted_ablations":[r["candidate_id"] for r in promoted],"validity_controls":[r["candidate_id"] for r in controls["controls"]]},indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"candidates":len(rows),"promoted_ablations":len(promoted),"controls":len(controls["controls"])}))
if __name__=="__main__": main()
