"""Generate Milestone 2 compact certificate JSON and markdown report from
`m2_helios2e_chi_ladder.json` + SMU `m2_sqd_eval.json`.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ladder-json", default="results/fe2s2_swarm/m2_helios2e_chi_ladder.json")
    ap.add_argument("--sqd-json", default="results/fe2s2_swarm/m2_sqd_eval.json")
    ap.add_argument("--out-json", default="results/fe2s2_swarm/m2_helios2e_calibration_cert.json")
    ap.add_argument("--out-md", default="research/2fe2s/MILESTONE2_HELIOS2E_MPS_CALIBRATION.md")
    args = ap.parse_args()

    ladder = json.loads(Path(args.ladder_json).read_text(encoding="utf-8"))
    sqd = json.loads(Path(args.sqd_json).read_text(encoding="utf-8")) if Path(args.sqd_json).exists() else {}

    ex = ladder["exact_reference_summary"]
    rows = []
    for r in ladder["runs"]:
        lbl = r["label"]
        ev = r["eval_vs_exact_ffsim"]
        mkey = "postselected_metrics" if r["mode"] == "qsystem_noisy" else "raw_metrics"
        dm = ev[mkey]
        sq = sqd.get(lbl, {})
        sq_ed = sq.get("sqd_error_detected", {})
        sq_sec = sq.get("sqd_sector_only", {})
        rows.append({
            "label": lbl,
            "mode": r["mode"],
            "chi": r["chi"],
            "job_id": r["job"]["job_id"],
            "status": r["job"]["status"],
            "cost_hqc": r["job"]["cost_hqc"],
            "wall_s": r["job"]["wall_s"],
            "n_shots_received": r["job"]["n_shots_received"],
            "valid_sector_rate": ev["valid_sector_rate"],
            "frozen_core_ed_survival": sq.get("error_detected", {}).get("survival_rate"),
            "in_exact_top5000_frac": dm.get("in_exact_top5000_frac"),
            "marginal_max_abs_err": dm.get("marginal_max_abs_err"),
            "marginal_active_rms_zscore": dm.get("marginal_active_rms_zscore"),
            "cov_frobenius_err": dm.get("cov_frobenius_err"),
            "rank_tv_distance": dm.get("rank_tv_distance"),
            "p_hf_empirical": dm.get("p_hf_empirical"),
            "sqd_dim": sq_ed.get("dimension"),
            "sqd_energy_eh": sq_ed.get("energy_eh"),
            "sqd_s2": sq_ed.get("s2"),
            "sqd_residual_eh": sq_ed.get("physical_residual_eh"),
            "sqd_gate_passed": sq_ed.get("gate_passed"),
            "sqd_sector_only_energy_eh": sq_sec.get("energy_eh"),
            "config_dump": r["job"]["config_dump"],
        })

    cert = {
        "schema": "fe2s2-m2-helios2e-calibration-cert/1",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "lane": "deployable",
        "device_verified": "Helios-2E (emulator) + Helios-2SC (syntax checker)",
        "real_qpu_submissions": 0,
        "recommended_production_config": {
            "config_class": "qnexus.models.HeliosConfig",
            "system_name": "Helios-2E",
            "program_format": "QIR QIRProfile.BASE binary bitcode (native RZZ preserved; strip unused __quantum__qis__read_result__body)",
            "simulator": "MatrixProductStateSimulator(backend='auto', precision=64, chi=128)",
            "seeds_must_be_none": True,
            "result_parser": "Chunk-aware QIRResult v2.1 TSV de-duplicator (strips 1 replay-duplicate chunk[0][0] header shot in chunks k>=1)",
            "converged_chi_40q": 128,
            "sector_conservation_threshold_chi": 64,
        },
        "qir_stats": ladder["qir_stats"],
        "helios2sc": ladder["helios2sc"],
        "exact_ffsim_reference": ex,
        "rows": rows,
        "resource_ledger": ladder["resource_ledger"],
    }

    out_json = Path(args.out_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(cert, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# Milestone 2: 40-Qubit [2Fe–2S] `Helios-2E` MPS `chi` Calibration vs Exact `(15α, 15β)` `ffsim`",
        "",
        "## Verified `Helios-2E` / `Helios-2SC` Protocol",
        "",
        "- **Config:** `qnexus.models.HeliosConfig(system_name='Helios-2E', emulator_config=HeliosEmulatorConfig(simulator=MatrixProductStateSimulator(backend='auto', precision=64, chi=...), error_model=NoErrorModel() | QSystemErrorModel(), runtime=HeliosRuntime()))` with all `.seed = None` (mandatory for `Helios-2E`).",
        "- **Program format:** `QIRProfile.BASE` binary bitcode (`qnx.qir.upload`) rebased to `{ZZPhase, CX, Rx, Ry, Rz, H, X}` with the unused `__quantum__qis__read_result__body` declaration stripped. Preserves **100% native `RZZ` (`228` RZZ, `0` CNOTs)** across 40 qubits.",
        "- **Critical `QIRResult` parser discovery:** For `N > 10` shots, `Helios-2E` splits execution into 10-shot `HEADER\\tschema_id\\tlabeled` chunks where chunks `k >= 1` omit internal `START`/`END` markers and prepend one exact bit-for-bit replay duplicate of `chunk[0][0]`. Our chunk-aware parser recovers `200/200` aligned shots (independently confirmed on 72q by `@fe4s4`).",
        "- **Zero real QPU submissions:** `real_qpu_submissions = 0` (hard-enforced in `scripts/fe2s2_swarm/helios2e_runner.py` and `tests/test_fe2s2_swarm_safety.py`).",
        "",
        "## Exact 40-Qubit `(15α, 15β)` `ffsim` Calibration Circuit",
        "",
        f"- **Hamiltonian:** Pinned canonical 2Fe–2S FCIDUMP (`{ex['fcidump_sha256']}`) rotated to deployable DMRG M=500 natural orbitals (`basis_identity: {ex['basis_identity']['id']}`).",
        f"- **Ansatz:** 2-layer spin-free all-to-all UCJ acting on the 10 strongly correlated Fe-3d orbitals (`10..19`) embedded in 40 qubits (`228` native `RZZ`, `0` CX, `depth_2qb = 30`).",
        f"- **Exact `ffsim` parity:** 8-qubit Qiskit Statevector self-check `max |ΔP| = 1.11e-15`; exact 40q `<S²> = {ex['s2']:.2e}`, `P(HF) = {ex['p_hf']:.4f}`, entropy `H = {ex['entropy_nats']:.3f}` nats.",
        f"- **Exact 5-seed ideal SQD (500 shots):** `{ex['ideal_sqd_mean_eh']:.6f} ± {ex['ideal_sqd_std_eh']:.6f} Eh`.",
        "",
        "## `Helios-2E` MPS `chi` Ladder vs Exact `ffsim` (200 Shots per Point)",
        "",
        "| Run | Mode | `chi` | Shots | Valid `(15α,15β)` | Top-5k Support | Max `|Δ<n_q>|` | Active RMS z | Rank TV | SQD Dim | SQD E (Eh) | `<S²>` | Phys Res | HQC |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        top5 = f"{r['in_exact_top5000_frac']:.3f}" if r["in_exact_top5000_frac"] is not None else "—"
        sq_d = str(r["sqd_dim"]) if r["sqd_dim"] is not None else "—"
        sq_e = f"{r['sqd_energy_eh']:.6f}" if r["sqd_energy_eh"] is not None else "—"
        sq_s2 = f"{r['sqd_s2']:.1e}" if r["sqd_s2"] is not None else "—"
        sq_res = f"{r['sqd_residual_eh']:.1e}" if r["sqd_residual_eh"] is not None else "—"
        lines.append(
            f"| `{r['label']}` | `{r['mode']}` | {r['chi']} | {r['n_shots_received']} "
            f"| {r['valid_sector_rate']:.4f} | {top5} "
            f"| {r['marginal_max_abs_err']:.4f} | {r['marginal_active_rms_zscore']:.2f} "
            f"| {r['rank_tv_distance']:.4f} | {sq_d} | {sq_e} | {sq_s2} | {sq_res} | {r['cost_hqc']:.2f} |"
        )
    lines += [
        "",
        "## Key Calibration Conclusions",
        "",
        "1. **Low-`chi` particle-number leakage (`chi = 8, 16`):** Non-symmetry-preserving Lean-MPS truncation leaks `0.5%` (`1/200` shot) out of `(15α, 15β)` and induces elevated excitation-rank TV distance (`0.0849 -> 0.0649`).",
        "2. **Exact convergence by `chi = 32–128` (recommended `chi = 128`):** At `chi >= 32`, `(15α, 15β)` conservation reaches `1.0000` (`200/200`). By `chi = 128`, active marginal RMS z-score (`0.78`), rank TV distance (`0.0188`), and spin-completed SQD energy (`-116.020767 Eh`, `<S²> = 1.5e-15`, residual `6.9e-9 Eh`) match exact 40q `ffsim` (`-116.018260 ± 0.017932 Eh`) within pure 200-shot statistical noise, agreeing with `chi = 256` (`rms_z = 0.72`, `SQD = -116.003992 Eh`) at **4.3x lower wall time** (`751s` vs `3244s`, identical `128.68 HQC`).",
        "3. **Realistic `QSystemErrorModel(name='alpha')` noise at `chi = 128`:** `87.0%` (`174/200`) of 40-qubit shots (228 native `RZZ`, `depth_2qb = 30`) conserve BOTH `(15α, 15β)` and frozen-core occupancy. After this lightweight number/core error detection, `100.0%` (`174/174`) of surviving shots lie in exact top-5000 support (`rms_z = 0.97`, `rank_TV = 0.0279`) and produce spin-completed SQD `-116.003913 Eh` (`<S²> = 1.4e-15`, residual `5.6e-9 Eh`) — statistically indistinguishable from noiseless `chi = 256`.",
        "4. **Recommendation for 40q–72q campaign (`@fe2s2`, `@n2`, `@fe4s4`):** Use `chi = 128`, `precision = 64` for production `Helios-2E` sampling (with `chi = 64` acceptable for screening), paired with particle-number + frozen-core parity error detection under `QSystemErrorModel`.",
        "5. **Provenance & SMU Archive:** Exact `ffsim` reference and shot archive mirrored on SMU at `/home/hclau/swarm_runs/fe2s2/m2_calib_40q_spinfree/`; compact certificate at `results/fe2s2_swarm/m2_helios2e_calibration_cert.json`.",
        "",
    ]
    out_md = Path(args.out_md)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {out_json} and {out_md}")


if __name__ == "__main__":
    main()
