import json
import qnexus as qnx
manifest = json.load(open("results/historical/root_legacy/analysis_56q/helios_56q_spanning/HELIOS_16Q_MANIFEST.json"))
ideal_stage = manifest["stages"]["ideal_2000"]
job_id = ideal_stage["job_ref"]["id"]
print("Fetching job ID:", job_id)
job_ref = qnx.jobs.get(id=job_id)
print("Waiting for job:", job_ref.id)
qnx.jobs.wait_for(job_ref)
print("Job finished. Status:", qnx.jobs.status(job_ref).status)
res = qnx.jobs.results(job_ref)
print("Results:", res[0].download_result())
