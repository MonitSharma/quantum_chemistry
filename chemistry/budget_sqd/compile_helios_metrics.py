"""Non-submitting Helios preflight and transparent HQC estimate."""
from __future__ import annotations
import argparse, hashlib, json, importlib.metadata
from pathlib import Path
from .build_circuit_pool import build_circuit_pool, build_pytket_circuit, verify_number_preserving_gate

def _version(name: str) -> str:
    try: return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError: return "unavailable"

def _nexus_device_discovery() -> dict:
    """Read-only Nexus device discovery; never uploads, compiles, or executes."""
    try:
        import qnexus as qnx
        devices = list(qnx.devices.get_all())
        names = sorted({getattr(device, "device_name", None) for device in devices if getattr(device, "device_name", None)})
        return {"status": "available", "device_names": names,
                "helios_1sc_present": "Helios-1SC" in names,
                "compile_attempted": False,
                "note": "Nexus device discovery is read-only; compile jobs were not submitted by default."}
    except Exception as exc:
        return {"status": "unavailable", "device_names": [], "helios_1sc_present": False,
                "compile_attempted": False, "error": f"{type(exc).__name__}: {exc}"}

def preflight(max_native_2q: int = 400, max_campaign_hqc: float = 5000.0) -> dict:
    rows = []
    compile_attempts = []
    backend_init_error = None
    try:
        from pytket.extensions.quantinuum import QuantinuumBackend
        from pytket.circuit import OpType
        backend = QuantinuumBackend("Helios-1SC")
    except Exception as exc:
        backend = None
        backend_init_error = f"{type(exc).__name__}: {exc}"
        compile_attempts.append({"stage": "backend_init", "status": "unavailable", "error": backend_init_error})
    # HQC estimate is conservative for a syntax/preflight package: entangling gate count * shots.
    for c in build_circuit_pool():
        source = build_pytket_circuit(c)
        compiled = None; compile_status = "not_attempted"; compile_error = None
        if backend is not None:
            try:
                compiled = backend.get_compiled_circuit(source)
                compile_status = "compiled"
            except Exception as exc:
                compile_status = "unavailable"
                compile_error = f"{type(exc).__name__}: {exc}"
        else:
            compile_status = "unavailable"
            compile_error = backend_init_error
        native_2q = int(compiled.n_gates_of_type(OpType.ZZPhase) + compiled.n_gates_of_type(OpType.TK2)) if compiled is not None else c.two_qubit_gates_before_compilation
        native_1q = int(compiled.n_gates - native_2q - compiled.n_gates_of_type(OpType.Measure)) if compiled is not None else 2 * native_2q
        depth = int(compiled.depth()) if compiled is not None else c.depth_before_compilation
        swaps = int(compiled.n_gates_of_type(OpType.SWAP)) if compiled is not None else 0
        row = {"candidate_id": c.candidate_id, "status": "pass" if compile_status == "compiled" and native_2q <= max_native_2q and swaps == 0 else ("unavailable" if compile_status == "unavailable" else "reject"),
            "compiled": compiled is not None, "compile_status": compile_status, "compile_error": compile_error,
            "compiler": "pytket-quantinuum/Helios-1SC", "qubits": 40, "measurements": 40,
            "native_two_qubit_gates": native_2q, "native_one_qubit_gates": native_1q, "compiled_depth": depth,
            "unexpected_swaps": swaps, "ideal_particle_number_test": "analytic_gate_commutator_pass" if verify_number_preserving_gate() else "fail",
            "hqc_estimate": {str(s): float(native_2q * s) for s in (10, 100, 200)},
            "source_hash": c.source_hash, "parameter_hash": c.parameter_hash}
        rows.append(row)
        if compile_error: compile_attempts.append({"candidate_id": c.candidate_id, "status": compile_status, "error": compile_error})
    campaign = sum(r["hqc_estimate"]["10"] for r in rows)
    payload = {"schema_version": 1, "mode": "dry_run_preflight", "submitted_jobs": 0,
        "target": "Helios-1SC", "syntax_checker": "Helios-1SC", "max_native_two_qubit_gates": max_native_2q,
        "maximum_campaign_hqc": max_campaign_hqc, "discovery_shots": 10, "campaign_discovery_hqc": campaign,
        "gate": "PASS" if campaign <= max_campaign_hqc and all(r["status"] == "pass" for r in rows) else ("BLOCKED_BACKEND_UNAVAILABLE" if any(r["status"] == "unavailable" for r in rows) else "FAIL"),
        "candidates": rows, "compile_attempts": compile_attempts,
        "nexus_device_discovery": _nexus_device_discovery(),
        "package_versions": {n: _version(n) for n in ("pytket", "pytket-quantinuum", "qiskit")}}
    return payload

if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("--output", default="results/budget_sqd_2fe2s/helios_preflight.json")
    p.add_argument("--submit", action="store_true", help="Rejected: this module never submits jobs")
    args = p.parse_args()
    if args.submit: raise SystemExit("Hardware submission is intentionally disabled in this preflight tool")
    Path(args.output).write_text(json.dumps(preflight(), indent=2) + "\n", encoding="utf-8")
