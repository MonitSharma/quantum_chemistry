"""Track A: Surgical Real-Hardware Quantinuum Helios-1 Benchmarks (A1: 72q [4Fe-4S], A2: 40q [2Fe-2S]).

Experiments:
  Track A1 — 72-Qubit [4Fe-4S] Spin-Structure Hardware Benchmark (`frag4_sqdmrg_seed_72q`):
    - Pinned QAT FCIDUMP + P2b split-localized NOs (`p2b_circuit_params.npz`, SHA-256 verified).
    - Measures (27,27) particle-number survival on 72 real Ba-137 qubits (vs ibm_kingston 0.0094%)
      and direct 2-body inter-Fe spin correlations <Sz_a Sz_b> (Fe1-Fe2 | Fe3-Fe4 dimer pairing).

  Track A2 — 40-Qubit [2Fe-2S] Zero-Ancilla Phase-Interference Measurement (`pair=(14,14,15,15)`, Y-quadrature):
    - Deployable 40-qubit spin-free circuit (`circuit_40q_rzz.qasm`, 228 RZZ) + 3 CNOTs + Sdg + H
      on (q_14a, q_14b, q_15a, q_15b), ZERO ancilla qubits.
    - Directly measures 2 Im(c_HF^* c_Dk) = P(b_+) - P(b_-) (exact ideal = +0.16278, 6.81 sigma at 500 shots,
      3.18x constructive-vs-destructive interference asymmetry).

Safety & Provenance:
  - Always runs `Helios-1SC` (0 HQC syntax check) first and records exact QIR SHA-256 & cost quote.
  - Real hardware execution requires explicit `--execute-helios1` flag and enforces hard `max_cost` caps.
  - Saves raw bitstring shots (`.npz`), raw Nexus job metadata, and complete decoded physics receipts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from pytket import Circuit
from pytket.qasm import circuit_from_qasm_str

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/fe4s4_swarm"))
sys.path.insert(0, str(ROOT / "scripts/fe2s2_swarm"))

from build_helios_4fe4s_circuits import NA, NB, NORB, build_circuits  # noqa: E402
from helios2e_runner import parse_qir_labeled_results, pytket_to_clean_qir_bitcode  # noqa: E402
from run_helios_4fe4s_nexus import (  # noqa: E402
    analyze_samples,
    compile_to_qir_base_bitcode,
    parse_qir_result_tsv,
)

EXPECTED_P2B_PARAMS_SHA = "113007e155401814ace8a9ac5757a1ea68fd8aec1a6a56638b113f7991720a52"
DEFAULT_PROJECT = "qchem-track-a-helios1"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def append_zero_ancilla_pair_interference_quadrature(
    circ: Circuit,
    i_orb: int,
    j_orb: int,
    a_orb: int,
    b_orb: int,
    quadrature: str = "im",
    norb: int = 20,
) -> tuple[Circuit, dict]:
    """Append V_k^dagger on (q_ia, q_jb, q_aa, q_bb) to measure 2 Re or 2 Im of c_HF^* c_Dk."""
    assert quadrature in ("re", "im")
    q_ia = i_orb
    q_jb = norb + j_orb
    q_aa = a_orb
    q_bb = norb + b_orb
    c = Circuit(circ.n_qubits, circ.n_bits)
    for cmd in circ.get_commands():
        if cmd.op.type.name == "Measure":
            continue
        c.add_gate(cmd.op, cmd.args)
    c.CX(q_ia, q_jb)
    c.CX(q_ia, q_aa)
    c.CX(q_ia, q_bb)
    if quadrature == "im":
        c.S(q_ia)
    c.H(q_ia)
    c.measure_all()
    meta = dict(
        quadrature=quadrature,
        i_alpha_orb=i_orb,
        j_beta_orb=j_orb,
        a_alpha_orb=a_orb,
        b_beta_orb=b_orb,
        qubits=[q_ia, q_jb, q_aa, q_bb],
    )
    return c, meta


def verify_unitary_identity_both_quadratures() -> dict:
    """Exact 4-qubit unitary test for both Re (H) and Im (Sdg + H) interference identities."""
    c_hf = 0.61 + 0.12j
    c_dk = -0.37 + 0.25j
    c_other = np.sqrt(1.0 - abs(c_hf) ** 2 - abs(c_dk) ** 2)
    psi = np.zeros(16, dtype=np.complex128)
    psi[0b1100] = c_hf
    psi[0b0011] = c_dk
    psi[0b1010] = c_other
    # CX(0->1,2,3)
    psi1 = np.zeros_like(psi)
    for idx in range(16):
        q0 = (idx >> 3) & 1
        q1 = ((idx >> 2) & 1) ^ q0
        q2 = ((idx >> 1) & 1) ^ q0
        q3 = (idx & 1) ^ q0
        psi1[(q0 << 3) | (q1 << 2) | (q2 << 1) | q3] = psi[idx]

    errs = {}
    inv_s2 = 1.0 / np.sqrt(2.0)
    for quad in ("re", "im"):
        st = psi1.copy()
        if quad == "im":
            st[8:] *= 1j  # S on q0 (MSB) -> P(0) - P(1) = +2 Im(c_HF^* c_Dk)
        out = np.zeros_like(st)
        for low in range(8):
            a0, a1 = st[low], st[8 | low]
            out[low] = inv_s2 * (a0 + a1)
            out[8 | low] = inv_s2 * (a0 - a1)
        diff = float(abs(out[0b0011]) ** 2 - abs(out[0b1011]) ** 2)
        exact = float(2.0 * ((np.conj(c_hf) * c_dk).real if quad == "re" else (np.conj(c_hf) * c_dk).imag))
        err = abs(diff - exact)
        assert err < 1e-14, f"{quad} identity failed: err={err}"
        errs[quad] = err
    return errs


def extract_40q_interference(
    shots: np.ndarray,
    i_orb: int,
    j_orb: int,
    a_orb: int,
    b_orb: int,
    norb: int = 20,
    n_occ: int = 15,
) -> dict:
    """Extract P(b_+), P(b_-), interference cross-term, SE, z-score, and sector stats."""
    hf = np.zeros(2 * norb, dtype=np.uint8)
    hf[:n_occ] = 1
    hf[norb : norb + n_occ] = 1
    b_plus = hf.copy()
    b_plus[i_orb] = 0
    b_plus[norb + j_orb] = 0
    b_plus[a_orb] = 1
    b_plus[norb + b_orb] = 1
    b_minus = b_plus.copy()
    b_minus[i_orb] = 1

    n = len(shots)
    n_plus = int(np.sum(np.all(shots == b_plus, axis=1)))
    n_minus = int(np.sum(np.all(shots == b_minus, axis=1)))
    p_plus = n_plus / n
    p_minus = n_minus / n
    cross = p_plus - p_minus
    se = float(np.sqrt(max(p_plus + p_minus - cross ** 2, 0.0) / n))
    z_zero = abs(cross) / se if se > 0 else 0.0
    # Spectator conservation: core orbitals 0..9 (alpha & beta) should stay 1
    core_mask = np.all(shots[:, :10] == 1, axis=1) & np.all(shots[:, 20:30] == 1, axis=1)
    return dict(
        n_shots=n,
        n_plus=n_plus,
        n_minus=n_minus,
        p_plus=p_plus,
        p_minus=p_minus,
        cross_est=cross,
        cross_se=se,
        z_vs_zero_sigma=z_zero,
        ratio_plus_over_minus=(n_plus / n_minus) if n_minus > 0 else None,
        core_spectator_survival_frac=float(np.mean(core_mask)),
    )


def submit_helios_qir_job(
    qir_ref,
    *,
    system_name: str,
    n_qubits: int,
    n_shots: int,
    max_cost: float | None,
    project,
    name: str,
    target_region: str | None = None,
):
    import qnexus as qnx

    cfg = qnx.models.HeliosConfig(system_name=system_name)
    exec_kwargs = dict(
        programs=[qir_ref],
        n_shots=[n_shots],
        backend_config=cfg,
        project=project,
        name=name,
        n_qubits=[n_qubits],
    )
    if max_cost is not None:
        exec_kwargs["max_cost"] = [float(max_cost)]
    if target_region:
        exec_kwargs["target_region"] = target_region

    job = qnx.start_execute_job(**exec_kwargs)
    job_id = str(job.id)
    print(
        f"  [{system_name} region={target_region or 'default'}] submitted '{name}' "
        f"job_id={job_id} shots={n_shots} max_cost={max_cost}",
        flush=True,
    )
    return job, cfg


def wait_helios_qir_job(
    job,
    cfg,
    *,
    system_name: str,
    n_qubits: int,
    n_shots: int,
    max_cost: float | None,
    name: str,
    target_region: str | None = None,
    poll_s: float = 5.0,
    timeout_s: float = 14400.0,
):
    import qnexus as qnx

    job_id = str(job.id)
    t0 = time.time()
    last_stat = None
    while True:
        st = qnx.jobs.status(job)
        s_str = str(st.status)
        if s_str != last_stat:
            extra = f" err={st.error_detail}" if getattr(st, "error_detail", None) else ""
            qpos = f" qpos={st.queue_position}" if getattr(st, "queue_position", None) is not None else ""
            print(f"  [{system_name}] {name} status={s_str}{qpos}{extra} ({time.time() - t0:.1f}s)", flush=True)
            last_stat = s_str
        if any(k in s_str for k in ("COMPLETED", "ERROR", "CANCELLED")):
            break
        if time.time() - t0 > timeout_s:
            raise TimeoutError(f"Job {job_id} timed out after {timeout_s}s")
        time.sleep(poll_s)

    wall = time.time() - t0
    cost = None
    try:
        cost = qnx.jobs.cost(job)
    except Exception:
        pass
    res_obj = None
    if "COMPLETED" in last_stat:
        try:
            res_ref = qnx.jobs.results(job)[0]
            res_obj = res_ref.download_result()
        except Exception as exc:
            print(f"  [{system_name}] download_result note: {exc}", flush=True)

    meta = dict(
        system_name=system_name,
        target_region=target_region,
        targets_hardware_device=bool(cfg.targets_hardware_device()),
        job_id=job_id,
        name=name,
        status=last_stat,
        error_detail=getattr(st, "error_detail", None),
        n_qubits=n_qubits,
        n_shots=n_shots,
        max_cost=max_cost,
        cost_hqc=float(cost) if cost is not None else None,
        wall_s=round(wall, 2),
        config_dump=cfg.model_dump(mode="json"),
    )
    return res_obj, meta


def run_helios_qir_job(
    qir_ref,
    *,
    system_name: str,
    n_qubits: int,
    n_shots: int,
    max_cost: float | None,
    project,
    name: str,
    target_region: str | None = None,
    poll_s: float = 5.0,
    timeout_s: float = 14400.0,
):
    job, cfg = submit_helios_qir_job(
        qir_ref,
        system_name=system_name,
        n_qubits=n_qubits,
        n_shots=n_shots,
        max_cost=max_cost,
        project=project,
        name=name,
        target_region=target_region,
    )
    return wait_helios_qir_job(
        job,
        cfg,
        system_name=system_name,
        n_qubits=n_qubits,
        n_shots=n_shots,
        max_cost=max_cost,
        name=name,
        target_region=target_region,
        poll_s=poll_s,
        timeout_s=timeout_s,
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots-a1", type=int, default=500, help="Shots for Track A1 (72q 4Fe-4S)")
    ap.add_argument("--shots-a2", type=int, default=500, help="Shots for Track A2 (40q 2Fe-2S)")
    ap.add_argument("--max-cost-a1", type=float, default=420.0, help="Hard HQC cap for Track A1")
    ap.add_argument("--max-cost-a2", type=float, default=400.0, help="Hard HQC cap for Track A2")
    ap.add_argument("--project", default=DEFAULT_PROJECT)
    ap.add_argument("--out-dir", type=Path, default=ROOT / "results/hardware_track_a_helios1")
    ap.add_argument("--run-a1", action="store_true", default=True)
    ap.add_argument("--run-a2", action="store_true", default=True)
    ap.add_argument("--skip-a1", action="store_true")
    ap.add_argument("--skip-a2", action="store_true")
    ap.add_argument("--domain", default="", help="Optional qnexus CONFIG.domain override")
    ap.add_argument("--target-region", default="us", help="Nexus target_region ('us' for Helios-1, 'sg' for Helios-2)")
    ap.add_argument("--sc-system", default="Helios-1SC", help="Syntax checker system name (0 HQC)")
    ap.add_argument("--hw-system", default="Helios-1", help="Target real hardware system name")
    ap.add_argument("--submit-only", action="store_true", help="Submit real hardware jobs, record IDs, and exit without blocking")
    ap.add_argument("--execute-helios1", action="store_true", help="Actually submit to real Helios QPU!")
    args = ap.parse_args()

    do_a1 = args.run_a1 and not args.skip_a1
    do_a2 = args.run_a2 and not args.skip_a2
    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Exact unitary identity self-check
    id_errs = verify_unitary_identity_both_quadratures()
    print(f"[Self-Test] Zero-ancilla Re/Im unitary identities PASS: {id_errs}", flush=True)

    import qnexus as qnx

    if args.domain:
        qnx.config.CONFIG.domain = args.domain
        print(f"[Nexus] Switched CONFIG.domain -> {qnx.config.CONFIG.domain}", flush=True)
    else:
        print(f"[Nexus] Using CONFIG.domain -> {qnx.config.CONFIG.domain}", flush=True)

    project = qnx.projects.get_or_create(name=args.project)
    qnx.context.set_active_project(project)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    summary = dict(
        schema="track-a-helios1-benchmark/1",
        timestamp_utc=datetime.now(timezone.utc).isoformat(),
        domain=qnx.config.CONFIG.domain,
        target_region=args.target_region,
        project=args.project,
        execute_helios1=bool(args.execute_helios1),
        unitary_identity_errs=id_errs,
        experiments={},
    )
    pending_hw = []

    # --- Track A1: 72-Qubit [4Fe-4S] Spin-Structure Benchmark ---
    if do_a1:
        print("\n=== Track A1: 72-Qubit [4Fe-4S] frag4_sqdmrg_seed_72q ===", flush=True)
        params_path = ROOT / "results/fe4s4_swarm/p2b_circuit_params.npz"
        p_sha = sha256_file(params_path)
        assert p_sha == EXPECTED_P2B_PARAMS_SHA, f"Params SHA mismatch: {p_sha}"
        p2b = np.load(params_path, allow_pickle=True)
        h1_p2b = np.asarray(p2b["h1"], dtype=np.float64)
        kmat_p2b = np.asarray(p2b["kmat"], dtype=np.float64)
        jmat_p2b = np.asarray(p2b["jmat"], dtype=np.float64)
        g2_mock = np.zeros((NORB, NORB, NORB, NORB), dtype=np.float64)
        for i_o in range(NORB):
            for j_o in range(NORB):
                g2_mock[i_o, i_o, j_o, j_o] = jmat_p2b[i_o, j_o]
                g2_mock[i_o, j_o, j_o, i_o] = kmat_p2b[i_o, j_o]
        labels_p2b = np.asarray(p2b["labels"], dtype=np.int64)
        built = build_circuits(h1_p2b, g2_mock, labels_p2b, scale=0.35, max_2q_budget=180)["frag4_sqdmrg_seed_72q"]
        qir_bc_a1, meta_qir_a1 = compile_to_qir_base_bitcode(built["circuit"])
        print(
            f"  Compiled A1: nq={meta_qir_a1['compiled_n_qubits']} 2q={meta_qir_a1['compiled_n_2q_gates']} "
            f"depth2q={meta_qir_a1['compiled_depth_2q']} qir_sha={meta_qir_a1['qir_bitcode_sha256'][:12]}",
            flush=True,
        )
        qir_ref_a1 = qnx.qir.upload(qir=qir_bc_a1, name=f"track_a1_fe4s4_72q_{ts}", project=project)

        _, sc_a1 = run_helios_qir_job(
            qir_ref_a1,
            system_name=args.sc_system,
            n_qubits=72,
            n_shots=args.shots_a1,
            max_cost=500.0,
            project=project,
            name=f"track_a1_sc_{ts}",
            target_region=args.target_region,
            poll_s=2.0,
        )
        print(f"  [{args.sc_system}] A1 status={sc_a1['status']} cost_quote({args.shots_a1}sh)={sc_a1['cost_hqc']}", flush=True)
        assert "COMPLETED" in sc_a1["status"], f"{args.sc_system} failed for A1: {sc_a1}"

        rec_a1 = dict(
            params_sha256=p_sha,
            qir_meta=meta_qir_a1,
            fragments=built["fragments"],
            occ_a_ref=built["occ_a_ref"],
            occ_b_ref=built["occ_b_ref"],
            syntax_check=sc_a1,
        )
        summary["experiments"]["track_a1_fe4s4_72q"] = rec_a1

        if args.execute_helios1:
            j_a1, cfg_a1 = submit_helios_qir_job(
                qir_ref_a1,
                system_name=args.hw_system,
                n_qubits=72,
                n_shots=args.shots_a1,
                max_cost=args.max_cost_a1,
                project=project,
                name=f"track_a1_fe4s4_72q_hw_{ts}",
                target_region=args.target_region,
            )
            rec_a1["submitted_hw_job_id"] = str(j_a1.id)
            pending_hw.append(("a1", j_a1, cfg_a1, 72, args.shots_a1, args.max_cost_a1, f"track_a1_fe4s4_72q_hw_{ts}", built, rec_a1))

    # --- Track A2: 40-Qubit [2Fe-2S] Zero-Ancilla Phase-Interference (Im quadrature, pair 14,14,15,15) ---
    if do_a2:
        print("\n=== Track A2: 40-Qubit [2Fe-2S] Zero-Ancilla Phase-Interference (Im, 14,14,15,15) ===", flush=True)
        qasm_path = ROOT / "results/fe2s2_swarm/m2_calib_40q_spinfree/circuit_40q_rzz.qasm"
        base_circ = circuit_from_qasm_str(qasm_path.read_text(encoding="utf-8"), maxwidth=128)
        int_circ, pair_meta = append_zero_ancilla_pair_interference_quadrature(
            base_circ, 14, 14, 15, 15, quadrature="im", norb=20
        )
        qir_bc_a2, _, qstats_a2 = pytket_to_clean_qir_bitcode(int_circ, name="track_a2_fe2s2_40q_im")
        print(
            f"  Compiled A2: nq={qstats_a2['n_qubits']} 2q={qstats_a2['n_2qb_gates']} "
            f"(rzz={qstats_a2['n_rzz']}, cx={qstats_a2['n_cx']}) qir_sha={qstats_a2['qir_sha256'][:12]}",
            flush=True,
        )
        qir_ref_a2 = qnx.qir.upload(qir=qir_bc_a2, name=f"track_a2_fe2s2_40q_im_{ts}", project=project)

        _, sc_a2 = run_helios_qir_job(
            qir_ref_a2,
            system_name=args.sc_system,
            n_qubits=40,
            n_shots=args.shots_a2,
            max_cost=500.0,
            project=project,
            name=f"track_a2_sc_{ts}",
            target_region=args.target_region,
            poll_s=2.0,
        )
        print(f"  [{args.sc_system}] A2 status={sc_a2['status']} cost_quote({args.shots_a2}sh)={sc_a2['cost_hqc']}", flush=True)
        assert "COMPLETED" in sc_a2["status"], f"{args.sc_system} failed for A2: {sc_a2}"

        rec_a2 = dict(
            base_qasm_sha256=sha256_file(qasm_path),
            pair_meta=pair_meta,
            exact_ideal_prediction=dict(
                two_im_cross=0.16278,
                p_plus_ideal=0.23756,
                p_minus_ideal=0.07478,
                expected_snr_500sh=6.81,
            ),
            qir_stats=qstats_a2,
            syntax_check=sc_a2,
        )
        summary["experiments"]["track_a2_fe2s2_40q_im"] = rec_a2

        if args.execute_helios1:
            j_a2, cfg_a2 = submit_helios_qir_job(
                qir_ref_a2,
                system_name=args.hw_system,
                n_qubits=40,
                n_shots=args.shots_a2,
                max_cost=args.max_cost_a2,
                project=project,
                name=f"track_a2_fe2s2_40q_im_hw_{ts}",
                target_region=args.target_region,
            )
            rec_a2["submitted_hw_job_id"] = str(j_a2.id)
            pending_hw.append(("a2", j_a2, cfg_a2, 40, args.shots_a2, args.max_cost_a2, f"track_a2_fe2s2_40q_im_hw_{ts}", None, rec_a2))

    # Persist submitted job IDs immediately before polling!
    out_json = out_dir / (f"track_a_helios1_results_{ts}.json" if args.execute_helios1 else f"track_a_preflight_sc_{ts}.json")
    out_json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    if args.execute_helios1:
        (out_dir / "latest_submitted_jobs.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print(f"\nSaved live submitted job IDs to {out_json}", flush=True)

    if args.execute_helios1 and not args.submit_only:
        for tag, job, cfg, nq, nsh, mc, jname, extra_obj, rec in pending_hw:
            res_obj, hw_meta = wait_helios_qir_job(
                job,
                cfg,
                system_name=args.hw_system,
                n_qubits=nq,
                n_shots=nsh,
                max_cost=mc,
                name=jname,
                target_region=args.target_region,
                poll_s=10.0,
            )
            rec["helios1_hw"] = hw_meta
            if res_obj is not None and tag == "a1":
                alphas, betas, counts, pmeta = parse_qir_result_tsv(res_obj, return_meta=True)
                npz_path = out_dir / f"track_a1_fe4s4_72q_helios1_{ts}.npz"
                np.savez_compressed(npz_path, alphas=alphas, betas=betas, counts=counts)
                diag = analyze_samples(alphas, betas, counts, extra_obj["occ_a_ref"], extra_obj["occ_b_ref"], extra_obj["fragments"])
                szm = np.asarray(diag["frag_sz_sz_corr"], dtype=float)
                pscores = {
                    "12_34": round(float(szm[0, 1] + szm[2, 3]), 4),
                    "13_24": round(float(szm[0, 2] + szm[1, 3]), 4),
                    "14_23": round(float(szm[0, 3] + szm[1, 2]), 4),
                }
                diag["pair_scores"] = pscores
                diag["inferred_pairing"] = max(pscores, key=pscores.get)
                rec["parse_meta"] = pmeta
                rec["raw_shots_npz"] = str(npz_path)
                rec["raw_shots_sha256"] = sha256_file(npz_path)
                rec["physics"] = diag
                print(
                    f"  [Helios-1 A1 PHYSICS] survival={diag['joint_in_sector_frac']*100:.2f}% "
                    f"pairing={diag['inferred_pairing']} scores={diag['pair_scores']} "
                    f"cost={hw_meta['cost_hqc']} HQC",
                    flush=True,
                )
            elif res_obj is not None and tag == "a2":
                raw_txt = res_obj.results if hasattr(res_obj, "results") else str(res_obj)
                shots_arr = parse_qir_labeled_results(raw_txt, n_qubits=40)
                npz_path = out_dir / f"track_a2_fe2s2_40q_im_helios1_{ts}.npz"
                np.savez_compressed(npz_path, shots=shots_arr)
                phys = extract_40q_interference(shots_arr, 14, 14, 15, 15, norb=20, n_occ=15)
                rec["raw_shots_npz"] = str(npz_path)
                rec["raw_shots_sha256"] = sha256_file(npz_path)
                rec["physics"] = phys
                print(
                    f"  [Helios-1 A2 PHYSICS] 2*Im(c_HF* c_Dk) = {phys['cross_est']:+.4f} +/- {phys['cross_se']:.4f} "
                    f"(z={phys['z_vs_zero_sigma']:.2f} sigma, n+={phys['n_plus']}, n-={phys['n_minus']}, "
                    f"core_surv={phys['core_spectator_survival_frac']*100:.1f}%, cost={hw_meta['cost_hqc']} HQC)",
                    flush=True,
                )
            out_json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    print("\nWrote:", out_json, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
