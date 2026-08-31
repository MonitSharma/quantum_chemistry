import json
import numpy as np
import qnexus as qnx
from chemistry.sqd.run_n2_56q import sqd_postprocessing, qsys_shots

manifest = json.load(open("results/historical/root_legacy/analysis_56q/helios_56q_spanning/HELIOS_16Q_MANIFEST.json"))
ideal_stage = manifest["stages"]["ideal_2000"]
job_id = ideal_stage["job_ref"]["id"]

print("Getting job results for:", job_id)
job_ref = qnx.jobs.get(id=job_id)
res = qnx.jobs.results(job_ref)
result = res[0].download_result()
shots = qsys_shots(result, 56)

system = np.load("results/historical/root_legacy/analysis_56q/n2_56q.npz")
sqd = sqd_postprocessing(shots, system, 1)

print(json.dumps(sqd, indent=2))
