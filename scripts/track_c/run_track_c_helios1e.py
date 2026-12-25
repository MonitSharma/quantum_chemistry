"""Submit, harvest, and strictly decode Track C Early-FTQC & 56q N2 Suite on Helios-1E / Helios-1SC.

NON-NEGOTIABLE GUARDRAIL:
  Hard-asserts `device in {"Helios-1E", "Helios-1SC", "Helios-2SC"}` BEFORE any Nexus API call!
  ZERO real `Helios-1` QPU HQC. Always uses `target_region="us"` for `Helios-1*`.
  Uses strict chunk-boundary shot-0 deduplication supporting both `RESULT` and `INT` QIRResult labels.

Sub-suites (`--suite`):
  - `bond_lengths`: [[4,2,2]]x2 vs physical 4q at R = 1.50 A and R = 3.00 A (m = 3, Z/X/Y bases)
  - `mid_circuit`:  [[4,2,2]]x2 end-of-circuit vs mid-circuit unflagged vs flagged syndrome checks (R = 2.00 A, m = 3, 6)
  - `iceberg`:      Iceberg [[8,6,2]] full triple-bond CAS(6e,6o) N2 (R = 2.00 A) vs physical 6q + N=3 PS
  - `phase_56q`:    56q zero-ancilla S+H Y-quadrature phase-interference test for full N2 (14e,28o)
  - `all`:          Runs all 4 suites cleanly!
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ALLOWED_DEVICES = frozenset({"Helios-1E", "Helios-1SC", "Helios-2SC"})
EMULATOR_DEVICES = frozenset({"Helios-1E"})

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts/track_c"))
sys.path.insert(0, str(ROOT / "scripts/hardware"))
sys.path.insert(0, str(ROOT / "scripts/n2_swarm"))

from track_c_helios1e_circuits import (  # noqa: E402
    build_422_code,
    build_4q_core_from_path,
    build_iceberg_6q_matched_pair,
    build_iceberg_862_code,
    build_n2_422_matched_pair,
    build_n2_56q_phase_interference_circuit,
    build_n2_6q_triple_bond_core,
    compile_circuit_to_qir_bc,
    decode_n2_6q_energy_from_shots,
    extract_56q_interference,
    fit_n2_4q_ansatz,
    fit_n2_6q_ansatz,
)

_LINE_RE = re.compile(r"OUTPUT\t(?:RESULT|INT)\t([01])\t([A-Za-z0-9_]+)\[(\d+)\]")


def assert_no_real_qpu(device: str) -> None:
    if device not in ALLOWED_DEVICES:
        raise PermissionError(
            f"BLOCKED: device={device!r} is NOT in {sorted(ALLOWED_DEVICES)}. "
            "ZERO real Helios-1 QPU HQC is permitted!"
        )


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def parse_qir_labeled_shots(raw_txt: str, n_qubits: int, expected_shots: int | None = None,
                            primary_reg: str = "c", extra_regs: dict[str, int] | None = None) -> tuple[np.ndarray, dict[str, np.ndarray], dict]:
    """Strict QIRResult v2.1 parser supporting RESULT/INT labels, chunk-0 dedup, and optional syn/flg registers."""
    extra_regs = extra_regs or {}
    stride = n_qubits + sum(extra_regs.values())
    chunks = [c for c in raw_txt.split("HEADER\tschema_id\tlabeled") if c.strip() and "OUTPUT\t" in c]
    if not chunks:
        chunks = [raw_txt]

    all_shots: list[tuple] = []
    first_sig = None
    chunk_sizes = []
    dropped = 0

    for ci, ch in enumerate(chunks):
        matches = _LINE_RE.findall(ch)
        assert len(matches) % stride == 0, f"Chunk {ci}: {len(matches)} records not divisible by stride {stride}"
        n_ch = len(matches) // stride
        chunk_sizes.append(n_ch)
        for s in range(n_ch):
            blk = matches[s * stride : (s + 1) * stride]
            sig = tuple(sorted((r, int(idx), int(v)) for v, r, idx in blk))
            assert len({(r, idx) for r, idx, _ in sig}) == stride, f"Duplicate/missing label in chunk {ci} shot {s}"
            if first_sig is None:
                first_sig = sig
            elif ci > 0 and s == 0 and sig == first_sig:
                dropped += 1
                continue
            all_shots.append(sig)

    if expected_shots is not None:
        assert len(all_shots) == expected_shots, (
            f"Shot count mismatch: parsed {len(all_shots)} (dropped {dropped} dupes from {chunk_sizes}), expected {expected_shots}"
        )

    data_arr = np.zeros((len(all_shots), n_qubits), dtype=np.uint8)
    extra_arrs = {k: np.zeros((len(all_shots), w), dtype=np.uint8) for k, w in extra_regs.items()}
    for si, sig in enumerate(all_shots):
        for r, idx, v in sig:
            if r == primary_reg:
                data_arr[si, idx] = v
            elif r in extra_arrs:
                extra_arrs[r][si, idx] = v
            else:
                # If single-register circuit has non-'c' name, handle cleanly
                if not extra_regs and n_qubits == stride:
                    data_arr[si, idx] = v
                else:
                    raise ValueError(f"Unexpected register {r!r} in shot {si}")

    meta = dict(
        shots_parsed=int(len(all_shots)),
        raw_chunks=len(chunk_sizes),
        chunk_sizes=chunk_sizes,
        repeated_first_shots_dropped=int(dropped),
        stride=stride,
    )
    return data_arr, extra_arrs, meta


def decode_4q_energy(
    pauli_terms: dict[str, float],
    shots_z: np.ndarray,
    shots_x: np.ndarray,
    shots_y: np.ndarray,
    *,
    logical_8q: bool = False,
    n_postselect: bool = False,
) -> dict:
    """Decode 4q physical or 8q [[4,2,2]]x2 energy from Z, X, Y shots (matching harvest_bundle_a_helios1.py)."""
    def keep_stab(arr: np.ndarray) -> np.ndarray:
        if not logical_8q:
            return np.ones(len(arr), dtype=bool)
        pA = (np.sum(arr[:, 0:4], axis=1) % 2) == 0
        pB = (np.sum(arr[:, 4:8], axis=1) % 2) == 0
        return pA & pB

    def to_log(arr: np.ndarray, basis: str) -> np.ndarray:
        if not logical_8q:
            return arr
        out = np.zeros((len(arr), 4), dtype=np.uint8)
        if basis == "Z":
            # Z_L0 = Z0 Z2, Z_L1 = Z0 Z1
            out[:, 0] = arr[:, 0] ^ arr[:, 2]
            out[:, 1] = arr[:, 0] ^ arr[:, 1]
            out[:, 2] = arr[:, 4] ^ arr[:, 6]
            out[:, 3] = arr[:, 4] ^ arr[:, 5]
        elif basis == "X":
            # X_L0 = X0 X1, X_L1 = X0 X2
            out[:, 0] = arr[:, 0] ^ arr[:, 1]
            out[:, 1] = arr[:, 0] ^ arr[:, 2]
            out[:, 2] = arr[:, 4] ^ arr[:, 5]
            out[:, 3] = arr[:, 4] ^ arr[:, 6]
        else:
            # For Y, Y_L0 Y_L1 = IYYI -> use raw q1,q2 (mod stabilizer) -> pair (1,2) and (5,6)
            out[:, 0] = arr[:, 1]
            out[:, 1] = arr[:, 2]
            out[:, 2] = arr[:, 5]
            out[:, 3] = arr[:, 6]
        return out

    def eval_with_mask(mz, mx, my):
        bz = to_log(shots_z[mz], "Z")
        bx = to_log(shots_x[mx], "X")
        by = to_log(shots_y[my], "Y")
        sz = 1.0 - 2.0 * bz.astype(np.float64)
        sx = 1.0 - 2.0 * bx.astype(np.float64)
        sy = 1.0 - 2.0 * by.astype(np.float64)
        ez = np.zeros(len(sz))
        ex = np.zeros(len(sx))
        ey = np.zeros(len(sy))
        eid = 0.0
        for lbl, c in pauli_terms.items():
            if lbl == "IIII":
                eid += c
            elif set(lbl) <= {"I", "Z"}:
                p = np.ones(len(sz))
                for k, ch in enumerate(lbl):
                    if ch == "Z":
                        p *= sz[:, k]
                ez += c * p
            elif "X" in lbl:
                p = np.ones(len(sx))
                for k, ch in enumerate(lbl):
                    if ch == "X":
                        p *= sx[:, k]
                ex += c * p
            elif lbl in ("YYII", "IIYY"):
                # Intra-block YY maps directly to IYYI on [[4,2,2]] (measured directly in Y basis!)
                p = np.ones(len(sy))
                for k, ch in enumerate(lbl):
                    if ch == "Y":
                        p *= sy[:, k]
                ey += c * p
            else:
                # Cross-block YY (YIYI, IYIY, YIIY, IYYI): exact N-conservation identity <Y_p Y_q> == <X_p X_q>
                # (matched symmetry estimator used in real Dec 2 Helios-1 n2_equal_hqc_analysis.json!)
                lbl_x = lbl.replace("Y", "X")
                p = np.ones(len(sx))
                for k, ch in enumerate(lbl_x):
                    if ch == "X":
                        p *= sx[:, k]
                ex += c * p
        e_tot = eid + float(np.mean(ez)) + float(np.mean(ex)) + float(np.mean(ey))
        se_tot = math.sqrt(
            float(np.var(ez, ddof=1) / max(len(ez), 1))
            + float(np.var(ex, ddof=1) / max(len(ex), 1))
            + float(np.var(ey, ddof=1) / max(len(ey), 1))
        )
        return dict(
            energy_eh=round(e_tot, 6),
            energy_se_eh=round(se_tot, 6),
            kept_shots=dict(Z=int(len(sz)), X=int(len(sx)), Y=int(len(sy))),
            total_shots=dict(Z=int(len(shots_z)), X=int(len(shots_x)), Y=int(len(shots_y))),
            survival=dict(
                Z=round(len(sz) / max(len(shots_z), 1), 5),
                X=round(len(sx) / max(len(shots_x), 1), 5),
                Y=round(len(sy) / max(len(shots_y), 1), 5),
            ),
            var_per_raw_shot_eh2=dict(
                Z=round(float(np.var(ez, ddof=1)) * max(len(shots_z) / max(len(sz), 1), 1.0), 8),
                X=round(float(np.var(ex, ddof=1)) * max(len(shots_x) / max(len(sx), 1), 1.0), 8),
                Y=round(float(np.var(ey, ddof=1)) * max(len(shots_y) / max(len(sy), 1), 1.0), 8),
            ),
        )

    mz = keep_stab(shots_z)
    mx = keep_stab(shots_x)
    my = keep_stab(shots_y)
    if n_postselect:
        lz = to_log(shots_z, "Z")
        mz = mz & (np.sum(lz, axis=1) == 2)
    return eval_with_mask(mz, mx, my)


def submit_or_harvest_job(
    qnx, project, bc: bytes, stats: dict, name: str, device: str, n_shots: int,
    max_cost: float, out_dir: Path, chi: int = 64, noisy: bool = True, timeout: int = 3600,
    reuse_receipt: bool = True,
) -> tuple[dict, str | None]:
    """Upload, execute (on Helios-1SC or Helios-1E ONLY!), and archive receipt + raw TSV."""
    assert_no_real_qpu(device)
    rec_path = out_dir / "receipts" / f"{name}_{device}.json"
    raw_gz = out_dir / "raw" / f"{name}_{device}.tsv.gz"
    rec_path.parent.mkdir(parents=True, exist_ok=True)
    raw_gz.parent.mkdir(parents=True, exist_ok=True)

    qir_sha = sha256_bytes(bc)
    if reuse_receipt and rec_path.exists():
        rec = json.loads(rec_path.read_text(encoding="utf-8"))
        if rec.get("status", "").endswith("COMPLETED") and rec.get("qir_sha256") == qir_sha and rec.get("n_shots") == n_shots:
            if device == "Helios-1SC" or raw_gz.exists():
                raw_txt = gzip.open(raw_gz, "rt", encoding="utf-8").read() if raw_gz.exists() else None
                print(f"  [CACHED] {name} ({device}) job={rec['job_id']} cost={rec.get('cost_hqc')} HQC", flush=True)
                return rec, raw_txt

    from quantinuum_schemas.models import emulator_config as ec

    if device in EMULATOR_DEVICES:
        err_mod = ec.QSystemErrorModel() if noisy else ec.NoErrorModel()
        cfg = qnx.models.HeliosConfig(
            system_name=device,
            emulator_config=qnx.models.HeliosEmulatorConfig(
                simulator=ec.MatrixProductStateSimulator(backend="auto", precision=64, chi=int(chi)),
                error_model=err_mod,
                runtime=qnx.models.HeliosRuntime(),
            ),
        )
    else:
        cfg = qnx.models.HeliosConfig(system_name=device)

    assert_no_real_qpu(cfg.system_name)
    tag = f"tc1e_{name}_{device}_{n_shots}_{qir_sha[:8]}"
    # Reuse existing job if recorded but incomplete
    job = None
    rec = None
    if rec_path.exists():
        old = json.loads(rec_path.read_text(encoding="utf-8"))
        if old.get("qir_sha256") == qir_sha and old.get("n_shots") == n_shots and old.get("job_id"):
            job = qnx.jobs.get(id=old["job_id"])
            rec = old

    if job is None:
        ref = qnx.qir.upload(qir=bc, name=tag, project=project)
        extra = dict(target_region="us") if device.startswith("Helios-1") else {}
        job = qnx.start_execute_job(
            programs=[ref],
            n_shots=[int(n_shots)],
            n_qubits=[int(stats["n_qubits"])],
            max_cost=[float(max_cost)],
            backend_config=cfg,
            name=tag,
            project=project,
            **extra,
        )
        rec = dict(
            name=name,
            device=device,
            real_hardware=False,
            noisy_emulator=(device in EMULATOR_DEVICES and noisy),
            target_region="us" if device.startswith("Helios-1") else "default",
            chi=int(chi) if device in EMULATOR_DEVICES else None,
            n_shots=int(n_shots),
            max_cost=float(max_cost),
            job_id=str(job.id),
            submitted_utc=datetime.now(timezone.utc).isoformat(),
            qir_sha256=qir_sha,
            circuit_stats=stats,
        )
        rec_path.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
        print(f"  [SUBMIT] {name} ({device}, n={n_shots}) job_id={job.id}", flush=True)

    qnx.jobs.wait_for(job, timeout=timeout)
    st = qnx.jobs.status(job)
    rec["status"] = str(st.status)
    rec["completed_utc"] = datetime.now(timezone.utc).isoformat()
    try:
        rec["cost_hqc"] = float(qnx.jobs.cost(job))
    except Exception as exc:
        rec["cost_error"] = f"{type(exc).__name__}: {exc}"[:250]

    raw_txt = None
    if "COMPLETED" in rec["status"] and device in EMULATOR_DEVICES:
        raw_txt = qnx.jobs.results(job)[0].download_result().results
        with gzip.open(raw_gz, "wt", encoding="utf-8") as gz:
            gz.write(raw_txt)
        rec["raw_tsv_gz"] = str(raw_gz.relative_to(ROOT).as_posix()) if raw_gz.is_relative_to(ROOT) else str(raw_gz)
        rec["raw_tsv_gz_sha256"] = sha256_file(raw_gz)
    rec_path.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
    print(f"  [DONE]   {name} ({device}) status={rec['status']} cost={rec.get('cost_hqc')} HQC", flush=True)
    return rec, raw_txt


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", choices=["bond_lengths", "mid_circuit", "iceberg", "phase_56q", "all"], default="all")
    ap.add_argument("--device", default="Helios-1E", choices=sorted(ALLOWED_DEVICES))
    ap.add_argument("--quote-only", action="store_true", help="Run Helios-1SC quotes only (no Helios-1E execution)")
    ap.add_argument("--project", default="qat-n2-track-c-helios1e")
    ap.add_argument("--out-dir", type=Path, default=ROOT / "results/track_c_helios1e")
    ap.add_argument("--shots-phys", type=int, default=1200)
    ap.add_argument("--shots-enc", type=int, default=600)
    ap.add_argument("--shots-iceberg", type=int, default=600)
    ap.add_argument("--shots-56q", type=int, default=500)
    ap.add_argument("--chi", type=int, default=64)
    ap.add_argument("--max-cost", type=float, default=1500.0)
    args = ap.parse_args()

    # Non-negotiable guardrail check
    assert_no_real_qpu(args.device)
    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "circuits").mkdir(exist_ok=True)

    import qnexus as qnx
    project = qnx.projects.get_or_create(name=args.project)
    qnx.context.set_active_project(project)
    print(f"[Track C Helios-1E] project={args.project} domain={qnx.config.CONFIG.domain} suite={args.suite} device={args.device}", flush=True)

    V4, _, _ = build_422_code()
    V_ice, _, _ = build_iceberg_862_code()
    manifest_path = out_dir / "track_c_helios1e_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {
        "schema": "track-c-helios1e/1",
        "real_hardware": False,
        "real_helios1_hqc": 0.0,
        "device_label": "Helios-1E noisy emulator (QSystemErrorModel) + Helios-1SC syntax/price checker",
        "suites": {},
    }

    suites = ["bond_lengths", "mid_circuit", "iceberg", "phase_56q"] if args.suite == "all" else [args.suite]

    # --- Suite A: [[4,2,2]]x2 Equal-HQC Generalization (R = 1.50 A & 3.00 A) ---
    if "bond_lengths" in suites:
        print("\n=== Suite A: [[4,2,2]]x2 Equal-HQC Generalization (R = 1.50 A, 3.00 A) ===", flush=True)
        bl_res = {}
        for tag, r_lbl in (("1-50", "1.50A"), ("3-00", "3.00A")):
            fp = ROOT / f"benchmarks/hamiltonians/qat_n2_ccpvdz/n2_{tag}_14e_28o.fcidump"
            core = build_4q_core_from_path(fp, [5, 7, 6, 8], 0b1010)
            params, fit_err = fit_n2_4q_ansatz(core)
            print(f"  [{r_lbl}] HF={core['e_hf_eh']:.6f} FCI={core['e_fci_eh']:.6f} corr={core['corr_meh']:.2f} mEh fit_err={fit_err:.4f} mEh params={np.round(params, 5).tolist()}", flush=True)
            rec_r = dict(
                geometry=r_lbl, fcidump_sha256=core["fcidump_sha256"],
                e_hf_eh=core["e_hf_eh"], e_fci_eh=core["e_fci_eh"], corr_meh=core["corr_meh"],
                hf_overlap_sq=core["hf_overlap_sq"], ansatz_params=[float(x) for x in params],
                fit_err_meh=round(fit_err, 5), quotes={}, runs={},
            )
            arrays: dict[tuple[str, str], np.ndarray] = {}
            for basis in ("Z", "X", "Y"):
                c4, c8, meta = build_n2_422_matched_pair(core, V4, params, n_trotter_steps=3, basis=basis, mid_circuit_mode="none")
                for arm, circ, nsh in (("phys4q", c4, args.shots_phys), ("enc422x2", c8, args.shots_enc)):
                    jname = f"bl_{tag}_{arm}_{basis}"
                    bc, stats = compile_circuit_to_qir_bc(circ, name=jname)
                    (out_dir / "circuits" / f"{jname}.bc").write_bytes(bc)
                    q_rec, _ = submit_or_harvest_job(qnx, project, bc, stats, jname, "Helios-1SC", nsh, args.max_cost, out_dir)
                    rec_r["quotes"][jname] = dict(cost_hqc=q_rec.get("cost_hqc"), n_shots=nsh, n_2q=stats["n_2qb_gates"], job_id=q_rec["job_id"])
                    if not args.quote_only and args.device == "Helios-1E":
                        e_rec, raw = submit_or_harvest_job(qnx, project, bc, stats, jname, "Helios-1E", nsh, args.max_cost, out_dir, chi=args.chi, noisy=True)
                        arr, _, pmeta = parse_qir_labeled_shots(raw, stats["n_qubits"], expected_shots=nsh)
                        arrays[(arm, basis)] = arr
                        rec_r["runs"][jname] = dict(job_id=e_rec["job_id"], cost_hqc=e_rec.get("cost_hqc"), parse=pmeta, raw_sha256=e_rec.get("raw_tsv_gz_sha256"))
            if arrays:
                e_fci = core["e_fci_eh"]
                p_raw = decode_4q_energy(core["pauli_terms"], arrays[("phys4q", "Z")], arrays[("phys4q", "X")], arrays[("phys4q", "Y")], logical_8q=False, n_postselect=False)
                p_n2 = decode_4q_energy(core["pauli_terms"], arrays[("phys4q", "Z")], arrays[("phys4q", "X")], arrays[("phys4q", "Y")], logical_8q=False, n_postselect=True)
                e_raw = decode_4q_energy(core["pauli_terms"], arrays[("enc422x2", "Z")], arrays[("enc422x2", "X")], arrays[("enc422x2", "Y")], logical_8q=True, n_postselect=False)
                e_n2 = decode_4q_energy(core["pauli_terms"], arrays[("enc422x2", "Z")], arrays[("enc422x2", "X")], arrays[("enc422x2", "Y")], logical_8q=True, n_postselect=True)
                for d in (p_raw, p_n2, e_raw, e_n2):
                    d["err_meh"] = round((d["energy_eh"] - e_fci) * 1e3, 3)
                # Compute equal-HQC pricing model (fixed 5.0 HQC/basis -> slope = (cost - 5.0) / nsh)
                slopes_p = {b: (rec_r["quotes"][f"bl_{tag}_phys4q_{b}"]["cost_hqc"] - 5.0) / args.shots_phys for b in "ZXY"}
                slopes_e = {b: (rec_r["quotes"][f"bl_{tag}_enc422x2_{b}"]["cost_hqc"] - 5.0) / args.shots_enc for b in "ZXY"}
                # Variance-HQC product (mEh^2 * HQC) & analytic crossover B* where enc_n2 RMSE < phys_n2 RMSE
                var_hqc_p = sum(p_n2["var_per_raw_shot_eh2"][b] * slopes_p[b] for b in "ZXY") * 1e6
                var_hqc_e = sum(e_n2["var_per_raw_shot_eh2"][b] * slopes_e[b] for b in "ZXY") * 1e6
                bp, be = abs(p_n2["err_meh"]), abs(e_n2["err_meh"])
                b_star = None
                if be < bp and var_hqc_e > var_hqc_p:
                    b_star = round(15.0 + (var_hqc_e - var_hqc_p) / (bp ** 2 - be ** 2), 2)
                rec_r["analysis"] = dict(
                    phys4q_raw=p_raw, phys4q_n2_ps=p_n2, enc422x2_stab=e_raw, enc422x2_stab_n2_ps=e_n2,
                    hqc_slope_per_shot=dict(phys=slopes_p, enc=slopes_e),
                    var_hqc_product_meh2_hqc=dict(phys_n2_ps=round(var_hqc_p, 2), enc_n2_ps=round(var_hqc_e, 2)),
                    crossover_budget_hqc=b_star,
                )
                print(
                    f"  [{r_lbl} DECODED] phys_N2={p_n2['err_meh']:+.2f}+/-{p_n2['energy_se_eh']*1e3:.2f} mEh | "
                    f"enc_stab={e_raw['err_meh']:+.2f}+/-{e_raw['energy_se_eh']*1e3:.2f} | "
                    f"enc_N2={e_n2['err_meh']:+.2f}+/-{e_n2['energy_se_eh']*1e3:.2f} | B*={b_star} HQC",
                    flush=True,
                )
            bl_res[r_lbl] = rec_r
        manifest["suites"]["bond_lengths"] = bl_res

    # --- Suite B: Mid-Circuit Flag / Syndrome Checks vs End-of-Circuit PS (R = 2.00 A) ---
    if "mid_circuit" in suites:
        print("\n=== Suite B: Mid-Circuit Flagged Syndrome Checks vs End-of-Circuit PS (R = 2.00 A) ===", flush=True)
        fp2 = ROOT / "benchmarks/hamiltonians/qat_n2_ccpvdz/n2_2-00_14e_28o.fcidump"
        core2 = build_4q_core_from_path(fp2, [5, 7, 6, 8], 0b1010)
        params2, _ = fit_n2_4q_ansatz(core2)
        mc_res = dict(geometry="2.00A", e_fci_eh=core2["e_fci_eh"], depths={})
        for m_steps in (3, 6):
            d_rec = dict(n_trotter_steps=m_steps, modes={})
            nsh = args.shots_enc
            for mode in ("none", "unflagged", "flagged"):
                m_entry = dict(mode=mode, quotes={}, runs={})
                arrays: dict[str, tuple[np.ndarray, dict[str, np.ndarray]]] = {}
                for basis in ("Z", "X", "Y"):
                    _, c8, meta = build_n2_422_matched_pair(core2, V4, params2, n_trotter_steps=m_steps, basis=basis, mid_circuit_mode=mode)
                    jname = f"mc_m{m_steps}_{mode}_{basis}"
                    allow_mc = (mode != "none")
                    bc, stats = compile_circuit_to_qir_bc(c8, name=jname, allow_mid_circuit=allow_mc)
                    (out_dir / "circuits" / f"{jname}.bc").write_bytes(bc)
                    q_rec, _ = submit_or_harvest_job(qnx, project, bc, stats, jname, "Helios-1SC", nsh, args.max_cost, out_dir)
                    m_entry["quotes"][basis] = dict(cost_hqc=q_rec.get("cost_hqc"), n_shots=nsh, n_2q=stats["n_2qb_gates"], job_id=q_rec["job_id"], qir_profile=stats["qir_profile"])
                    if not args.quote_only and args.device == "Helios-1E":
                        e_rec, raw = submit_or_harvest_job(qnx, project, bc, stats, jname, "Helios-1E", nsh, args.max_cost, out_dir, chi=args.chi, noisy=True)
                        extra_r = {}
                        if mode == "unflagged":
                            extra_r = {"syn": meta["n_syn_bits"]}
                        elif mode == "flagged":
                            extra_r = {"syn": meta["n_syn_bits"], "flg": meta["n_flg_bits"]}
                        arr, earrs, pmeta = parse_qir_labeled_shots(raw, 8, expected_shots=nsh, primary_reg="c", extra_regs=extra_r)
                        arrays[basis] = (arr, earrs)
                        m_entry["runs"][basis] = dict(job_id=e_rec["job_id"], cost_hqc=e_rec.get("cost_hqc"), parse=pmeta, raw_sha256=e_rec.get("raw_tsv_gz_sha256"))
                if arrays:
                    # End-of-circuit only survival & energy (ignoring mid-circuit flags!)
                    eoc_n2 = decode_4q_energy(core2["pauli_terms"], arrays["Z"][0], arrays["X"][0], arrays["Y"][0], logical_8q=True, n_postselect=True)
                    eoc_n2["err_meh"] = round((eoc_n2["energy_eh"] - core2["e_fci_eh"]) * 1e3, 3)
                    m_entry["end_of_circuit_only"] = eoc_n2
                    if mode != "none":
                        filt = {}
                        mc_stats = {}
                        for basis in ("Z", "X", "Y"):
                            arr, earrs = arrays[basis]
                            ok = np.ones(len(arr), dtype=bool)
                            syn_ok = np.all(earrs["syn"] == 0, axis=1)
                            ok &= syn_ok
                            flg_rate = 0.0
                            if mode == "flagged":
                                flg_ok = np.all(earrs["flg"] == 0, axis=1)
                                flg_rate = float(np.mean(~flg_ok))
                                ok &= flg_ok
                            filt[basis] = arr[ok]
                            mc_stats[basis] = dict(
                                mid_syn_reject_frac=round(float(np.mean(~syn_ok)), 5),
                                mid_flg_reject_frac=round(flg_rate, 5),
                                mid_joint_accept_frac=round(float(np.mean(ok)), 5),
                            )
                        mc_n2 = decode_4q_energy(core2["pauli_terms"], filt["Z"], filt["X"], filt["Y"], logical_8q=True, n_postselect=True)
                        mc_n2["err_meh"] = round((mc_n2["energy_eh"] - core2["e_fci_eh"]) * 1e3, 3)
                        # Total survival = mid_accept * end_accept
                        for b in "ZXY":
                            mc_n2["kept_shots"][b] = mc_n2["kept_shots"][b]
                            mc_n2["total_shots"][b] = nsh
                            mc_n2["survival"][b] = round(mc_n2["kept_shots"][b] / nsh, 5)
                        m_entry["with_mid_circuit_ps"] = mc_n2
                        m_entry["mid_circuit_stats"] = mc_stats
                    print(
                        f"  [m={m_steps} {mode:9s}] EOC err={eoc_n2['err_meh']:+.2f} mEh surv={eoc_n2['survival']} "
                        + (f"| MID+EOC err={m_entry['with_mid_circuit_ps']['err_meh']:+.2f} mEh surv={m_entry['with_mid_circuit_ps']['survival']}" if mode != "none" else ""),
                        flush=True,
                    )
                d_rec["modes"][mode] = m_entry
            mc_res["depths"][f"m{m_steps}"] = d_rec
        manifest["suites"]["mid_circuit"] = mc_res

    # --- Suite C: Iceberg [[8,6,2]] Full Triple-Bond CAS(6e,6o) N2 (R = 2.00 A) ---
    if "iceberg" in suites:
        print("\n=== Suite C: Iceberg [[8,6,2]] Full Triple-Bond CAS(6e,6o) N2 (R = 2.00 A) ===", flush=True)
        fp2 = ROOT / "benchmarks/hamiltonians/qat_n2_ccpvdz/n2_2-00_14e_28o.fcidump"
        core6 = build_n2_6q_triple_bond_core(fp2)
        params6, fit_err6 = fit_n2_6q_ansatz(core6)
        print(
            f"  [CAS(6e,6o)] [4,9,5,7,6,8] HF={core6['e_hf_eh']:.6f} FCI={core6['e_fci_eh']:.6f} "
            f"corr={core6['corr_meh']:.2f} mEh |HF|^2={core6['hf_overlap_sq']} fit_err={fit_err6:.3f} mEh",
            flush=True,
        )
        ice_rec = dict(
            geometry="2.00A", act_idx=core6["act_idx"], fcidump_sha256=core6["fcidump_sha256"],
            e_hf_eh=core6["e_hf_eh"], e_fci_eh=core6["e_fci_eh"], corr_meh=core6["corr_meh"],
            hf_overlap_sq=core6["hf_overlap_sq"], ansatz_params=[float(x) for x in params6],
            fit_err_meh=round(fit_err6, 4), quotes={}, runs={},
        )
        arrays_ice: dict[tuple[str, str], np.ndarray] = {}
        for basis in ("Z", "X", "Y"):
            c6, c8, meta6 = build_iceberg_6q_matched_pair(core6, V_ice, params6, n_trotter_steps=2, dt=0.25, basis=basis, pauli_thr=0.05)
            for arm, circ, nsh in (("phys6q", c6, args.shots_phys), ("iceberg862", c8, args.shots_iceberg)):
                jname = f"ice_{arm}_{basis}"
                bc, stats = compile_circuit_to_qir_bc(circ, name=jname)
                (out_dir / "circuits" / f"{jname}.bc").write_bytes(bc)
                q_rec, _ = submit_or_harvest_job(qnx, project, bc, stats, jname, "Helios-1SC", nsh, args.max_cost, out_dir)
                ice_rec["quotes"][jname] = dict(cost_hqc=q_rec.get("cost_hqc"), n_shots=nsh, n_2q=stats["n_2qb_gates"], job_id=q_rec["job_id"])
                if not args.quote_only and args.device == "Helios-1E":
                    e_rec, raw = submit_or_harvest_job(qnx, project, bc, stats, jname, "Helios-1E", nsh, args.max_cost, out_dir, chi=args.chi, noisy=True)
                    arr, _, pmeta = parse_qir_labeled_shots(raw, stats["n_qubits"], expected_shots=nsh)
                    arrays_ice[(arm, basis)] = arr
                    ice_rec["runs"][jname] = dict(job_id=e_rec["job_id"], cost_hqc=e_rec.get("cost_hqc"), parse=pmeta, raw_sha256=e_rec.get("raw_tsv_gz_sha256"))
        if arrays_ice:
            p_raw = decode_n2_6q_energy_from_shots(core6["pauli_terms"], arrays_ice[("phys6q", "Z")], arrays_ice[("phys6q", "X")], arrays_ice[("phys6q", "Y")], iceberg_8q=False, n_postselect=False)
            p_n3 = decode_n2_6q_energy_from_shots(core6["pauli_terms"], arrays_ice[("phys6q", "Z")], arrays_ice[("phys6q", "X")], arrays_ice[("phys6q", "Y")], iceberg_8q=False, n_postselect=True)
            i_raw = decode_n2_6q_energy_from_shots(core6["pauli_terms"], arrays_ice[("iceberg862", "Z")], arrays_ice[("iceberg862", "X")], arrays_ice[("iceberg862", "Y")], iceberg_8q=True, n_postselect=False)
            i_n3 = decode_n2_6q_energy_from_shots(core6["pauli_terms"], arrays_ice[("iceberg862", "Z")], arrays_ice[("iceberg862", "X")], arrays_ice[("iceberg862", "Y")], iceberg_8q=True, n_postselect=True)
            for d in (p_raw, p_n3, i_raw, i_n3):
                d["err_meh"] = round((d["energy_eh"] - core6["e_fci_eh"]) * 1e3, 3)
            ice_rec["analysis"] = dict(phys6q_raw=p_raw, phys6q_n3_ps=p_n3, iceberg862_stab=i_raw, iceberg862_stab_n3_ps=i_n3)
            print(
                f"  [ICEBERG DECODED] phys6q_N3={p_n3['err_meh']:+.2f}+/-{p_n3['energy_se_eh']*1e3:.2f} mEh | "
                f"iceberg_stab={i_raw['err_meh']:+.2f}+/-{i_raw['energy_se_eh']*1e3:.2f} | "
                f"iceberg_N3={i_n3['err_meh']:+.2f}+/-{i_n3['energy_se_eh']*1e3:.2f} mEh | surv={i_n3['survival']}",
                flush=True,
            )
        manifest["suites"]["iceberg"] = ice_rec

    # --- Suite D: 56q Zero-Ancilla S+H Y-Quadrature Phase-Interference (N2 14e,28o) ---
    if "phase_56q" in suites:
        print("\n=== Suite D: 56q Zero-Ancilla S+H Y-Quadrature Phase-Interference (N2 14e,28o) ===", flush=True)
        circ56, meta56 = build_n2_56q_phase_interference_circuit()
        bc56, stats56 = compile_circuit_to_qir_bc(circ56, name="n2_56q_im_phase")
        (out_dir / "circuits" / "n2_56q_im_phase.bc").write_bytes(bc56)
        print(
            f"  [56q BUILT] nq={stats56['n_qubits']} 2q={stats56['n_2qb_gates']} depth2q={stats56['depth_2q']} "
            f"| ideal 2*Im={meta56['exact_ideal_prediction']['two_im_cross']:+.4f} "
            f"(p+={meta56['exact_ideal_prediction']['p_plus_ideal']:.4f}, p-={meta56['exact_ideal_prediction']['p_minus_ideal']:.4f}, "
            f"SNR@500={meta56['exact_ideal_prediction']['expected_snr_500sh']:.2f} sigma)",
            flush=True,
        )
        q56, _ = submit_or_harvest_job(qnx, project, bc56, stats56, "n2_56q_im_phase", "Helios-1SC", args.shots_56q, args.max_cost, out_dir)
        p56_rec = dict(meta=meta56, stats=stats56, quote=dict(cost_hqc=q56.get("cost_hqc"), n_shots=args.shots_56q, job_id=q56["job_id"]))
        if not args.quote_only and args.device == "Helios-1E":
            e56, raw56 = submit_or_harvest_job(qnx, project, bc56, stats56, "n2_56q_im_phase", "Helios-1E", args.shots_56q, args.max_cost, out_dir, chi=args.chi, noisy=True)
            arr56, _, pmeta56 = parse_qir_labeled_shots(raw56, 56, expected_shots=args.shots_56q)
            phys56 = extract_56q_interference(arr56, meta56["primary_pair"]["i"], meta56["primary_pair"]["a"], meta56["occ_orbs"], norb=28)
            ideal_val = meta56["exact_ideal_prediction"]["two_im_cross"]
            phys56["ideal_prediction"] = ideal_val
            phys56["z_vs_ideal_sigma"] = round(abs(phys56["cross_est"] - ideal_val) / max(phys56["cross_se"], 1e-12), 3)
            p56_rec["run"] = dict(job_id=e56["job_id"], cost_hqc=e56.get("cost_hqc"), parse=pmeta56, raw_sha256=e56.get("raw_tsv_gz_sha256"))
            p56_rec["physics"] = phys56
            print(
                f"  [56q HELIOS-1E DECODED] 2*Im={phys56['cross_est']:+.4f}+/-{phys56['cross_se']:.4f} "
                f"(ideal={ideal_val:+.4f}, z_vs_zero={phys56['z_vs_zero_sigma']:.2f} sigma, "
                f"n+={phys56['n_plus']}, n-={phys56['n_minus']}, 52q_spectator_surv={phys56['spectator_52q_n_conserving_frac']*100:.1f}%)",
                flush=True,
            )
        manifest["suites"]["phase_56q"] = p56_rec

    manifest["updated_utc"] = datetime.now(timezone.utc).isoformat()
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved manifest -> {manifest_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
