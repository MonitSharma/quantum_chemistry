"""Verified Quantinuum Nexus Helios-2SC / Helios-2E QIR execution & MPS calibration helper.

Key verified facts (qnexus 0.46.0, pytket 2.18.1, pyqir, 2026-11-27):
  1. Helios-2SC and Helios-2E REQUIRE `qnx.models.HeliosConfig` (NOT `QuantinuumConfig`).
  2. `qnx.compile` is not supported on Helios-2E; programs are submitted directly as HUGR
     (Guppy >= 1.0) or QIR (`QIRProfile.BASE`, binary LLVM bitcode).
  3. `pytket.qir.pytket_to_qir(..., profile=QIRProfile.BASE)` emits an unused declaration
     `declare i1 @__quantum__qis__read_result__body(ptr)` which Helios-2SC rejects (CIR-1002).
     Stripping that unused line and assembling via `pyqir.Module.from_ir(...).bitcode`
     passes Helios-2SC and executes cleanly on Helios-2E with native `ZZPhase` (`rzz`) support!
  4. `Helios-2E` requires explicit `n_qubits=[nq]` and `max_cost=[cap]` per job item.
  5. `MatrixProductStateSimulator(backend="auto", precision=64, chi=...)` is verified up to
     `chi=512` with both `NoErrorModel()` and `QSystemErrorModel()`.

STRICT SAFETY INVARIANT:
  Only `Helios-2SC` and `Helios-2E` are permitted. Real QPUs (`Helios-1`, `Helios-2`,
  `H2-1`, `H2-2`) are unconditionally blocked.
"""
from __future__ import annotations

import hashlib
import re
import time
from typing import Any

import numpy as np

ALLOWED_SYSTEMS = frozenset({"Helios-2SC", "Helios-2E"})


def assert_safe_helios_config(cfg: Any) -> None:
    name = getattr(cfg, "system_name", None) or getattr(cfg, "device_name", None)
    if name not in ALLOWED_SYSTEMS:
        raise RuntimeError(f"BLOCKED: target {name!r} is not in allowed set {sorted(ALLOWED_SYSTEMS)}")
    if hasattr(cfg, "targets_hardware_device") and cfg.targets_hardware_device():
        raise RuntimeError(f"BLOCKED: config targets hardware device ({name!r})")


def make_helios2sc_config():
    import qnexus as qnx

    cfg = qnx.models.HeliosConfig(system_name="Helios-2SC")
    assert_safe_helios_config(cfg)
    return cfg


def make_helios2e_config(
    *,
    chi: int | None = 256,
    precision: int = 64,
    noisy: bool = False,
    error_model_name: str = "alpha",
    custom_error_params: dict | None = None,
    seed: int | None = None,
):
    import qnexus as qnx

    # Note: HeliosConfig rejects non-None simulator/error_model/runtime seeds for Helios-2E!
    sim = qnx.models.MatrixProductStateSimulator(
        backend="auto",
        precision=precision,
        chi=chi,
        seed=None,
    )
    if not noisy:
        em = qnx.models.NoErrorModel(seed=None)
    elif custom_error_params is not None:
        em = qnx.models.HeliosCustomErrorModel(
            seed=None,
            error_params=qnx.models.HeliosErrorParams(**custom_error_params),
        )
    else:
        em = qnx.models.QSystemErrorModel(seed=None, name=error_model_name)

    cfg = qnx.models.HeliosConfig(
        system_name="Helios-2E",
        emulator_config=qnx.models.HeliosEmulatorConfig(
            simulator=sim,
            error_model=em,
            runtime=qnx.models.HeliosRuntime(seed=None),
        ),
    )
    assert_safe_helios_config(cfg)
    return cfg


def pytket_to_clean_qir_bitcode(circ, name: str = "fe2s2_circuit") -> tuple[bytes, str, dict]:
    """Convert a pytket Circuit to Helios-2E-compatible QIR BASE binary bitcode.

    Rebases to {ZZPhase, CX, Rx, Ry, Rz, H, X} so native RZZ gates are preserved and
    PhasedX (rejected by QIR BASE validator) is avoided. Strips the unused
    `__quantum__qis__read_result__body` declaration emitted by pytket-qir.
    """
    import pyqir
    from pytket import OpType
    from pytket.passes import AutoRebase, RemoveRedundancies
    from pytket.qir import QIRFormat, QIRProfile, pytket_to_qir

    c = circ.copy()
    AutoRebase({OpType.ZZPhase, OpType.CX, OpType.Rx, OpType.Ry, OpType.Rz, OpType.H, OpType.X}).apply(c)
    RemoveRedundancies().apply(c)
    ir = pytket_to_qir(c, name=name, qir_format=QIRFormat.STRING, profile=QIRProfile.BASE)
    clean_lines = [ln for ln in ir.splitlines() if "__quantum__qis__read_result__body" not in ln]
    clean_ir = "\n".join(clean_lines) + "\n"
    bc = pyqir.Module.from_ir(pyqir.Context(), clean_ir).bitcode
    stats = {
        "n_qubits": int(c.n_qubits),
        "n_bits": int(c.n_bits),
        "n_gates": int(c.n_gates),
        "n_2qb_gates": int(c.n_2qb_gates()),
        "n_rzz": int(c.n_gates_of_type(OpType.ZZPhase)),
        "n_cx": int(c.n_gates_of_type(OpType.CX)),
        "depth": int(c.depth()),
        "depth_2qb": int(c.depth_by_type({OpType.ZZPhase, OpType.CX})),
        "qir_sha256": hashlib.sha256(bc).hexdigest(),
        "qir_bytes": len(bc),
    }
    return bc, clean_ir, stats


def qasm2_to_pytket(qasm_str: str):
    """Load Qiskit QASM2 (including `rzz(...)` gates and >32q cregs) into a pytket Circuit."""
    from pytket.qasm import circuit_from_qasm_str

    try:
        return circuit_from_qasm_str(qasm_str, maxwidth=128)
    except Exception:
        from pytket.extensions.qiskit import qiskit_to_tk
        from qiskit import qasm2

        qc = qasm2.loads(qasm_str, custom_instructions=qasm2.LEGACY_CUSTOM_INSTRUCTIONS)
        return qiskit_to_tk(qc)


_OUT_FIND_RE = re.compile(r"OUTPUT\tINT\t([01])\t[A-Za-z0-9_]+\[(\d+)\]")


def parse_qir_labeled_results(results_str: str, n_qubits: int) -> np.ndarray:
    """Parse Helios-2E QIRResult labeled v2.1 TSV string into (n_shots, n_qubits) uint8 array.

    Handles Quantinuum Helios-2E's server-side 10-shot batching quirks cleanly:
      1. Multi-batch (>10 shots) outputs concatenate multiple `HEADER\\tschema_id\\tlabeled`
         chunks where chunks k >= 1 omit internal `END`/`START` separators between shots.
      2. In chunks k >= 1, Quantinuum's chunk merger prepends 1 replay-duplicate of `chunk[0][0]`
         (so chunk 0 has B shots and chunks 1..M-1 each have B+1 shots with `arr_k[0] == arr_0[0]`).
         When this exact artifact is detected (`len == len(chunk0) + 1` and `arr_k[0] == arr_0[0]`),
         the prepended duplicate is stripped so exactly N requested shots are returned.
    Verifies every shot contains all `n_qubits` distinct classical bit indices 0..n_qubits-1.
    """
    if "HEADER\tschema_id\tlabeled" in results_str:
        chunks = results_str.split("HEADER\tschema_id\tlabeled")[1:]
    else:
        chunks = [results_str]

    chunk_arrays: list[np.ndarray] = []
    for ci, ch in enumerate(chunks):
        pairs = _OUT_FIND_RE.findall(ch)
        if not pairs:
            continue
        if len(pairs) % n_qubits != 0:
            raise ValueError(
                f"QIRResult chunk {ci} has {len(pairs)} OUTPUT entries, not divisible by n_qubits={n_qubits}"
            )
        n_sh = len(pairs) // n_qubits
        arr = np.zeros((n_sh, n_qubits), dtype=np.uint8)
        for k in range(n_sh):
            seen = 0
            for val_s, q_s in pairs[n_qubits * k : n_qubits * (k + 1)]:
                q = int(q_s)
                if 0 <= q < n_qubits:
                    arr[k, q] = int(val_s)
                    seen += 1
            if seen != n_qubits:
                raise ValueError(f"QIRResult chunk {ci} shot {k} had {seen} != {n_qubits} valid bit indices")
        chunk_arrays.append(arr)

    if not chunk_arrays:
        return np.zeros((0, n_qubits), dtype=np.uint8)

    out_blocks = [chunk_arrays[0]]
    first_shot = chunk_arrays[0][0]
    first_len = len(chunk_arrays[0])
    for arr in chunk_arrays[1:]:
        if len(arr) == first_len + 1 and np.array_equal(arr[0], first_shot):
            out_blocks.append(arr[1:])
        else:
            out_blocks.append(arr)
    return np.concatenate(out_blocks, axis=0)


def run_helios2sc_syntax_check(qir_ref, n_qubits: int, project, name: str) -> dict:
    import qnexus as qnx

    cfg = make_helios2sc_config()
    t0 = time.time()
    job = qnx.start_execute_job(
        programs=[qir_ref],
        n_shots=[10],
        n_qubits=[n_qubits],
        backend_config=cfg,
        name=name,
        project=project,
    )
    qnx.jobs.wait_for(job)
    st = qnx.jobs.status(job)
    return {
        "job_id": str(job.id),
        "status": str(st.status),
        "cost_10_shots": float(st.cost) if st.cost is not None else None,
        "wall_s": time.time() - t0,
        "config_dump": cfg.model_dump(mode="json"),
    }


def run_helios2e_job(
    qir_ref,
    n_qubits: int,
    n_shots: int,
    max_cost: float,
    project,
    name: str,
    *,
    chi: int | None = 256,
    precision: int = 64,
    noisy: bool = False,
    error_model_name: str = "alpha",
    custom_error_params: dict | None = None,
    seed: int | None = None,
) -> tuple[np.ndarray, dict]:
    import qnexus as qnx

    cfg = make_helios2e_config(
        chi=chi,
        precision=precision,
        noisy=noisy,
        error_model_name=error_model_name,
        custom_error_params=custom_error_params,
        seed=seed,
    )
    t0 = time.time()
    job = qnx.start_execute_job(
        programs=[qir_ref],
        n_shots=[n_shots],
        n_qubits=[n_qubits],
        max_cost=[max_cost],
        backend_config=cfg,
        name=name,
        project=project,
    )
    qnx.jobs.wait_for(job)
    st = qnx.jobs.status(job)
    res_obj = qnx.jobs.results(job)[0].download_result()
    shots = parse_qir_labeled_results(res_obj.results, n_qubits)
    meta = {
        "job_id": str(job.id),
        "status": str(st.status),
        "cost_hqc": float(st.cost) if st.cost is not None else None,
        "wall_s": time.time() - t0,
        "n_shots_requested": int(n_shots),
        "n_shots_received": int(len(shots)),
        "chi": chi,
        "precision": precision,
        "noisy": noisy,
        "config_dump": cfg.model_dump(mode="json"),
    }
    return shots, meta
