import qnexus as qnx
import sys
import json

job_id = "fcc0fdae-74e2-4a51-9431-7e9e43079f54"

try:
    print(f"Fetching job {job_id}...")
    job = qnx.jobs.get(id=job_id)
    status_detail = qnx.jobs.status(job)
    print("Job status:", status_detail)
except Exception as e:
    print(f"Error fetching job: {e}")
