import json
import hashlib
import importlib.util
from pathlib import Path
import qnexus as qnx

PROJECT_NAME = "mettleq-fe2s2-cost"
project = qnx.projects.get_or_create(name=PROJECT_NAME)
qnx.context.set_active_project(project)

manifest_path = Path("analysis_fe2s2/FE2S2_CAMPAIGN_MANIFEST.json")
manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
candidate = manifest["frozen_candidate"]

source_path = Path(candidate["guppy_source"])
spec = importlib.util.spec_from_file_location("_fe2s2_frozen_guppy", source_path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
package = module.main.compile()

upload_ref = qnx.hugr.upload(
    package,
    name=f"fe2s2-40q-spanning-r1-cost-check-{candidate['circuit_sha256'][:12]}",
    project=project,
)

print(f"Uploaded HUGR: {upload_ref}")

backend_config = qnx.models.HeliosConfig(
    system_name="Helios-1SC",
)

shots = 100
print(f"Starting job on Helios-1SC (syntax checker) for {shots} shots...")

job_ref = qnx.start_execute_job(
    programs=[upload_ref],
    n_shots=[shots],
    n_qubits=[40],
    backend_config=backend_config,
    name="fe2s2-40q-cost-check",
    project=project,
)

print(f"Job submitted to SC: {job_ref}")
print("Waiting for completion...")
qnx.jobs.wait_for(job_ref)

status = qnx.jobs.status(job_ref)
print(f"Job completed with status: {status.status}")
print(f"Message: {status.message}")
print(f"Error detail: {status.error_detail}")
print(f"Cost: {status.cost}")

try:
    results = qnx.jobs.results(job_ref)
    if results:
        cost_data = results[0].download_result()
        with open("analysis_fe2s2/exact_100shot_cost.json", "w") as f:
            json.dump(cost_data, f, indent=2)
        print("Cost output summary:", str(cost_data)[:200])
    else:
        print("No results returned.")
except Exception as e:
    print(f"Failed to get results: {e}")
