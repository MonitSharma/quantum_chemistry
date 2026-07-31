import qnexus as qnx
import numpy as np

job_id = "2c91e647-46c8-4fa5-be97-9451776b7d17"
job_ref = qnx.jobs.get(id=job_id)
res = qnx.jobs.results(job_ref)
data = res[0].download_result()

try:
    shots = data.to_pytket().get_shots()
    print("to_pytket().get_shots() shape:", shots.shape)
    np.save("quantinuum_job_shots.npy", shots)
    print("Saved to quantinuum_job_shots.npy")
except Exception as e:
    print("to_pytket error:", e)
    
try:
    shots_raw = data.register_bitstrings
    if type(shots_raw) == list:
        print("register_bitstrings[0] length:", len(shots_raw[0]))
except Exception as e:
    print("register_bitstrings error:", e)
