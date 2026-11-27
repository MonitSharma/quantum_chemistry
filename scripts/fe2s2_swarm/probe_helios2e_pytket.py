"""Test pytket Circuit -> Helios-2SC / Helios-2E via HeliosConfig (and QuantinuumConfig).

STRICT SAFETY INVARIANT:
  Only Helios-2SC and Helios-2E are permitted. ZERO real QPU submissions.
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import qnexus as qnx
from pytket import Circuit

ALLOWED_SYSTEMS = frozenset({"Helios-2SC", "Helios-2E"})


def _assert_safe(cfg):
    name = getattr(cfg, "system_name", None) or getattr(cfg, "device_name", None)
    if name not in ALLOWED_SYSTEMS:
        raise RuntimeError(f"BLOCKED target: {name!r}")
    if hasattr(cfg, "targets_hardware_device") and cfg.targets_hardware_device():
        raise RuntimeError(f"BLOCKED hardware target: {name!r}")


def make_4q_pytket() -> Circuit:
    c = Circuit(4, 4)
    c.H(0)
    c.CX(0, 1)
    c.Ry(0.25, 2)  # pytket uses half-turns: 0.25 * pi = pi/4
    c.CX(2, 3)
    c.measure_all()
    return c


def main():
    project = qnx.projects.get_or_create(name="fe2s2-swarm-helios2e-calib")
    qnx.context.set_active_project(project)

    circ = make_4q_pytket()
    ref = qnx.circuits.upload(circuit=circ, name=f"probe_4q_pytket_{int(time.time())}", project=project)

    report = {
        "schema": "helios2e-pytket-probe/1",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "circuit_ref_id": str(ref.id),
        "tests": {},
        "resource_ledger": {"real_qpu_submissions": 0, "emulator_shots": 0},
    }

    # Test 1: Compile for Helios-2SC and Helios-2E using HeliosConfig
    for label, cfg in [
        ("compile_HeliosConfig_Helios2SC", qnx.models.HeliosConfig(system_name="Helios-2SC")),
        (
            "compile_HeliosConfig_Helios2E_MPS64_NoErr",
            qnx.models.HeliosConfig(
                system_name="Helios-2E",
                emulator_config=qnx.models.HeliosEmulatorConfig(
                    simulator=qnx.models.MatrixProductStateSimulator(backend="auto", precision=64, chi=64),
                    error_model=qnx.models.NoErrorModel(),
                    runtime=qnx.models.HeliosRuntime(),
                ),
            ),
        ),
        (
            "compile_QuantinuumConfig_Helios2E",
            qnx.QuantinuumConfig(device_name="Helios-2E", noisy_simulation=False),
        ),
    ]:
        _assert_safe(cfg)
        try:
            t0 = time.time()
            comp_refs = qnx.compile(
                programs=[ref],
                name=f"probe_{label}",
                optimisation_level=2,
                backend_config=cfg,
                project=project,
            )
            comp_circ = comp_refs[0].download_circuit()
            report["tests"][label] = {
                "ok": True,
                "wall_s": time.time() - t0,
                "compiled_ref_id": str(comp_refs[0].id),
                "n_gates": comp_circ.n_gates,
                "n_2qb_gates": comp_circ.n_2qb_gates(),
                "gates_by_type": {str(k): int(v) for k, v in comp_circ.gate_count_by_type().items()}
                if hasattr(comp_circ, "gate_count_by_type")
                else None,
            }
            # Try cost on compiled circuit
            try:
                c_est = qnx.circuits.cost(
                    circuit_ref=comp_refs[0], n_shots=100, backend_config=cfg, syntax_checker="Helios-2SC"
                )
                report["tests"][label]["cost_100_shots"] = c_est
            except Exception as exc_c:
                report["tests"][label]["cost_err"] = f"{type(exc_c).__name__}: {exc_c}"

            # If HeliosConfig_Helios2SC, run syntax check execute
            if label == "compile_HeliosConfig_Helios2SC":
                try:
                    t1 = time.time()
                    job = qnx.start_execute_job(
                        programs=comp_refs,
                        n_shots=[10],
                        backend_config=cfg,
                        name="probe_exec_helios2sc",
                        project=project,
                    )
                    qnx.jobs.wait_for(job)
                    report["tests"]["exec_Helios2SC"] = {
                        "ok": True,
                        "job_id": str(job.id),
                        "status": str(qnx.jobs.status(job)),
                        "wall_s": time.time() - t1,
                    }
                except Exception as exc_e:
                    report["tests"]["exec_Helios2SC"] = {"ok": False, "error": f"{type(exc_e).__name__}: {exc_e}"}

            # If HeliosConfig_Helios2E_MPS64_NoErr, run 100 shots with max_cost=[50]
            if label == "compile_HeliosConfig_Helios2E_MPS64_NoErr":
                for exec_label, exec_cfg in [
                    ("exec_Helios2E_MPS64_NoErr", cfg),
                    (
                        "exec_Helios2E_MPS64_QSystemErr",
                        qnx.models.HeliosConfig(
                            system_name="Helios-2E",
                            emulator_config=qnx.models.HeliosEmulatorConfig(
                                simulator=qnx.models.MatrixProductStateSimulator(backend="auto", precision=64, chi=64),
                                error_model=qnx.models.QSystemErrorModel(),
                                runtime=qnx.models.HeliosRuntime(),
                            ),
                        ),
                    ),
                ]:
                    _assert_safe(exec_cfg)
                    try:
                        t1 = time.time()
                        job = qnx.start_execute_job(
                            programs=comp_refs,
                            n_shots=[100],
                            backend_config=exec_cfg,
                            name=f"probe_{exec_label}",
                            project=project,
                            max_cost=[50],
                        )
                        qnx.jobs.wait_for(job)
                        res = qnx.jobs.results(job)[0].download_result()
                        shots = np.asarray(res.get_shots(), dtype=np.uint8)
                        report["tests"][exec_label] = {
                            "ok": True,
                            "job_id": str(job.id),
                            "status": str(qnx.jobs.status(job)),
                            "wall_s": time.time() - t1,
                            "n_shots": int(len(shots)),
                            "bell_match_rate": float(np.mean(shots[:, 0] == shots[:, 1])),
                            "cnot_match_rate": float(np.mean(shots[:, 2] == shots[:, 3])),
                            "p_q2_one": float(np.mean(shots[:, 2] == 1)),
                            "expected_p_q2_one": float(np.sin(np.pi / 8) ** 2),
                            "config_dump": exec_cfg.model_dump(mode="json"),
                        }
                        report["resource_ledger"]["emulator_shots"] += int(len(shots))
                    except Exception as exc_e:
                        report["tests"][exec_label] = {"ok": False, "error": f"{type(exc_e).__name__}: {exc_e}"}

        except Exception as exc:
            report["tests"][label] = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}

    out_path = Path("results/fe2s2_swarm/helios2e_pytket_probe.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, default=str) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, default=str))


if __name__ == "__main__":
    main()
