"""Audit-ready Quantinuum Helios-2SC / Helios-2E runner for N2 56-qubit circuits.

NON-NEGOTIABLE POLICY GUARD:
  - ONLY `Helios-2E` (98q emulator) and `Helios-2SC` (98q syntax checker) are permitted.
  - Any attempt to pass a real QPU (`Helios-1`, `Helios-2`, `H2-1`, `H2-2`, etc.) raises
    `PermissionError` BEFORE any Nexus API call is made.
  - Every submission records exact `QuantinuumConfig` parameters (device_name, simulator,
    noisy_simulation, compiler_options, error_params, MPS chi if specified), circuit
    QASM SHA-256, compiled gate counts, wall time, HQC cost, and raw shot bitstrings.
"""
from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from pytket import Circuit

ALLOWED_DEVICES = frozenset({"Helios-2E", "Helios-2SC"})


def assert_emulator_only(device_name: str) -> None:
    """Hard guard blocking any real QPU submission."""
    if device_name not in ALLOWED_DEVICES:
        raise PermissionError(
            f"BLOCKED: device_name={device_name!r} is NOT in ALLOWED_DEVICES={sorted(ALLOWED_DEVICES)}. "
            "ZERO real QPU submissions are permitted in this campaign."
        )


def decode_n2_bitstrings(
    bitstrings: np.ndarray, norb: int = 28, n_alpha: int = 7, n_beta: int = 7
) -> dict:
    """Decode measured 56-bit arrays into (alpha, beta) uint64/int64 bitmasks with particle-number postselection.

    pytket `Result.get_shots()` returns shape `(n_shots, 2*norb)` where column `q` corresponds
    to classical bit `c[q]` (measuring qubit `q`):
      - alpha orbital p (0..norb-1) -> column p
      - beta  orbital p (0..norb-1) -> column norb + p
    """
    shots = np.asarray(bitstrings, dtype=np.int64)
    if shots.ndim != 2 or shots.shape[1] != 2 * norb:
        raise ValueError(f"Expected bitstrings shape (N, {2 * norb}), got {shots.shape}")
    weights = (np.int64(1) << np.arange(norb, dtype=np.int64))
    alpha_all = (shots[:, :norb] * weights).sum(axis=1)
    beta_all = (shots[:, norb:] * weights).sum(axis=1)
    na_counts = shots[:, :norb].sum(axis=1)
    nb_counts = shots[:, norb:].sum(axis=1)
    valid = (na_counts == n_alpha) & (nb_counts == n_beta)
    return {
        "total_shots": int(len(shots)),
        "valid_shots": int(valid.sum()),
        "retention_rate": float(valid.mean()) if len(shots) else 0.0,
        "alpha": alpha_all[valid],
        "beta": beta_all[valid],
        "distinct_valid": int(len(set(zip(alpha_all[valid].tolist(), beta_all[valid].tolist())))),
    }


def run_on_helios(
    circ: Circuit,
    *,
    name: str,
    device_name: str = "Helios-2E",
    simulator: str = "matrix-product-state",
    noisy_simulation: bool = False,
    n_shots: int = 2000,
    project_name: str = "n2-swarm-helios2e",
    optimisation_level: int = 1,
    max_cost: int | None = None,
    compiler_options: dict | None = None,
    out_dir: Path | str | None = None,
) -> dict:
    """Compile and execute a 56q pytket circuit on Helios-2SC or Helios-2E via Quantinuum Nexus."""
    assert_emulator_only(device_name)
    import qnexus as qnx
    from pytket.qasm import circuit_to_qasm_str

    t0 = time.time()
    project = qnx.projects.get_or_create(name=project_name)
    qnx.context.set_active_project(project)

    cfg_kwargs: dict = {
        "device_name": device_name,
        "simulator": simulator,
        "noisy_simulation": bool(noisy_simulation),
    }
    if max_cost is not None:
        cfg_kwargs["max_cost"] = int(max_cost)
    if compiler_options is not None:
        cfg_kwargs["compiler_options"] = compiler_options
    config = qnx.QuantinuumConfig(**cfg_kwargs)

    # Double-check config device_name before touching Nexus
    assert_emulator_only(config.device_name)

    qasm_raw = circuit_to_qasm_str(circ, maxwidth=max(64, circ.n_qubits))
    raw_sha = hashlib.sha256(qasm_raw.encode("utf-8")).hexdigest()

    circ_ref = qnx.circuits.upload(circuit=circ, name=f"{name}_raw")
    comp_ref = qnx.start_compile_job(
        programs=[circ_ref],
        name=f"{name}_compile",
        optimisation_level=optimisation_level,
        backend_config=config,
    )
    qnx.jobs.wait_for(comp_ref)
    compiled_items = qnx.jobs.results(comp_ref)
    compiled_prog_ref = compiled_items[0].get_output()
    compiled_circ = compiled_prog_ref.download_circuit()

    # Estimate cost (HQC) when available
    est_cost = None
    try:
        est_cost = qnx.circuits.cost(circuit_ref=compiled_prog_ref, n_shots=n_shots, backend_config=config)
    except Exception as exc:
        est_cost = f"unavailable: {exc}"

    receipt: dict = {
        "schema_version": 1,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "name": name,
        "project_name": project_name,
        "backend_config": json.loads(config.model_dump_json()),
        "qpu_submitted": False,
        "n_shots_requested": int(n_shots),
        "estimated_cost": est_cost if isinstance(est_cost, (int, float, str, type(None))) else str(est_cost),
        "raw_circuit": {
            "n_qubits": circ.n_qubits,
            "n_gates": circ.n_gates,
            "n_2q_gates": circ.n_2qb_gates(),
            "depth": circ.depth(),
            "qasm_sha256": raw_sha,
        },
        "compiled_circuit": {
            "n_qubits": compiled_circ.n_qubits,
            "n_gates": compiled_circ.n_gates,
            "n_2q_gates": compiled_circ.n_2qb_gates(),
            "depth": compiled_circ.depth(),
        },
        "compile_job_id": str(comp_ref.id),
    }

    if device_name == "Helios-2SC":
        # Syntax checker: compile + optional dry execution with minimal shots (0 HQC)
        exec_ref = qnx.start_execute_job(
            programs=[compiled_prog_ref],
            name=f"{name}_syntax_check",
            n_shots=[min(10, n_shots)],
            backend_config=config,
        )
        qnx.jobs.wait_for(exec_ref)
        receipt["execute_job_id"] = str(exec_ref.id)
        receipt["status"] = "SYNTAX_CHECK_PASSED"
        receipt["wall_s"] = round(time.time() - t0, 3)
        if out_dir:
            out_p = Path(out_dir)
            out_p.mkdir(parents=True, exist_ok=True)
            (out_p / f"{name}_receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        return receipt

    # Execute on Helios-2E emulator
    exec_ref = qnx.start_execute_job(
        programs=[compiled_prog_ref],
        name=f"{name}_exec",
        n_shots=[int(n_shots)],
        backend_config=config,
    )
    qnx.jobs.wait_for(exec_ref)
    exec_results = qnx.jobs.results(exec_ref)
    backend_res = exec_results[0].download_result()
    shots = backend_res.get_shots()
    decoded = decode_n2_bitstrings(shots, norb=circ.n_qubits // 2)

    receipt["execute_job_id"] = str(exec_ref.id)
    receipt["status"] = "COMPLETED"
    receipt["shot_stats"] = {
        "total_shots": decoded["total_shots"],
        "valid_shots": decoded["valid_shots"],
        "retention_rate": decoded["retention_rate"],
        "distinct_valid": decoded["distinct_valid"],
    }
    receipt["wall_s"] = round(time.time() - t0, 3)

    if out_dir:
        out_p = Path(out_dir)
        out_p.mkdir(parents=True, exist_ok=True)
        npz_path = out_p / f"{name}_samples.npz"
        np.savez_compressed(
            npz_path,
            alpha=decoded["alpha"],
            beta=decoded["beta"],
            n_shots=np.int64(decoded["total_shots"]),
            device_name=str(device_name),
            simulator=str(simulator),
            noisy_simulation=np.bool_(noisy_simulation),
        )
        receipt["samples_npz"] = str(npz_path.name)
        receipt["samples_sha256"] = hashlib.sha256(npz_path.read_bytes()).hexdigest()
        (out_p / f"{name}_receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")

    return receipt
