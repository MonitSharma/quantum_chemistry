import json

path = "/home/monitsharma/n2-weekend/gaopt_m1000_s24_20260724T093411Z/R3p0000/gaopt_seed1234/retained_mps_analysis/helios_16q_spanning/HELIOS_16Q_MANIFEST.json"

with open(path) as f:
    d = json.load(f)

stage = d.get("stages", {}).get("noisy_2000__rep_goal-r2", {})
job_ref = stage.get("job_ref", {})
print("noisy_2000__rep_goal-r2 job_ref ID:", job_ref.get("id"))
print("All contents of noisy_2000__rep_goal-r2 stage:")
print(json.dumps(stage, indent=2))
