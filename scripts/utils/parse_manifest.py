import json
path = "/home/monitsharma/n2-weekend/gaopt_m1000_s24_20260724T093411Z/R3p0000/gaopt_seed1234/retained_mps_analysis/helios_16q_spanning/HELIOS_16Q_MANIFEST.json"
with open(path) as f:
    d = json.load(f)
for stage, data in d.get("stages", {}).items():
    print(f"--- Stage: {stage} ---")
    if "status" in data:
        print(f"Status: {data['status']}")
    if "sqd" in data:
        print(f"SQD: {json.dumps(data['sqd'], indent=2)}")
