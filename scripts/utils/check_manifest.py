import json
manifest = json.load(open("analysis_56q/helios_56q_spanning/HELIOS_16Q_MANIFEST.json"))
print(manifest["stages"].keys())
