import qnexus as qnx
import numpy as np
import sys
import json
from pathlib import Path

# Add directory to sys path so we can import from chemistry
sys.path.insert(0, "/mnt/c/Users/monitsharma/Downloads/quantinuum-challenge")
from chemistry.sqd.run_n2_spanning_helios import (
    qsys_shots, valid_sector_pct, determinant_subspace_metrics, sqd_postprocessing, load_system
)

job_id = "fcc0fdae-74e2-4a51-9431-7e9e43079f54"
print(f"Fetching job {job_id}...")
job = qnx.jobs.get(id=job_id)
result_refs = qnx.jobs.results(job)
result = result_refs[0].download_result()

shots = qsys_shots(result, 16)
print(f"Downloaded {len(shots)} shots")

system = load_system(Path("/home/monitsharma/n2-weekend/gaopt_m1000_s24_20260724T093411Z/R3p0000/gaopt_seed1234/retained_mps_analysis/n2_16q.npz"))

print("valid_sector_pct:", valid_sector_pct(shots, system["norb"], system["nelec"]))
print("determinant_subspace:", determinant_subspace_metrics(shots, system["norb"], system["nelec"]))

print("Running S-CORE postprocessing...")
sqd_results = sqd_postprocessing(shots, system, 1)
print(json.dumps(sqd_results, indent=2))
