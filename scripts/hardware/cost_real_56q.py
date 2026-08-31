"""Cost the REAL 56-qubit N2 spanning-tree circuit on Helios-1SC
for multiple shot counts. Assumes build_real_56q.py has already
uploaded the HUGR package to Nexus.
"""
import json
import qnexus as qnx

# The HUGR was uploaded by build_real_56q.py
HUGR_ID = "00454aab-2acf-42bc-a80f-8fc20b95cb18"
PROJECT_NAME = "mettleq-n2-spanning-helios"

project = qnx.projects.get_or_create(name=PROJECT_NAME)
upload_ref = qnx.hugr.get(id=HUGR_ID, project=project)
print(f"Retrieved HUGR: {upload_ref}")

# Cost for different shot counts
shot_counts = [100, 200, 300, 500, 700, 1000, 1500, 2000]
print(f"\nCosting on Helios-1SC for shots: {shot_counts}")
print("-" * 60)

results = []
for shots in shot_counts:
    try:
        cost_confidence = qnx.hugr.cost_confidence(
            programs=[upload_ref],
            n_shots=[shots],
            project=project,
            system_name="Helios-1",
        )
        prediction, confidence = map(float, cost_confidence[0])
        per_shot = prediction / shots
        results.append({
            "shots": shots,
            "predicted_hqc": round(prediction, 2),
            "confidence": round(confidence, 4),
            "hqc_per_shot": round(per_shot, 4),
            "status": "ok",
        })
        print(f"  {shots:5d} shots: {prediction:10.2f} HQC  (confidence={confidence:.4f}, {per_shot:.4f} HQC/shot)")
    except Exception as e:
        results.append({"shots": shots, "error": str(e), "status": "error"})
        print(f"  {shots:5d} shots: ERROR - {e}")

print("\n" + "=" * 60)
print("COST SUMMARY: N2 56q Real Spanning-Tree Ansatz on Helios-1SC")
print("=" * 60)
print(f"{'Shots':>8s}  {'HQC':>12s}  {'HQC/shot':>10s}  {'Confidence':>10s}")
print("-" * 45)
for r in results:
    if r["status"] == "ok":
        print(f"{r['shots']:8d}  {r['predicted_hqc']:12.2f}  {r['hqc_per_shot']:10.4f}  {r['confidence']:10.4f}")

# Save results
output = {
    "hugr_id": HUGR_ID,
    "circuit_info": {
        "qubits": 56,
        "two_qubit_gates": 7704,
        "one_qubit_gates": 20920,
        "total_gates": 28624,
        "n_reps": 2,
    },
    "cost_results": results,
}
with open("results/historical/root_legacy/analysis_56q/real_56q_cost_results.json", "w") as f:
    json.dump(output, f, indent=2)
print(f"\nSaved to: results/historical/root_legacy/analysis_56q/real_56q_cost_results.json")
