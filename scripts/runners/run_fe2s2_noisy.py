import json
import hashlib
import importlib.util
from pathlib import Path
import qnexus as qnx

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

emulator_config = qnx.models.HeliosEmulatorConfig(
    simulator=qnx.models.MatrixProductStateSimulator(),
    error_model=qnx.models.QSystemErrorModel(),
)
backend_config = qnx.models.HeliosConfig(
    system_name="Helios-1E",
    emulator_config=emulator_config,
)

shots = 200
print(f"Starting job on Helios-1E (noisy MPS) for {shots} shots...")

job_ref = qnx.start_execute_job(
    programs=[upload_ref],
    n_shots=[shots],
    n_qubits=[40],
    backend_config=backend_config,
    name="fe2s2-40q-real-noisy-mps",
    project=project,
    max_cost=2000,
)

print(f"Job submitted: {job_ref}")
print("Waiting for job to complete...")
qnx.jobs.wait_for(job_ref)

results = qnx.jobs.results(job_ref)
print("Job completed!")
cost_data = results[0].download_result()

with open("results/historical/root_legacy/analysis_fe2s2/real_40q_noisy_results.json", "w") as f:
    json.dump({
        "job_ref": str(job_ref),
        "status": "completed",
        "result_preview": str(cost_data)[:500]
    }, f, indent=2)

print("Saved raw results to results/historical/root_legacy/analysis_fe2s2/real_40q_noisy_results.json")
