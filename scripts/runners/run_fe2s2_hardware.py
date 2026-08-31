import json
import hashlib
import importlib.util
from pathlib import Path
import qnexus as qnx
import time

PROJECT_NAME = "mettleq-fe2s2-cost"
project = qnx.projects.get_or_create(name=PROJECT_NAME)
qnx.context.set_active_project(project)

manifest_path = Path("results/historical/root_legacy/analysis_fe2s2/FE2S2_CAMPAIGN_MANIFEST.json")
manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
candidate = manifest["frozen_candidate"]

source_path = Path(candidate["guppy_source"])
spec = importlib.util.spec_from_file_location("_fe2s2_frozen_guppy", source_path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
package = module.main.compile()

upload_ref = qnx.hugr.upload(
    package,
    name=f"fe2s2-40q-spanning-r1-{candidate['circuit_sha256'][:12]}",
    project=project,
)

print(f"Uploaded and retrieved HUGR: {upload_ref}")

backend_config = qnx.models.HeliosConfig(
    system_name="Helios-1",
)

shots = 100
print(f"Starting job on physical Helios-1 hardware for {shots} shots...")

job_ref = qnx.start_execute_job(
    programs=[upload_ref],
    n_shots=[shots],
    n_qubits=[40],
    backend_config=backend_config,
    name="fe2s2-40q-real-hardware",
    project=project,
    max_cost=700,
)

print(f"Job submitted to hardware queue: {job_ref}")
print("Saving job reference...")

with open("results/historical/root_legacy/analysis_fe2s2/hardware_40q_job.json", "w") as f:
    json.dump({
        "job_ref": str(job_ref),
        "status": "submitted",
        "timestamp": time.time(),
    }, f, indent=2)

print("Saved job reference to results/historical/root_legacy/analysis_fe2s2/hardware_40q_job.json")
