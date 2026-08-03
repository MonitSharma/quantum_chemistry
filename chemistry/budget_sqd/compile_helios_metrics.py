"""Nexus-native Helios syntax-checker costing for the frozen circuit pool.

This module deliberately does not use pytket's ``QuantinuumBackend``.  Helios
programs are emitted as Guppy, compiled locally to HUGR, uploaded to Nexus,
and passed to the zero-HQC ``cost_confidence`` service.  A failed costing call
is represented as unavailable; no gate-count multiplication is used as an HQC
surrogate.
"""
from __future__ import annotations
import argparse, hashlib, importlib.metadata, importlib.util, json, math
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
from .build_circuit_pool import build_circuit_pool, build_qiskit_circuit, verify_number_preserving_gate

def _version(name: str) -> str:
    try: return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError: return "unavailable"

def _nexus_device_discovery() -> dict:
    """Read-only Nexus device discovery."""
    try:
        import qnexus as qnx
        devices = list(qnx.devices.get_all())
        names = sorted({getattr(device, "device_name", None) for device in devices if getattr(device, "device_name", None)})
        return {"status": "available", "device_names": names,
                "helios_1sc_present": "Helios-1SC" in names,
                "compile_attempted": False,
                "note": "Helios-1SC is visible through Nexus-native device discovery."}
    except Exception as exc:
        return {"status": "unavailable", "device_names": [], "helios_1sc_present": False,
                "compile_attempted": False, "error": f"{type(exc).__name__}: {exc}"}

def _source_for_candidate(candidate) -> str:
    """Emit Qiskit's exact two-CNOT XXPlusYY decomposition in Guppy.

    ``XXPlusYYGate(2*theta, 0)`` has a cos(theta), -i*sin(theta) block.
    The two-CNOT decomposition below is copied algebraically from Qiskit's
    definition, with radians converted to Guppy half-turns.  It replaces the
    old four-CNOT real Givens approximation and is therefore both exact and
    cheaper.  The Helios compiler lowers the controlled-Z rotations/CNOT
    structure to its native ZZPhase representation.
    """
    lines = [
        "from guppylang import guppy",
        "from guppylang.std.quantum import qubit, cx, rz, ry, rx, s, sdg, x, measure",
        "from guppylang.std.angles import angle",
        "from guppylang.std.builtins import result", "", "@guppy", "def main() -> None:",
    ]
    for q in range(40):
        lines.append(f"    q{q} = qubit()")
    for q in list(range(15)) + list(range(20, 35)):
        lines.append(f"    x(q{q})")
    for (a, b), theta in zip(candidate.graph_edges, candidate.parameters):
        t = float(theta) / math.pi
        # Qiskit XXPlusYYGate._define(theta=2*theta,beta=0).
        lines.extend([
            f"    rz(q{b}, angle(-0.5))",
            # SX is RX(pi/2) up to a global phase; the matching SXdg below
            # cancels that phase exactly within each two-qubit block.
            f"    rx(q{b}, angle(0.5))",
            f"    rz(q{b}, angle(0.5))",
            f"    s(q{a})",
            f"    cx(q{b}, q{a})",
            f"    ry(q{b}, angle({-t:.17g}))",
            f"    ry(q{a}, angle({-t:.17g}))",
            f"    cx(q{b}, q{a})",
            f"    sdg(q{a})",
            f"    rz(q{b}, angle(-0.5))",
            f"    rx(q{b}, angle(-0.5))",
            f"    rz(q{b}, angle(0.5))",
        ])
    for q in range(40):
        lines.append(f'    result("q{q:02d}", measure(q{q}))')
    return "\n".join(lines) + "\n"


def _compile_guppy(source: str, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")
    spec = importlib.util.spec_from_file_location(f"budget_guppy_{path.stem}", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("could not load generated Guppy source")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.main.compile()


def _package_bytes(package) -> tuple[bytes, str]:
    for name in ("to_bytes", "serialize", "to_json"):
        fn = getattr(package, name, None)
        if callable(fn):
            value = fn()
            if isinstance(value, str): value = value.encode()
            if isinstance(value, (bytes, bytearray)):
                return bytes(value), name
    return repr(package).encode(), "repr-fallback"


def _verify_exact_gate(candidate) -> dict:
    """Numerically compare every emitted two-qubit decomposition to Qiskit."""
    from qiskit import QuantumCircuit
    from qiskit.quantum_info import Operator
    from qiskit.circuit.library import XXPlusYYGate
    errors = []
    for (a, b), theta in zip(candidate.graph_edges, candidate.parameters):
        ref = QuantumCircuit(2)
        ref.append(XXPlusYYGate(2 * float(theta), 0), [0, 1])
        got = QuantumCircuit(2)
        got.rz(-math.pi / 2, 1); got.rx(math.pi / 2, 1); got.rz(math.pi / 2, 1); got.s(0)
        got.cx(1, 0); got.ry(-float(theta), 1); got.ry(-float(theta), 0); got.cx(1, 0)
        got.sdg(0); got.rz(-math.pi / 2, 1); got.rx(-math.pi / 2, 1); got.rz(math.pi / 2, 1)
        errors.append(float(np.linalg.norm(Operator(ref).data - Operator(got).data)))
    maximum = max(errors, default=0.0)
    return {"status": "pass" if maximum <= 1e-12 else "fail", "max_frobenius_error": maximum,
            "tolerance": 1e-12, "gates_per_hop": {"reference": 1, "emitted_two_qubit": 2,
                                                     "old_emitted_two_qubit": 4}}


def _verify_sector_preservation(candidate) -> dict:
    """Check that every hop preserves its spin block and its local number."""
    from qiskit.circuit.library import XXPlusYYGate
    number = np.diag([0, 1, 1, 2]).astype(complex)
    errors = []
    cross_spin = []
    for (a, b), theta in zip(candidate.graph_edges, candidate.parameters):
        gate = np.asarray(XXPlusYYGate(2 * float(theta), 0).to_matrix(), dtype=complex)
        errors.append(float(np.linalg.norm(gate @ number - number @ gate)))
        if (a < 20) != (b < 20):
            cross_spin.append([a, b])
    maximum = max(errors, default=0.0)
    return {"status": "pass" if maximum <= 1e-12 and not cross_spin else "fail",
            "max_local_number_commutator": maximum, "cross_spin_edges": cross_spin,
            "initial_sector": {"n_alpha": 15, "n_beta": 15},
            "preserved_sectors": ["N_alpha", "N_beta"]}


def preflight(output_dir: str | Path = "results/budget_sqd_2fe2s", project_name: str = "budget-sqd-2fe2s-helios-costing", online: bool = False) -> dict:
    """Compile, upload, and cost all eight candidates; never execute a job."""
    out = Path(output_dir)
    cached = out / "helios_syntax_checker_costs.json"
    if not online and cached.exists():
        return json.loads(cached.read_text(encoding="utf-8"))
    source_dir = out / "guppy_programs"; rows = []
    discovery = _nexus_device_discovery()
    import qnexus as qnx
    project = qnx.projects.get_or_create(name=project_name)
    qnx.context.set_active_project(project)
    project_record = {"name": project_name, "id": str(getattr(project, "id", "")), "repr": repr(project)}
    for candidate in build_circuit_pool():
        source = _source_for_candidate(candidate)
        source_hash = hashlib.sha256(source.encode()).hexdigest()
        source_path = source_dir / f"{candidate.candidate_id}.py"
        gate_check = _verify_exact_gate(candidate)
        row = {"candidate_id": candidate.candidate_id, "system_name": "Helios-1",
               "syntax_checker": "Helios-1SC", "source_sha256": source_hash,
               "source_path": str(source_path.relative_to(out)), "parameter_hash": candidate.parameter_hash,
               "exact_xxplusyy_check": gate_check,
               "particle_number_sector_check": _verify_sector_preservation(candidate),
               "native_two_qubit_strategy": "exact two-CNOT XXPlusYY decomposition; Helios ZZPhase lowering",
               "shots": {}}
        try:
            package = _compile_guppy(source, source_path)
            package_raw, serialization = _package_bytes(package)
            row.update({"status": "compiled", "hugr_sha256": hashlib.sha256(package_raw).hexdigest(),
                        "hugr_serialization": serialization, "guppy_package_type": type(package).__name__})
            ref = qnx.hugr.upload(hugr_package=package, name=candidate.candidate_id, project=project)
            row["hugr_ref"] = {"id": str(getattr(ref, "id", "")), "repr": repr(ref)}
            for shots in (10, 100, 200):
                try:
                    result = qnx.hugr.cost_confidence(programs=[ref], n_shots=[shots], project=project, system_name="Helios-1")
                    prediction, confidence = map(float, result[0])
                    row["shots"][str(shots)] = {"status": "ok", "predicted_hqc": prediction, "confidence": confidence}
                except Exception as exc:
                    row["shots"][str(shots)] = {"status": "unavailable", "error": f"{type(exc).__name__}: {exc}"}
        except Exception as exc:
            row.update({"status": "unavailable", "error": f"{type(exc).__name__}: {exc}"})
        rows.append(row)
    return {"schema_version": 2, "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "mode": "nexus_native_zero_hqc_costing", "submitted_jobs": 0, "executed_targets": [],
            "project": project_record, "nexus_device_discovery": discovery,
            "package_versions": {n: _version(n) for n in ("qnexus", "guppylang", "hugr", "quantinuum-schemas", "qiskit")},
            "candidates": rows,
            "gate": "PASS" if all(r["status"] == "compiled" and all(v.get("status") == "ok" for v in r["shots"].values()) for r in rows) else "COST_UNAVAILABLE"}

if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("--output", default="results/budget_sqd_2fe2s/helios_syntax_checker_costs.json")
    p.add_argument("--submit", action="store_true", help="Rejected: this module never submits jobs")
    args = p.parse_args()
    if args.submit: raise SystemExit("Hardware submission is intentionally disabled in this preflight tool")
    payload = preflight(Path(args.output).parent, online=True)
    Path(args.output).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    Path(args.output).with_name("helios_preflight.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    Path(args.output).with_name("helios_preflight.md").write_text("# Helios preflight\n\nNexus-native Guppy→HUGR syntax-checker costing only. No paid job or execution was submitted. See `helios_syntax_checker_costs.json` for exact estimates and confidence values; failed calls are reported as unavailable.\n", encoding="utf-8")
