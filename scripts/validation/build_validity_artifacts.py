"""Normalize local validity-control output into the required v2 artifacts."""
from __future__ import annotations
import csv,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]; OUT=ROOT/"results"/"budget_sqd_2fe2s"
def main():
    payload=json.loads((OUT/"emulator_validity_control_results.json").read_text(encoding="utf-8")); rows=[]
    for row in payload["rows"]:
        for delta in row["delta_distribution"]:
            rows.append({"candidate_id":row["candidate_id"],"seed":row["seed"],"delta_N_alpha":delta["delta_N_alpha"],"delta_N_beta":delta["delta_N_beta"],"total_deviation":abs(delta["delta_N_alpha"])+abs(delta["delta_N_beta"])})
    result={"schema_version":2,"control_summary":payload["rows"],"deviation_rows":rows,"invalid_shot_interpretation":"sector deviations are reported; no invalid shot is silently discarded from validity rates"}
    (OUT/"invalid_sector_analysis_v2.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    with (OUT/"invalid_sector_analysis_v2.csv").open("w",newline="",encoding="utf-8") as h:
        fields=sorted({k for r in rows for k in r}); w=csv.DictWriter(h,fieldnames=fields); w.writeheader(); w.writerows(rows)
    print(json.dumps({"control_rows":len(payload["rows"]),"deviation_rows":len(rows)}))
if __name__=="__main__": main()
