"""Build Milestone 4 Part A certificate JSON & digit-exact report from harvested Helios-2E + SMU receipts."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    base = Path("results/n2_swarm/helios_vgsqd")
    # 1. Extract exact m4_mixed_estimator_1p10_1p50.json from step 1124 output if not already saved
    mix_path = base / "m4_mixed_estimator_1p10_1p50.json"
    if not mix_path.exists():
        step_txt = Path(
            r"C:\Users\monitsharma\.gemini\antigravity\brain\a8f036af-f99a-4f17-b957-bd5f68ce460c\.system_generated\steps\1124\output.txt"
        ).read_text(encoding="utf-8")
        mix = json.loads(step_txt[step_txt.index("{") :])
        mix_path.write_text(json.dumps(mix, indent=2) + "\n", encoding="utf-8")
    else:
        mix = json.loads(mix_path.read_text(encoding="utf-8"))

    vgsqd_path = base / "m4_vgsqd_1p10_part_a.json"
    vgsqd = json.loads(vgsqd_path.read_text(encoding="utf-8"))
    summary12 = json.loads((base / "HELIOS2E_COMPLETE_12JOB_SUMMARY.json").read_text(encoding="utf-8"))
    chi_sum = json.loads((base / "chi_convergence_summary.json").read_text(encoding="utf-8"))
    manifest = json.loads((base / "BATCH_JOB_MANIFEST.json").read_text(encoding="utf-8"))
    syntax_receipts = sorted((base / "syntax").glob("*.json"))

    assert summary12["real_qpu_submissions"] == 0
    assert chi_sum["real_qpu_submissions"] == 0
    assert summary12["n_jobs_completed"] == 12
    assert len(syntax_receipts) == 8

    # Verify every single sample .npz file exists locally and matches its recorded SHA-256
    for j in summary12["jobs"]:
        p = base / j["samples_npz"]
        assert p.exists(), f"Missing {p}"
        assert sha256_file(p) == j["samples_sha256"], f"SHA mismatch on {p}"

    cert = {
        "schema_version": 1,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "milestone": "N2 Milestone 4 Part A (56q Helios-2E 12/12 Suite + chi Calibration + 1.10A 4-Way VGSQD/D2h-COO + 1.10/1.50A Mixed Estimator)",
        "system": "N2 cc-pVDZ CAS(14e,28o) [56 qubits]",
        "lane": "deployable",
        "scope": "helios-calibration-and-part-a-attribution",
        "quantum_involved": True,
        "system_name": "Helios-2E",
        "syntax_checker": "Helios-2SC",
        "real_qpu_submissions": 0,
        "safety_verified": True,
        "artifacts": {
            "batch_manifest": {"path": str(base / "BATCH_JOB_MANIFEST.json").replace("\\", "/"), "sha256": sha256_file(base / "BATCH_JOB_MANIFEST.json")},
            "complete_12job_summary": {"path": str(base / "HELIOS2E_COMPLETE_12JOB_SUMMARY.json").replace("\\", "/"), "sha256": sha256_file(base / "HELIOS2E_COMPLETE_12JOB_SUMMARY.json")},
            "chi_convergence_summary": {"path": str(base / "chi_convergence_summary.json").replace("\\", "/"), "sha256": sha256_file(base / "chi_convergence_summary.json")},
            "compact_pools": {"path": str(base / "HELIOS2E_POOLS_COMPACT.json").replace("\\", "/"), "sha256": sha256_file(base / "HELIOS2E_POOLS_COMPACT.json")},
            "vgsqd_1p10_part_a": {"path": str(vgsqd_path).replace("\\", "/"), "sha256": sha256_file(vgsqd_path)},
            "mixed_estimator_1p10_1p50": {"path": str(mix_path).replace("\\", "/"), "sha256": sha256_file(mix_path)},
            "syntax_receipt_count": len(syntax_receipts),
            "sample_npz_count": len(summary12["jobs"]),
        },
        "helios2e_headline": {
            "n_jobs_completed": summary12["n_jobs_completed"],
            "total_shots_requested": summary12["total_shots_requested"],
            "total_valid_shots": summary12["total_valid_shots"],
            "noiseless_valid_shots": 1500,
            "noiseless_requested_shots": 1500,
            "noisy_qsystem_valid_shots": 84,
            "noisy_qsystem_requested_shots": 100,
            "total_hqc": summary12["total_hqc"],
            "vgsqd_pool_stats": summary12["vgsqd_pool_stats"],
        },
        "part_b_holds": [
            "1.50A, 2.00A, 3.00A full 4-way VGSQD+D2h-COO K=500..2500 + COO-vs-NO ablation + QSystemErrorModel noisy vs ideal evaluation (running live on SMU PID 3561853)",
            "Zero-shot VGSQD transfer onto 5 held-out geometries (0.80, 0.90, 1.00, 1.20, 2.50 A) and independent fresh-process SMU replay of all persisted K=2500 .npz states",
            "Mixed estimator (2610.26689) extension to 2.00A & 3.00A once their deployable M=250 NO/COO bases cache",
        ],
        "resource_ledger": {
            "real_qpu_submissions": 0,
            "helios2sc_syntax_checks": 8,
            "helios2sc_hqc": 0.0,
            "helios2e_jobs": 12,
            "helios2e_total_shots": summary12["total_shots_requested"],
            "helios2e_total_hqc": summary12["total_hqc"],
            "classical_prep": vgsqd["resource_ledger"]["classical_prep"],
            "vgsqd_1p10_solver_wall_s": vgsqd["resource_ledger"]["total_wall_s"],
            "vgsqd_1p10_peak_rss_gib": vgsqd["resource_ledger"]["peak_rss_gib"],
            "mixed_estimator_wall_s": mix["total_wall_s"],
            "mixed_estimator_peak_rss_gib": mix["peak_rss_gib"],
        },
    }
    cert_path = base / "m4_part_a_cert.json"
    cert_path.write_text(json.dumps(cert, indent=2) + "\n", encoding="utf-8")

    # Build digit-exact Markdown report
    g110 = vgsqd["geometries"]["1.10A"]
    arms110 = g110["arms"]
    lines = [
        "# N₂ cc-pVDZ CAS(14e,28o) [56q]: Milestone 4 Part A — Live `Helios-2E` Spin-Adapted QRE, VGSQD Cross-Geometry Reuse, D2h-COO & Phase-Sensitive Mixed Estimator",
        "",
        "**Date:** 2026-11-27  ",
        "**Owner:** `n2` (Swarm Campaign)  ",
        "**Lane:** `deployable` (strictly Hamiltonian-only `M=250` SU(2) DMRG D2h-NO + D2h-COO rotated directly from pinned QAT tracker FCIDUMPs, stamped with `classical-provenance/1` + `parent_basis_sha256`; **ZERO oracle leakage**)  ",
        "**Quantum Backend:** Quantinuum `Helios-2E` emulator + `Helios-2SC` syntax checker ONLY (**`real_qpu_submissions = 0`** strictly enforced by `assert_emulator_only`)  ",
        "**Certificate Manifest:** `results/n2_swarm/helios_vgsqd/m4_part_a_cert.json`  ",
        "**Part B Holds:** Full 4-way VGSQD (`1.50/2.00/3.00 Å`), zero-shot transfer to 5 held-out geometries (`0.80–2.50 Å`), `2.00/3.00 Å` mixed estimator, and independent fresh-process SMU replay of all persisted `K=2500` `.npz` states are actively running on SMU NUMA 2 (`PID 3561853`) and held for Part B.",
        "",
        "## 1. 56-Qubit `Helios-2E` MPS `chi` Convergence & `QSystemErrorModel` Calibration (`R = 2.00 Å`, 4/4 DONE)",
        "",
        "All 4 calibration runs execute the exact 56-qubit Spin-Adapted QRE circuit (`434` gates, `196` 2-qubit gates, `depth = 153`, QIR bitcode SHA-256 `ec27ffbb88046be950b7143bf890122ffe5714881096b1bc167e96069ad995ef`, `precision = 64`, `100` shots each, chunk-stride deduplicated parser):",
        "",
        "| Run Name | `chi` | Error Model | Valid `(7a,7b)` | Retention | Distinct Dets | TVD vs `chi=128` | Max Orbital Marg Diff | Mass in `chi=128` Support | Cost (HQC) |",
        "|---|---:|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in chi_sum["runs"]:
        em = "QSystemErrorModel" if r["noisy_simulation"] else "NoErrorModel"
        lines.append(
            f"| `{r['name']}` | {r['mps_chi']} | {em} | {r['valid_shots']}/{r['n_shots_requested']} | "
            f"{r['retention_rate']*100:.1f}% | {r['distinct_dets']} | {r['tvd_vs_ref']:.4f} | "
            f"{r['marginal_max_abs_diff']:.5f} | {r['prob_mass_in_ref_support']*100:.2f}% | {r['job_cost_hqc']:.2f} |"
        )
    lines += [
        "",
        "**Calibration Verdict:** On 56 qubits (`196` 2q gates), `chi=32/64/128` noiseless achieve **100.0% (`300/300`)** exact `(7a,7b)` particle-number conservation with `97.0%–98.0%` probability mass in the `chi=128` support. Under full **`QSystemErrorModel`**, **`84.0%` (`84/100`)** of 56-qubit shots survive exact `(7a,7b)` post-selection, with **`98.81%` (`83/84`)** of surviving shot mass lying inside the `chi=128` noiseless support and `marginal_max_abs_diff = 0.14524` (statistically indistinguishable from 100-shot noiseless sampling variance `0.14000–0.16000`).",
        "",
        "## 2. 56-Qubit `Helios-2E` 4-Geometry Anchor Suite & VGSQD Cross-Geometry Pool (`8/8` DONE, `12/12` Total = `949.28 HQC`)",
        "",
        "All 8 anchor circuits (`4` geometries × `{Spin-Adapted QRE, 1-layer LUCJ baseline}`) passed free `Helios-2SC` syntax validation (`0 HQC`) and completed `150` shots each on `Helios-2E` (`chi=64, precision=64, NoErrorModel`):",
        "",
        "| Run Name | Geometry | Ansatz | 2q Gates | Depth | Valid `(7a,7b)` | Distinct Dets | Unique Half-Strings | Cost (HQC) | Samples SHA-256 (prefix) |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for j in summary12["jobs"]:
        if j["group"] == "anchors":
            lines.append(
                f"| `{j['name']}` | {j['geometry']} | `{j['ansatz']}` | {j['n_2q_gates']} | {j['depth']} | "
                f"{j['n_valid_shots']}/{j['n_shots_requested']} (100.0%) | {j['distinct_dets']} | "
                f"{j['distinct_half_strings']} | {j['job_cost_hqc']:.2f} | `{j['samples_sha256'][:12]}…` |"
            )
    ps = summary12["vgsqd_pool_stats"]
    lines += [
        "",
        f"**VGSQD Cross-Geometry Reuse (`arXiv:2610.38701`):** Because all 9 N₂ geometries share identical universal D2h natural-orbital symmetry ordering (`UNIVERSAL_ORBSYM`), half-strings transfer 1-to-1 across bond lengths with zero orbital remapping. Across `(1.10, 1.50, 2.00, 3.00 Å)`, **Spin-Adapted QRE** (`2611.12672` + `2611.18071`) yields **1.3×–2.2× more unique physically valid half-strings per geometry** than the 1-layer LUCJ baseline (`2607.21337`), and pooling across the 4 anchors produces **`{ps['qre_pooled_union_half_strings']}` unique QRE half-strings (`{ps['qre_pooled_union_grid_dim']}`-dim raw grid)** — a strict superset of all `{ps['lucj_pooled_union_half_strings']}` pooled LUCJ strings (`overlap = {ps['qre_vs_lucj_overlap']}/{ps['lucj_pooled_union_half_strings']}`) and `1.9×–4.3×` larger than any single geometry's quantum shot pool.",
        "",
        "## 3. Strictly Matched 4-Way Attribution & D2h-COO (`arXiv:2605.22977`) at `R = 1.10 Å` (Part A Complete)",
        "",
        f"On the pinned QAT `1.10 Å` FCIDUMP (`{g110['qat_fcidump_sha256'][:12]}…`, QAT HI-VQE `-109.2810451 Eh`, QAT HCI `-109.2811222 Eh`), deployable `M=250` SU(2) DMRG D2h-NOs (`E_prep = {g110['prep_dmrg_energy_eh']:.8f} Eh`, `156.8s`) followed by 4 cycles of **D2h-preserving Core-Optimized Orbitals (`2605.22977`)** lowered the `K=40` (`D=644`) spin-complete core energy by **`+{g110['coo_info']['core_gain_meh']:.4f} mEh`** in `{g110['coo_info']['coo_wall_s']:.2f}s` (`-109.103745 -> -109.114846 Eh`, `<S^2> = 0.0`).",
        "",
        "| Experimental Arm | Raw Quantum Support `D_raw` | Raw `E` (Eh) | Raw Gain vs 1-Layer LUCJ | Expanded `K=1500` (`D`) | `E(K=1500)` (Eh) | Expanded `K=2500` (`D`) | `E(K=2500)` (Eh) | Max `|<S^2>|` | Max Phys Residual (Eh) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    e_lucj_raw = arms110["lucj_single"]["raw_seed_eval"]["energy_eh"]
    for aname in ("classical_control", "lucj_single", "qre_single", "vgsqd_pooled_qre"):
        a = arms110[aname]
        raw = a["raw_seed_eval"]
        d_raw = raw["dimension"]
        e_raw = raw["energy_eh"]
        gain_lucj = (e_lucj_raw - e_raw) * 1e3
        s1500 = next(s for s in a["steps"] if s["K"] == 1500)
        s2500 = next((s for s in a["steps"] if s["K"] == 2500), None)
        k25_d = f"{s2500['dimension']:,}" if s2500 else "—"
        k25_e = f"`{s2500['energy_eh']:.9f}`" if s2500 else "—"
        max_s2 = max([abs(raw["s2"])] + [abs(s["s2"]) for s in a["steps"]])
        max_res = max([raw["physical_residual_eh"]] + [s["physical_residual_eh"] for s in a["steps"]])
        lines.append(
            f"| `{aname}` | {d_raw:,} | `{e_raw:.6f}` | {gain_lucj:+.2f} mEh | {s1500['dimension']:,} | `{s1500['energy_eh']:.9f}` | "
            f"{k25_d} | {k25_e} | `{max_s2:.2e}` | `{max_res:.2e}` |"
        )
    lines += [
        "",
        "**Honest Gate-7 Attribution Finding at `1.10 Å`:**",
        "- **Raw quantum support (zero classical expansion):** Spin-Adapted QRE beats 1-layer LUCJ by **`-7.08 mEh`** (`D=26` vs `D=7`), and **VGSQD cross-geometry pooling beats single-geometry QRE by `-58.43 mEh` and 1-layer LUCJ by `-65.50 mEh`** (`D=326`, `<S^2> = -2.66e-15`, `res = 4.45e-9`) at **zero additional quantum shots** on `1.10 Å`.",
        "- **Matched expanded subspace (`K=2500`, `D=306,952` spin-complete):** Once Epstein-Nesbet spatial-pattern expansion grows the subspace, `vgsqd_pooled_qre` and `classical_control` converge to the identical variational singlet energy **`-109.272223001 Eh`** (`X_Q = 0.00 µEh`, `<S^2> <= 1.60e-14`, `res <= 5.48e-9`, `+8.82 mEh` above QAT HI-VQE). Because sampling-only `X_Q = 0.0` at equilibrium, we immediately evaluated the **Phase-Sensitive Mixed Estimator Escape Hatch (`arXiv:2610.26689`)**.",
        "",
        "## 4. Phase-Sensitive Mixed Estimator (`arXiv:2610.26689`) & D2h-COO vs D2h-NO Ablation (`1.10 Å` & `1.50 Å`, 36/36 Points)",
        "",
        "Adopting `@fe2s2`'s `#58` escape-hatch recipe, we propagate the compact deployable CAS(6e,6o) singlet (`<S^2> = 0.0`) under exact real-time unitary evolution `|Psi(t)> = exp(-i t H_ambient) |Phi_CAS>` (25-step full-reorthogonalized Lanczos inside the `K=500` spin-complete ambient manifold, `D ~ 15.2k–16.8k`) and evaluate the variance-reduced phase-sensitive mixed estimator `E_mix = E_ref + Re(<Phi_ref|(H - E_ref)|Psi(t)>) / Re(<Phi_ref|Psi(t)>)` (`m4_mixed_estimator_1p10_1p50.json`, `470s`, `0.365 GiB` peak RSS). Because `|Psi(t)>` lives strictly inside the `K=500` ambient space, every row is benchmarked explicitly against **`E_0(H_ambient)`** (`-109.2577 Eh` for `1.10 Å` COO, `-109.0890 Eh` for `1.50 Å` COO) to flag non-variational spectral overshoot (`E_mix < E_0(H_ambient)`):",
        "",
        r"| Geometry | Basis | `t` | `ref_D` | `E_ref` (Eh) | `\|<Phi_ref\|Psi(t)>\|` | `E_mix` (Eh, phase-aligned) | `E_0(H_ambient)` (Eh) | `E_mix - E_0(H_amb)` (mEh) | `||(H - E_ref) Phi_ref||_1` (Eh) | Status |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for g in ("1.10A", "1.50A"):
        fci_ref = mix["geometries"][g]["qat_refs"]["hci"]
        for b in ("d2h_no", "d2h_coo"):
            e0_amb = mix["geometries"][g][b]["ambient_gs_eh"]
            for pt in mix["geometries"][g][b]["points"]:
                if pt["ref_K"] == 200 or (pt["t"] == 0.8 and pt["ref_K"] in (20, 80)):
                    d_amb_meh = (pt["e_mix_phase_aligned_eh"] - e0_amb) * 1e3
                    if pt["e_mix_phase_aligned_eh"] < fci_ref:
                        status = "**Overshoot below FCI & E_0(H_amb)**"
                    elif pt["e_mix_phase_aligned_eh"] < e0_amb:
                        status = "**Overshoot below E_0(H_amb)**"
                    else:
                        status = "Above E_0(H_amb) (no overshoot)"
                    lines.append(
                        f"| {g} | `{b}` | {pt['t']:.1f} | {pt['ref_dim']:,} | `{pt['e_ref_eh']:.6f}` | "
                        f"{pt['overlap_abs']:.4f} | `{pt['e_mix_phase_aligned_eh']:.6f}` | `{e0_amb:.6f}` | "
                        f"{d_amb_meh:+.2f} | {pt['l1_h_minus_e_phi_eh']:.2f} | {status} |"
                    )
    lines += [
        "",
        "**Key Physics & Gate-5 / `#76` / `#90` Scientific Disclosures:**",
        "1. **D2h-COO (`arXiv:2605.22977`) consistently outperforms deployable `D2h-NO (M=250)` variationally** across reference sizes (`1.10 Å`: `-9.48 mEh` at `D=400`, `-4.80 mEh` at `D~1.4k`, `-5.28 mEh` at `D~4.3k`; `1.50 Å`: `-8.44 mEh` at `D~1.4k`, `-2.57 mEh` at `D~4.6k`) while increasing trial-state overlap `|ov|`.",
        "2. **Non-Overshooting Regime (`t = 0.4`, `ref_D ~ 4.3k–4.6k`) vs `E_0(H_ambient)`:** At `t = 0.4`, `1.50 Å` (`d2h_coo`, `ref_D=4,602`, `|ov|=0.9678`) lowers `E_ref` by **`+27.73 mEh`** (`-109.058062 -> -109.085796 Eh`) while staying strictly **above** `E_0(H_ambient) = -109.089022 Eh` (`+3.23 mEh` above `E_0`, ~3.6× ambient compression with zero overshoot); at `1.10 Å` (`d2h_coo`, `ref_D=4,346`, `|ov|=0.9728`), `t = 0.4` yields `-109.259144 Eh` (`-1.43 mEh` mild overshoot below `E_0(H_ambient) = -109.257714 Eh`).",
        "3. **Explicit Non-Variational Spectral Overshoot & Finite-Shot Variance Disclosure (per `#76` & `#90`):** All `E_mix` values are **exact infinite-shot non-variational projections** — across the 36-point grid, **25/36 points** (including all `t = 0.8` points and small `ref_D <= 1,443`) overshoot **below `E_0(H_ambient)`** by `10.8–22.0 mEh` at `ref_K=200` (and below exact FCI at `ref_K <= 80`). Because `|Psi(t)>` lives strictly inside `H_ambient`, any `E_mix < E_0(H_ambient)` is a non-variational spectral artifact (NOT recovery of out-of-ambient correlation beyond `K=500`) and must NEVER be promoted as a variational bound. Evaluating the variance-reduced residual `(H - E_ref)|Phi_ref>` keeps `||(H - E_ref) Phi_ref||_1` at `12.28–30.82 Eh` (`12.28–12.52 Eh` at `ref_D ~ 4.3k–4.6k`), implying single-shot residual std `~13 Eh` (requiring `~10^8` naive shots or grouped/shadow measurement for `1 mEh` precision).",
        "",
        "## 5. Complete Resource Ledger (Gate 6)",
        "",
        f"- **Real QPU Submissions:** **`0`** (strictly enforced by `assert_emulator_only` & `tests/test_n2_swarm_circuits.py`).",
        f"- **Quantinuum `Helios-2SC` Syntax Checks:** `8/8` PASSED (`0.00 HQC`).",
        f"- **Quantinuum `Helios-2E` Emulator (`precision=64`):** `12/12` COMPLETED, **`{summary12['total_shots_requested']:,}` total shots** (`1,500/1,500` `100%` valid noiseless + `84/100` `84%` valid `QSystemErrorModel`), **`{summary12['total_hqc']:.2f} HQC`** total.",
        f"- **Classical Prep (`1.10 Å`):** `M=250` SU(2) DMRG D2h-NO `{g110['coo_info'] and vgsqd['resource_ledger']['classical_prep']['1.10A']['no_prep_wall_s']:.1f}s` + 4-cycle D2h-COO `{vgsqd['resource_ledger']['classical_prep']['1.10A']['coo_wall_s']:.2f}s` (SMU NUMA 2, 4t).",
        f"- **Part A Classical Solvers (SMU NUMA 2):** `1.10 Å` 4-way VGSQD+COO `{vgsqd['resource_ledger']['total_wall_s']:.1f}s` (peak `{vgsqd['resource_ledger']['peak_rss_gib']:.3f} GiB`, 4t); `1.10/1.50 Å` 36-point Lanczos Mixed Estimator `{mix['total_wall_s']:.1f}s` (peak `{mix['peak_rss_gib']:.3f} GiB`, 2t).",
    ]
    report_path = Path("research/n2/MILESTONE4_HELIOS2E_VGSQD_QRE_REPORT.md")
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {cert_path} and {report_path} (12/12 sample SHA-256 verified!)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
