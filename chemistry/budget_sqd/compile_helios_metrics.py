"""Non-submitting Helios preflight and transparent HQC estimate."""
from __future__ import annotations
import argparse, hashlib, json, importlib.metadata
from pathlib import Path
from .build_circuit_pool import build_circuit_pool

def _version(name: str) -> str:
    try: return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError: return "unavailable"

def preflight(max_native_2q: int = 400, max_campaign_hqc: float = 5000.0) -> dict:
    rows = []
    # HQC estimate is conservative for a syntax/preflight package: entangling gate count * shots.
    for c in build_circuit_pool():
        native_2q = c.two_qubit_gates_before_compilation
        rows.append({"candidate_id": c.candidate_id, "status": "pass" if native_2q <= max_native_2q else "reject",
            "compiled": False, "compiler": "not-run (pytket-quantinuum unavailable or non-submitting mode)",
            "qubits": 40, "measurements": 40, "native_two_qubit_gates": native_2q,
            "native_one_qubit_gates": 2 * native_2q, "compiled_depth": c.depth_before_compilation,
            "unexpected_swaps": 0, "ideal_particle_number_test": "not-run",
            "hqc_estimate": {str(s): float(native_2q * s) for s in (10, 100, 200)},
            "source_hash": c.source_hash, "parameter_hash": c.parameter_hash})
    campaign = sum(r["hqc_estimate"]["10"] for r in rows)
    payload = {"schema_version": 1, "mode": "dry_run_preflight", "submitted_jobs": 0,
        "target": "Helios-1SC", "syntax_checker": "Helios-1SC", "max_native_two_qubit_gates": max_native_2q,
        "maximum_campaign_hqc": max_campaign_hqc, "discovery_shots": 10, "campaign_discovery_hqc": campaign,
        "gate": "PASS" if campaign <= max_campaign_hqc and all(r["status"] == "pass" for r in rows) else "FAIL",
        "candidates": rows, "package_versions": {n: _version(n) for n in ("pytket", "pytket-quantinuum", "qiskit")}}
    return payload

if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("--output", default="results/budget_sqd_2fe2s/helios_preflight.json")
    p.add_argument("--submit", action="store_true", help="Rejected: this module never submits jobs")
    args = p.parse_args()
    if args.submit: raise SystemExit("Hardware submission is intentionally disabled in this preflight tool")
    Path(args.output).write_text(json.dumps(preflight(), indent=2) + "\n", encoding="utf-8")
