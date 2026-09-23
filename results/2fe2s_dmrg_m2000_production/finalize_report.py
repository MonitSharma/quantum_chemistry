import json, sys, time
from pathlib import Path
D = Path(sys.argv[1])
prod = json.loads((D / "production_result.json").read_text())
replays = [json.loads((D / "replay_final.json").read_text()), json.loads((D / "replay_best.json").read_text())]
passed = all(r["passed"] for r in replays)
cert = {"status": "complete" if passed else "failed", "passed": passed, "tolerance_eh": 1e-8, "checkpoints": {r["checkpoint"]: r for r in replays}, "verified_unix": time.time()}
(D / "replay_certification.json").write_text(json.dumps(cert, indent=2) + "\n")
if not passed:
    raise SystemExit("One or more fresh-process replays failed")
fci = prod["full_cas_reference_eh"]
e1 = -116.6050357755166
g1 = e1 - fci
e2 = prod["best_direct_energy_eh"]
g2 = e2 - fci
out = {"status": "complete", "optimization_status": prod["status"], "cycle_converged": prod["cycle_converged"], "replay_certified": passed, "m1000_best_energy_eh": e1, "m2000_best_energy_eh": e2, "m2000_final_energy_eh": prod["final_direct_energy_eh"], "full_cas_reference_eh": fci, "m1000_gap_eh": g1, "m1000_gap_mEh": g1*1000, "m2000_gap_eh": g2, "m2000_gap_mEh": g2*1000, "m2000_minus_m1000_eh": e2-e1, "m1000_to_m2000_improvement_mEh": (e1-e2)*1000, "remaining_error_reduction_percent": (g1-g2)/g1*100 if g1 else None, "m1000_best_discarded_weight": 7.621789898648956e-05, "m2000_best_discarded_weight": prod["best_discarded_weight"], "m2000_final_discarded_weight": prod["final_discarded_weight"], "replay_certification": cert, "exact_ground_state_claim": False}
(D / "production_summary.json").write_text(json.dumps(out, indent=2) + "\n")
lines = ["# 2Fe-2S M=2000 production DMRG", "", "Optimization status: " + str(prod["status"]), "M=2000 sweeps: " + str(prod["sweeps_completed"]), "Cycle converged: " + str(prod["cycle_converged"]), "Final Ritz energy (Eh): " + str(prod["final_ritz_energy_eh"]), "Best direct MPS energy (Eh): " + str(e2), "Final direct MPS energy (Eh): " + str(prod["final_direct_energy_eh"]), "Best discarded weight: " + str(prod["best_discarded_weight"]), "Peak RSS GiB: " + str(prod["peak_rss_gib"]), "Elapsed hours: " + str(prod["elapsed_s"]/3600), "", "Independent replay:"]
for r in replays:
    lines.append(r["checkpoint"] + ": passed=" + str(r["passed"]) + ", delta Eh=" + str(r["absolute_difference_eh"]) + ", norm=" + str(r["norm"]))
lines += ["", "M=1000 best energy (Eh): " + str(e1), "M=2000 best energy (Eh): " + str(e2), "Full CAS reference (Eh): " + str(fci), "No M=4000 run was started.", ""]
(D / "REPORT.md").write_text("\n".join(lines))
(D / "workflow_status.txt").write_text("optimization_status=" + str(prod["status"]) + "\nreplay_status=" + cert["status"] + "\nfinished_unix=" + str(time.time()) + "\n")
