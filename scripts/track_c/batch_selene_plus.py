"""Non-blocking batch submitter for all Track C SelenePlus jobs (0 HQC, reuses existing receipts).

Submits all not-yet-submitted Track C circuits (`bond_lengths`, `mid_circuit`, `iceberg`,
`phase_56q`) to `SelenePlusConfig(HeliosRuntime + QSystemErrorModel)` concurrently so they
execute in parallel through Nexus instead of blocking 1-by-1 behind other queued MPS jobs.
Then `run_track_c_selene_plus.py --suite all` harvests every receipt cleanly into the manifest!
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts/track_c"))

from track_c_helios1e_circuits import (  # noqa: E402
    build_422_code,
    build_4q_core_from_path,
    build_iceberg_6q_matched_pair,
    build_iceberg_862_code,
    build_n2_422_matched_pair,
    build_n2_56q_phase_interference_circuit,
    build_n2_6q_triple_bond_core,
    compile_circuit_to_qir_bc,
    fit_n2_4q_ansatz,
    fit_n2_6q_ansatz,
)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def ensure_submitted(qnx, project, bc: bytes, stats: dict, name: str, n_shots: int, out_dir: Path, chi: int = 64) -> str:
    from quantinuum_schemas.models import emulator_config as ec

    rec_path = out_dir / "receipts" / f"{name}_SelenePlus.json"
    rec_path.parent.mkdir(parents=True, exist_ok=True)
    qir_sha = sha256_bytes(bc)
    if rec_path.exists():
        old = json.loads(rec_path.read_text(encoding="utf-8"))
        if old.get("qir_sha256") == qir_sha and old.get("n_shots") == n_shots and old.get("job_id"):
            print(f"  [EXISTS] {name} -> {old['job_id']} ({old.get('status', 'SUBMITTED')})", flush=True)
            return old["job_id"]

    if stats["n_qubits"] > 14:
        sim = ec.MatrixProductStateSimulator(backend="auto", precision=64, chi=int(chi))
        sim_label = f"MatrixProductStateSimulator(precision=64, chi={chi})"
    else:
        sim = ec.StatevectorSimulator()
        sim_label = "StatevectorSimulator()"

    cfg = qnx.models.SelenePlusConfig(
        n_qubits=int(stats["n_qubits"]),
        simulator=sim,
        runtime=ec.HeliosRuntime(),
        error_model=ec.QSystemErrorModel(),
    )
    assert type(cfg).__name__ == "SelenePlusConfig"
    tag = f"tc_sp_{name}_{n_shots}_{qir_sha[:8]}"
    ref = qnx.qir.upload(qir=bc, name=tag, project=project)
    job = qnx.start_execute_job(
        programs=[ref],
        n_shots=[int(n_shots)],
        n_qubits=[int(stats["n_qubits"])],
        backend_config=cfg,
        name=tag,
        project=project,
    )
    rec = dict(
        name=name,
        backend_config_type="SelenePlusConfig",
        emulator_name="SelenePlus (HeliosRuntime + QSystemErrorModel)",
        simulator=sim_label,
        runtime="HeliosRuntime()",
        error_model="QSystemErrorModel()",
        real_hardware=False,
        is_helios1e=False,
        n_shots=int(n_shots),
        job_id=str(job.id),
        submitted_utc=datetime.now(timezone.utc).isoformat(),
        qir_sha256=qir_sha,
        circuit_stats=stats,
        status="SUBMITTED",
    )
    rec_path.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
    print(f"  [SUBMIT] {name} (n={n_shots}, {sim_label}) -> {job.id}", flush=True)
    return str(job.id)


def main() -> int:
    import qnexus as qnx

    out_dir = ROOT / "results/track_c_helios1e"
    project = qnx.projects.get_or_create(name="qat-n2-track-c-helios1e")
    qnx.context.set_active_project(project)
    V4, _, _ = build_422_code()
    V_ice, _, _ = build_iceberg_862_code()

    jobs = []
    # Suite A: bond_lengths (R = 1.50, 2.00, 3.00 A)
    for tag in ("1-50", "2-00", "3-00"):
        fp = ROOT / f"benchmarks/hamiltonians/qat_n2_ccpvdz/n2_{tag}_14e_28o.fcidump"
        core = build_4q_core_from_path(fp, [5, 7, 6, 8], 0b1010)
        params, _ = fit_n2_4q_ansatz(core)
        for basis in ("Z", "X", "Y"):
            c4, c8, _ = build_n2_422_matched_pair(core, V4, params, n_trotter_steps=3, basis=basis, mid_circuit_mode="none")
            for arm, circ, nsh in (("phys4q", c4, 2400), ("enc422x2", c8, 1200)):
                jname = f"bl_{tag}_{arm}_{basis}"
                bc, stats = compile_circuit_to_qir_bc(circ, name=jname)
                jobs.append((jname, ensure_submitted(qnx, project, bc, stats, jname, nsh, out_dir)))

    # Suite B: mid_circuit (R = 2.00 A, m = 3, 6)
    fp2 = ROOT / "benchmarks/hamiltonians/qat_n2_ccpvdz/n2_2-00_14e_28o.fcidump"
    core2 = build_4q_core_from_path(fp2, [5, 7, 6, 8], 0b1010)
    params2, _ = fit_n2_4q_ansatz(core2)
    for m_steps in (3, 6):
        for mode in ("none", "unflagged", "flagged"):
            for basis in ("Z", "X", "Y"):
                _, c8, _ = build_n2_422_matched_pair(core2, V4, params2, n_trotter_steps=m_steps, basis=basis, mid_circuit_mode=mode)
                jname = f"mc_m{m_steps}_{mode}_{basis}"
                bc, stats = compile_circuit_to_qir_bc(c8, name=jname, allow_mid_circuit=(mode != "none"))
                jobs.append((jname, ensure_submitted(qnx, project, bc, stats, jname, 1200, out_dir)))

    # Suite C: Iceberg [[8,6,2]] CAS(6e,6o)
    core6 = build_n2_6q_triple_bond_core(fp2)
    params6, _ = fit_n2_6q_ansatz(core6)
    for basis in ("Z", "X", "Y"):
        c6, c8, _ = build_iceberg_6q_matched_pair(core6, V_ice, params6, n_trotter_steps=2, dt=0.25, basis=basis, pauli_thr=0.05)
        for arm, circ, nsh in (("phys6q", c6, 2400), ("iceberg862", c8, 1200)):
            jname = f"ice_{arm}_{basis}"
            bc, stats = compile_circuit_to_qir_bc(circ, name=jname)
            jobs.append((jname, ensure_submitted(qnx, project, bc, stats, jname, nsh, out_dir)))

    # Suite D: 56q phase interference
    circ56, _ = build_n2_56q_phase_interference_circuit()
    bc56, stats56 = compile_circuit_to_qir_bc(circ56, name="n2_56q_im_phase")
    jobs.append(("n2_56q_im_phase", ensure_submitted(qnx, project, bc56, stats56, "n2_56q_im_phase", 500, out_dir, chi=64)))

    print(f"\nALL {len(jobs)} SelenePlus jobs submitted/verified in queue (0.0 HQC)!", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
