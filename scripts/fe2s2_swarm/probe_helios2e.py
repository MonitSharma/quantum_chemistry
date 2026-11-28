"""Inspect Quantinuum Nexus Helios-2SC / Helios-2E configs and run a minimal safe probe.

STRICT SAFETY INVARIANT:
  Only Helios-2SC (syntax checker) and Helios-2E (emulator) are permitted.
  Real QPUs (Helios-1, Helios-2, H2-1, H2-2, etc.) are unconditionally blocked.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import os
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ALLOWED_SYSTEMS = frozenset({"Helios-2SC", "Helios-2E"})


def _assert_safe_config(config) -> None:
    name = getattr(config, "system_name", None) or getattr(config, "device_name", None)
    if name not in ALLOWED_SYSTEMS:
        raise RuntimeError(f"BLOCKED: target {name!r} is not in allowed set {sorted(ALLOWED_SYSTEMS)}")
    if hasattr(config, "targets_hardware_device") and config.targets_hardware_device():
        raise RuntimeError(f"BLOCKED: config targets hardware device ({name!r})")


def _compile_guppy_source(source: str, func_name: str = "main"):
    with tempfile.TemporaryDirectory(prefix="helios2-probe-") as tmpdir:
        src_path = Path(tmpdir) / "probe_prog.py"
        src_path.write_text(source, encoding="utf-8")
        spec = importlib.util.spec_from_file_location("_probe_prog", str(src_path))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        pkg = getattr(mod, func_name).compile()
    return pkg


def make_4q_bell_guppy() -> str:
    return """from guppylang import guppy
from guppylang.std.quantum import qubit, cx, h, ry, measure
from guppylang.std.angles import angle
from guppylang.std.builtins import result

@guppy
def main() -> None:
    q0 = qubit()
    q1 = qubit()
    q2 = qubit()
    q3 = qubit()
    h(q0)
    cx(q0, q1)
    ry(q2, angle(0.25))
    cx(q2, q3)
    result("q00", measure(q0))
    result("q01", measure(q1))
    result("q02", measure(q2))
    result("q03", measure(q3))
"""


def _extract_shots(res, n_qubits: int) -> np.ndarray:
    if hasattr(res, "get_shots"):
        return np.asarray(res.get_shots(), dtype=np.uint8)
    rows = []
    shots_iter = res.results if hasattr(res, "results") else res
    for shot in shots_iter:
        entries = dict(shot.entries) if hasattr(shot, "entries") else dict(shot)
        rows.append([int(entries.get(f"q{i:02d}", 0)) for i in range(n_qubits)])
    return np.asarray(rows, dtype=np.uint8)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default="fe2s2-swarm-helios2e-calib")
    ap.add_argument("--run-probe", action="store_true", help="Run minimal 4q Helios-2SC + Helios-2E probe")
    ap.add_argument("--shots", type=int, default=100)
    ap.add_argument("--out", default="results/fe2s2_swarm/helios2e_probe.json")
    args = ap.parse_args()

    import qnexus as qnx

    # Inspect KNOWN_NEXUS_HELIOS_EMULATORS and HeliosConfig validation
    known_emus = None
    for mod_name, mod in list(sys.modules.items()):
        if mod_name.startswith("qnexus") and hasattr(mod, "KNOWN_NEXUS_HELIOS_EMULATORS"):
            known_emus = getattr(mod, "KNOWN_NEXUS_HELIOS_EMULATORS")
            break

    helios_devices = {}
    for d in qnx.devices.get_all():
        if "Helios-2" in str(d.device_name):
            helios_devices[str(d.device_name)] = d.model_dump(mode="json")

    report = {
        "schema": "helios2e-probe/1",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "qnexus_version": importlib.metadata.version("qnexus"),
        "guppylang_version": importlib.metadata.version("guppylang"),
        "hugr_version": importlib.metadata.version("hugr"),
        "pytket_version": importlib.metadata.version("pytket"),
        "known_nexus_helios_emulators": list(known_emus) if known_emus is not None else None,
        "devices": helios_devices,
        "config_checks": {},
        "probes": {},
        "resource_ledger": {"real_qpu_submissions": 0, "emulator_shots": 0, "predicted_hqc": 0.0},
    }

    # Test constructing HeliosConfig & QuantinuumConfig locally (no submission)
    test_configs = {}
    for label, fn in [
        (
            "HeliosConfig_Helios2E_MPS_chi64_NoError",
            lambda: qnx.models.HeliosConfig(
                system_name="Helios-2E",
                emulator_config=qnx.models.HeliosEmulatorConfig(
                    simulator=qnx.models.MatrixProductStateSimulator(backend="auto", precision=64, chi=64),
                    error_model=qnx.models.NoErrorModel(),
                    runtime=qnx.models.HeliosRuntime(),
                ),
            ),
        ),
        (
            "HeliosConfig_Helios2E_MPS_chi256_QSystemError",
            lambda: qnx.models.HeliosConfig(
                system_name="Helios-2E",
                emulator_config=qnx.models.HeliosEmulatorConfig(
                    simulator=qnx.models.MatrixProductStateSimulator(backend="auto", precision=64, chi=256),
                    error_model=qnx.models.QSystemErrorModel(),
                    runtime=qnx.models.HeliosRuntime(),
                ),
            ),
        ),
        (
            "HeliosConfig_Helios2E_MPS_chi512_NoError",
            lambda: qnx.models.HeliosConfig(
                system_name="Helios-2E",
                emulator_config=qnx.models.HeliosEmulatorConfig(
                    simulator=qnx.models.MatrixProductStateSimulator(backend="auto", precision=64, chi=512),
                    error_model=qnx.models.NoErrorModel(),
                    runtime=qnx.models.HeliosRuntime(),
                ),
            ),
        ),
        (
            "HeliosConfig_Helios2SC",
            lambda: qnx.models.HeliosConfig(system_name="Helios-2SC"),
        ),
        (
            "QuantinuumConfig_Helios2E_default",
            lambda: qnx.QuantinuumConfig(device_name="Helios-2E"),
        ),
    ]:
        try:
            cfg = fn()
            _assert_safe_config(cfg)
            report["config_checks"][label] = {"ok": True, "dump": cfg.model_dump(mode="json")}
            test_configs[label] = cfg
        except Exception as exc:
            report["config_checks"][label] = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}

    if args.run_probe:
        project = qnx.projects.get_or_create(name=args.project)
        qnx.context.set_active_project(project)
        report["project"] = {"name": args.project, "id": str(project.id)}

        src = make_4q_bell_guppy()
        pkg = _compile_guppy_source(src)
        hugr_ref = qnx.hugr.upload(hugr_package=pkg, name=f"probe_4q_bell_{int(time.time())}", project=project)
        report["probes"]["hugr_ref_id"] = str(hugr_ref.id)

        # 1. Cost check
        for target_cost in ("Helios-2E", "Helios-2", "Helios-1"):
            try:
                est = qnx.hugr.cost_confidence(
                    programs=[hugr_ref], n_shots=[args.shots], project=project, system_name=target_cost
                )
                report["probes"][f"cost_{target_cost}"] = {"ok": True, "estimate": str(est)}
            except Exception as exc:
                report["probes"][f"cost_{target_cost}"] = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}

        # 2. Free Helios-2SC syntax check
        sc_cfg = test_configs["HeliosConfig_Helios2SC"]
        _assert_safe_config(sc_cfg)
        try:
            t0 = time.time()
            job_sc = qnx.start_execute_job(
                programs=[hugr_ref],
                n_shots=[10],
                backend_config=sc_cfg,
                name="probe_4q_helios2sc",
                project=project,
                n_qubits=[4],
            )
            qnx.jobs.wait_for(job_sc)
            st_sc = qnx.jobs.status(job_sc)
            report["probes"]["helios2sc"] = {
                "ok": True,
                "job_id": str(job_sc.id),
                "status": str(st_sc),
                "wall_s": time.time() - t0,
            }
        except Exception as exc:
            report["probes"]["helios2sc"] = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}

        # 3. Minimal 4q Helios-2E execution: NoErrorModel + MPS chi=64 AND QSystemErrorModel + MPS chi=64
        for mode_label, cfg_key in [
            ("helios2e_mps64_noiseless", "HeliosConfig_Helios2E_MPS_chi64_NoError"),
            ("helios2e_mps64_qsystem_noisy", "HeliosConfig_Helios2E_MPS_chi256_QSystemError"),
        ]:
            cfg = test_configs[cfg_key]
            _assert_safe_config(cfg)
            try:
                t0 = time.time()
                job = qnx.start_execute_job(
                    programs=[hugr_ref],
                    n_shots=[args.shots],
                    backend_config=cfg,
                    name=f"probe_4q_{mode_label}",
                    project=project,
                    n_qubits=[4],
                )
                qnx.jobs.wait_for(job)
                st = qnx.jobs.status(job)
                results = qnx.jobs.results(job)
                res_obj = results[0].download_result()
                shots = _extract_shots(res_obj, 4)
                # Expected for Bell(q0,q1) x Ry(pi/4)|0> CNOT (q2,q3):
                # P(q0==q1) = 1.0, P(q2==q3) = 1.0, P(q2=1) = sin^2(pi/8) = 0.1464466
                bell_match = float(np.mean(shots[:, 0] == shots[:, 1]))
                cnot_match = float(np.mean(shots[:, 2] == shots[:, 3]))
                p_q2_one = float(np.mean(shots[:, 2] == 1))
                report["probes"][mode_label] = {
                    "ok": True,
                    "job_id": str(job.id),
                    "status": str(st),
                    "wall_s": time.time() - t0,
                    "n_shots": int(len(shots)),
                    "bell_match_rate": bell_match,
                    "cnot_match_rate": cnot_match,
                    "p_q2_one": p_q2_one,
                    "expected_p_q2_one": float(np.sin(np.pi / 8) ** 2),
                    "config_used": cfg.model_dump(mode="json"),
                }
                report["resource_ledger"]["emulator_shots"] += int(len(shots))
            except Exception as exc:
                report["probes"][mode_label] = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, default=str) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, default=str))


if __name__ == "__main__":
    main()
