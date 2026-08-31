import json
import qnexus as qnx

# The real 56q spanning-tree HUGR
HUGR_ID = "00454aab-2acf-42bc-a80f-8fc20b95cb18"
PROJECT_NAME = "mettleq-n2-spanning-helios"

project = qnx.projects.get_or_create(name=PROJECT_NAME)
qnx.context.set_active_project(project)

upload_ref = qnx.hugr.get(id=HUGR_ID, project=project)
print(f"Retrieved HUGR: {upload_ref}")

# Configure Helios-1E with MPS noisy simulator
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
    n_qubits=[56],
    backend_config=backend_config,
    name="n2-56q-real-noisy-mps",
    project=project,
    max_cost=5000,
)

print(f"Job submitted: {job_ref}")
print("Waiting for job to complete...")
qnx.jobs.wait_for(job_ref)

results = qnx.jobs.results(job_ref)
print("Job completed!")

cost_data = results[0].download_result()
print(f"Result data: {cost_data}")

# Note: energy calculation needs the Hamiltonian. The result from Guppy is usually just the shots (measurements).
# In `run_n2_56q.py`, they do post-processing on the shots to calculate energy.
# I'll save the raw results to a file for now.
with open("results/historical/root_legacy/analysis_56q/real_56q_noisy_results.json", "w") as f:
    json.dump({
        "job_ref": str(job_ref),
        "status": "completed",
        "result_preview": str(cost_data)[:500]
    }, f, indent=2)

print("Saved raw results to results/historical/root_legacy/analysis_56q/real_56q_noisy_results.json")
