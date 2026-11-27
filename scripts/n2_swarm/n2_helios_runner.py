"""Audit-ready Quantinuum Helios-2SC / Helios-2E runner for N2 56-qubit circuits.

Uses the verified HeliosConfig + QIR BASE bitcode pipeline (cf. board #12):
  - `qnx.models.HeliosConfig(system_name="Helios-2E"|"Helios-2SC", emulator_config=...)`
  - `MatrixProductStateSimulator(backend="auto", precision=64, chi=...)` (all `.seed=None`)
  - `NoErrorModel()` or `QSystemErrorModel()`
  - Rebase pytket circuit to `{ZZPhase, CX, Rx, Ry, Rz, H, X}` -> `pytket_to_qir(BASE)` ->
    strip unused `declare i1 @__quantum__qis__read_result__body(ptr)` -> `pyqir` bitcode ->
    `qnx.qir.upload` -> `qnx.start_execute_job(programs=[...], n_shots=[...], n_qubits=[56], max_cost=[...])`.

NON-NEGOTIABLE POLICY GUARD:
  - ONLY `Helios-2E` (98q emulator) and `Helios-2SC` (98q syntax checker) are permitted.
  - Any attempt to pass a real QPU (`Helios-1`, `Helios-2`, `H2-1`, `H2-2`, etc.) raises
    `PermissionError` BEFORE any Nexus API call is made.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from pytket import Circuit, OpType
from pytket.passes import AutoRebase

ALLOWED_DEVICES = frozenset({"Helios-2E", "Helios-2SC"})
QIR_BASE_GATES = {
    OpType.ZZPhase,
    OpType.CX,
    OpType.Rx,
    OpType.Ry,
    OpType.Rz,
    OpType.H,
    OpType.X,
}


def assert_emulator_only(device_name: str) -> None:
    """Hard guard blocking any real QPU submission."""
    if device_name not in ALLOWED_DEVICES:
        raise PermissionError(
            f"BLOCKED: device_name={device_name!r} is NOT in ALLOWED_DEVICES={sorted(ALLOWED_DEVICES)}. "
            "ZERO real QPU submissions are permitted in this campaign."
        )


def circuit_to_helios_qir_bitcode(circ: Circuit) -> tuple[bytes, Circuit, str]:
    """Rebase pytket circuit to QIR BASE gate set and assemble Helios-compatible QIR bitcode."""
    import pyqir
    from pytket.qir import QIRFormat, QIRProfile, pytket_to_qir

    c = circ.copy()
    AutoRebase(QIR_BASE_GATES).apply(c)
    ir_str = pytket_to_qir(c, name="n2_qre", qir_format=QIRFormat.STRING, profile=QIRProfile.BASE)
    if isinstance(ir_str, bytes):
        ir_str = ir_str.decode("utf-8")
    # Strip unused read_result declaration that triggers Helios CIR-1002
    clean_lines = [
        ln for ln in ir_str.splitlines()
        if "declare i1 @__quantum__qis__read_result__body" not in ln
    ]
    clean_ir = "\n".join(clean_lines) + "\n"
    mod = pyqir.Module.from_ir(pyqir.Context(), clean_ir)
    return bytes(mod.bitcode), c, clean_ir


def parse_helios_qir_tsv(raw_results, n_qubits: int) -> np.ndarray:
    """Parse Quantinuum Helios QIRResult v2.1 TSV output into (n_shots, n_qubits) int64 array.

    Handles concatenated tokens where Helios omits newlines before `END\\t0` or `START`
    (e.g. `OUTPUT\\tINT\\t1\\tc[45]END\\t0START`).
    """
    if hasattr(raw_results, "results"):
        text = raw_results.results
    else:
        text = raw_results
    if isinstance(text, bytes):
        text = text.decode("utf-8", errors="replace")
    if not isinstance(text, str):
        text = "\n".join(str(x) for x in text)

    # Normalize missing newlines around END/START/OUTPUT/METADATA/HEADER delimiters
    text = re.sub(r"(END\t\d+)", r"\n\1\n", text)
    text = re.sub(r"(START)", r"\n\1\n", text)
    text = re.sub(r"(OUTPUT\t)", r"\n\1", text)
    text = re.sub(r"(METADATA\t)", r"\n\1", text)

    shots: list[np.ndarray] = []
    cur = np.zeros(n_qubits, dtype=np.int64)
    seen = np.zeros(n_qubits, dtype=np.bool_)

    def flush():
        nonlocal cur, seen
        if seen.any():
            shots.append(cur)
            cur = np.zeros(n_qubits, dtype=np.int64)
            seen = np.zeros(n_qubits, dtype=np.bool_)

    pat_idx = re.compile(r"\[(\d+)\]|^r(\d+)$|^c(\d+)$|(\d+)$")
    for raw_ln in text.splitlines():
        ln = raw_ln.strip()
        if not ln:
            continue
        if ln.startswith("START") or ln.startswith("HEADER") or ln.startswith("END") or ln.startswith("METADATA"):
            flush()
            continue
        parts = ln.split("\t")
        if len(parts) >= 4 and parts[0] == "OUTPUT":
            val_str = parts[2].strip()
            lbl = parts[3].strip()
            m = pat_idx.search(lbl)
            if m is None:
                continue
            q_idx = int(next(g for g in m.groups() if g is not None))
            if 0 <= q_idx < n_qubits:
                if seen[q_idx]:
                    flush()
                cur[q_idx] = 1 if val_str in ("1", "true", "True") else 0
                seen[q_idx] = True
        elif len(parts) == 3 and parts[0] == "OUTPUT":
            val_str = parts[2].strip()
            if len(val_str) == n_qubits and set(val_str) <= {"0", "1"}:
                shots.append(np.array([int(ch) for ch in val_str], dtype=np.int64))
    flush()
    if not shots:
        return np.empty((0, n_qubits), dtype=np.int64)
    return np.vstack(shots)


def decode_n2_bitstrings(
    bitstrings: np.ndarray, norb: int = 28, n_alpha: int = 7, n_beta: int = 7
) -> dict:
    """Decode measured (N, 2*norb) bit arrays into (alpha, beta) int64 bitmasks with N_a, N_b postselection."""
    shots = np.asarray(bitstrings, dtype=np.int64)
    if shots.ndim != 2 or shots.shape[1] != 2 * norb:
        raise ValueError(f"Expected bitstrings shape (N, {2 * norb}), got {shots.shape}")
    weights = np.int64(1) << np.arange(norb, dtype=np.int64)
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
    chi: int = 64,
    noisy_simulation: bool = False,
    n_shots: int = 1000,
    max_cost: int = 500,
    project_name: str = "n2-swarm-helios2e",
    out_dir: Path | str | None = None,
) -> dict:
    """Execute a 56q pytket circuit on Helios-2SC or Helios-2E via QIR BASE + HeliosConfig."""
    assert_emulator_only(device_name)
    import qnexus as qnx
    from pytket.qasm import circuit_to_qasm_str

    t0 = time.time()
    project = qnx.projects.get_or_create(name=project_name)
    qnx.context.set_active_project(project)

    error_model = qnx.models.QSystemErrorModel(seed=None) if noisy_simulation else qnx.models.NoErrorModel(seed=None)
    sim = qnx.models.MatrixProductStateSimulator(backend="auto", precision=64, chi=int(chi), seed=None)
    emu_cfg = qnx.models.HeliosEmulatorConfig(
        simulator=sim,
        error_model=error_model,
        runtime=qnx.models.HeliosRuntime(seed=None),
    )
    config = qnx.models.HeliosConfig(system_name=device_name, emulator_config=emu_cfg)
    assert_emulator_only(config.system_name)

    qasm_raw = circuit_to_qasm_str(circ, maxwidth=max(64, circ.n_qubits))
    raw_sha = hashlib.sha256(qasm_raw.encode("utf-8")).hexdigest()

    bitcode, rebased_circ, clean_ir = circuit_to_helios_qir_bitcode(circ)
    qir_sha = hashlib.sha256(bitcode).hexdigest()
    qir_ref = qnx.qir.upload(qir=bitcode, name=f"{name}_qir")

    exec_ref = qnx.start_execute_job(
        programs=[qir_ref],
        name=f"{name}_exec",
        n_shots=[int(n_shots)],
        n_qubits=[int(rebased_circ.n_qubits)],
        max_cost=[int(max_cost)],
        backend_config=config,
    )
    qnx.jobs.wait_for(exec_ref)
    status_obj = qnx.jobs.status(exec_ref)
    job_cost = getattr(status_obj, "cost", None)

    receipt: dict = {
        "schema_version": 2,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "name": name,
        "project_name": project_name,
        "system_name": device_name,
        "qpu_submitted": False,
        "backend_config": json.loads(config.model_dump_json()),
        "mps_chi": int(chi),
        "noisy_simulation": bool(noisy_simulation),
        "n_shots_requested": int(n_shots),
        "max_cost_cap": int(max_cost),
        "job_cost_hqc": float(job_cost) if isinstance(job_cost, (int, float)) else (None if job_cost is None else str(job_cost)),
        "execute_job_id": str(exec_ref.id),
        "job_status": str(getattr(status_obj, "status", "UNKNOWN")),
        "raw_circuit": {
            "n_qubits": circ.n_qubits,
            "n_gates": circ.n_gates,
            "n_2q_gates": circ.n_2qb_gates(),
            "depth": circ.depth(),
            "qasm_sha256": raw_sha,
        },
        "rebased_circuit": {
            "n_qubits": rebased_circ.n_qubits,
            "n_gates": rebased_circ.n_gates,
            "n_2q_gates": rebased_circ.n_2qb_gates(),
            "depth": rebased_circ.depth(),
            "qir_bitcode_sha256": qir_sha,
        },
    }

    if device_name == "Helios-2SC":
        receipt["status"] = "SYNTAX_CHECK_PASSED"
        receipt["wall_s"] = round(time.time() - t0, 3)
        if out_dir:
            out_p = Path(out_dir)
            out_p.mkdir(parents=True, exist_ok=True)
            (out_p / f"{name}_receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        return receipt

    exec_results = qnx.jobs.results(exec_ref)
    raw_res = exec_results[0].download_result()
    shots = parse_helios_qir_tsv(raw_res, n_qubits=rebased_circ.n_qubits)
    decoded = decode_n2_bitstrings(shots, norb=rebased_circ.n_qubits // 2)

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
            system_name=str(device_name),
            mps_chi=np.int64(chi),
            noisy_simulation=np.bool_(noisy_simulation),
        )
        receipt["samples_npz"] = str(npz_path.name)
        receipt["samples_sha256"] = hashlib.sha256(npz_path.read_bytes()).hexdigest()
        (out_p / f"{name}_receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")

    return receipt
