import qnexus as qnx
import json

job_id = "fcc0fdae-74e2-4a51-9431-7e9e43079f54"

try:
    print(f"Fetching job {job_id}...")
    job = qnx.jobs.get(id=job_id)
    status_detail = qnx.jobs.status(job)
    print("Job status:", status_detail)
    if status_detail.status.name == "COMPLETED":
        # The result of an ExecuteJob is an ExecutionResult
        # but qnx.jobs.results(job) returns an ExecutionResultRef
        res_ref = qnx.jobs.results(job)[0]
        # To download the actual dataframe or results:
        res = qnx.jobs.results(job)[0].download()
        print(res.to_dataframe().head())
        # Or maybe it's just res.to_dict()
except Exception as e:
    print(f"Error fetching job: {e}")
