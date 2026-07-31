import qnexus as qnx
import json
import sys
import numpy as np
import os

job_id = "2c91e647-46c8-4fa5-be97-9451776b7d17"
print(f"Fetching job ID: {job_id}")

try:
    job_ref = qnx.jobs.get(id=job_id)
    status = qnx.jobs.status(job_ref).status
    print(f"Job Status: {status}")
    
    res = qnx.jobs.results(job_ref)
    
    # In quantinuum-nexus, results could be lists of Dataframes or dicts
    # res[0].download_result() gives the raw output
    data = res[0].download_result()
    
    # Try to extract the shots matrix
    # Usually it's in a pandas DataFrame or similar. We want an array of shape (shots, qubits)
    if hasattr(data, 'get_counts'):
        # Just getting raw data
        pass
    
    print("Result data type:", type(data))
    
    # Let's save it to a pickle or NPZ so we can analyze it
    np.save("quantinuum_raw_result.npy", np.array(data))
    print("Saved raw result to quantinuum_raw_result.npy")
    
except Exception as e:
    print(f"Error fetching job: {e}")
