import qnexus as qnx
import sys

job_id = "fcc0fdae-74e2-4a51-9431-7e9e43079f54"

try:
    print(f"Fetching job {job_id}...")
    job = qnx.jobs.get(job_id)
    print("Job status:", job.status)
    if job.status == qnx.models.JobStatus.COMPLETED:
        results = qnx.jobs.results(job_id)
        print("Job results available!")
        print(results)
    else:
        print("Job is not completed yet.")
except Exception as e:
    print(f"Error fetching job: {e}")
