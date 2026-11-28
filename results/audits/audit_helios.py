"""Gates 6, 7 & 8 Auditor: Zero-QPU compliance, Resource Ledger, Oracle/Control separation & Helios-2E MPS chi-convergence.

Subcommands:
  1. `config`:     Audit Nexus backend config / job receipt JSONs for ZERO real QPU submissions,
                   allowed Helios-2E / Helios-2SC devices, explicit simulator, noise model, and chi provenance.
  2. `chi-ladder`: Audit MPS bond-dimension `chi` convergence ladder and noiseless exact `ffsim` cross-check.
  3. `ledger`:     Audit full resource ledger (wall time, cores, RSS, shots, Helios-2E HQCs, classical prep cost)
                   and Gate 7 oracle vs deployable separation + matched controls.

Pure stdlib/NumPy (no live Nexus API calls required to audit saved receipts).
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

FORBIDDEN_QPU_PATTERNS = (
    re.compile(r"^Helios-\d+$", re.IGNORECASE),
    re.compile(r"^H\d+-\d+$", re.IGNORECASE),
)
ALLOWED_QUANTUM_TARGETS = {
    "Helios-2E",
    "Helios-2SC",
    "ffsim",
    "ffsim-exact",
    "statevector",
    "local-mps",
    "aer",
}
REQUIRED_CLASSICAL_PREP_FIELDS = ("orbital_gen_s", "circuit_training_s", "dmrg_warmup_s")
REQUIRED_RESOURCE_FIELDS = ("wall_s", "cores", "peak_rss_gib", "shots", "helios_2e_hqc")


def is_forbidden_real_qpu(device_name: str, config: dict[str, Any] | None = None) -> tuple[bool, str | None]:
    """Return (is_forbidden, reason) implementing strict ZERO real QPU enforcement."""
    name = (device_name or "").strip()
    if not name:
        return True, "Missing device_name/system_name"
    for pat in FORBIDDEN_QPU_PATTERNS:
        if pat.match(name):
            return True, f"Forbidden real QPU device '{name}'"

    cfg = config or {}
    cfg_type = str(cfg.get("type", ""))
    if cfg_type == "HeliosConfig":
        if not name.endswith("SC") and cfg.get("emulator_config") is None and not name.endswith("E"):
            return True, f"HeliosConfig targeting '{name}' without emulator_config targets real QPU"
    if cfg_type == "QuantinuumConfig":
        if not (name.endswith("SC") or name.endswith("E") or name.endswith("Emulator") or name.endswith("E-lite")):
            return True, f"QuantinuumConfig targeting '{name}' targets real QPU"
    return False, None


def audit_helios_config(receipt_or_list: dict[str, Any] | list[dict[str, Any]]) -> dict[str, Any]:
    """Audit one or more Nexus / Helios-2E config or job receipt records."""
    items = receipt_or_list if isinstance(receipt_or_list, list) else [receipt_or_list]
    if not items:
        return {
            "schema_version": 1,
            "gate": "gate_8_helios_config",
            "status": "FAIL",
            "checks": {"nonempty_receipts": False},
            "defects": ["Empty Helios receipt list"],
        }

    defects: list[str] = []
    checks: dict[str, bool] = {
        "zero_real_qpu_submissions": True,
        "allowed_targets_only": True,
        "simulator_provenance_recorded": True,
        "noise_model_provenance_recorded": True,
        "mps_chi_or_truncation_recorded": True,
    }
    summaries: list[dict[str, Any]] = []

    for idx, item in enumerate(items):
        cfg = item.get("backend_config", item)
        device = str(
            cfg.get("device_name")
            or cfg.get("system_name")
            or item.get("device_name")
            or item.get("target")
            or ""
        ).strip()
        forb, reason = is_forbidden_real_qpu(device, cfg)
        if forb:
            checks["zero_real_qpu_submissions"] = False
            defects.append(f"Item {idx}: HARD FAIL - {reason}")

        if device not in ALLOWED_QUANTUM_TARGETS:
            checks["allowed_targets_only"] = False
            defects.append(
                f"Item {idx}: target '{device}' is not in campaign-allowed set {sorted(ALLOWED_QUANTUM_TARGETS)}"
            )

        # Syntax checker does not simulate quantum states or noise
        is_syntax_checker = device.endswith("SC")
        # Extract simulator, noise, chi across QuantinuumConfig / HeliosConfig / SelenePlusConfig schemas
        emu = cfg.get("emulator_config") if isinstance(cfg.get("emulator_config"), dict) else None
        sim_obj = emu.get("simulator") if emu else cfg.get("simulator")
        err_obj = emu.get("error_model") if emu else cfg.get("error_model")
        noisy_flag = cfg.get("noisy_simulation")
        error_params = cfg.get("error_params")
        compiler_opts = cfg.get("compiler_options")

        sim_name: str | None = None
        chi: Any = None
        trunc_fid: Any = None
        precision: Any = None

        if isinstance(sim_obj, dict):
            sim_name = sim_obj.get("type") or sim_obj.get("name")
            chi = sim_obj.get("chi")
            trunc_fid = sim_obj.get("truncation_fidelity")
            precision = sim_obj.get("precision")
        elif isinstance(sim_obj, str):
            sim_name = sim_obj
            chi = cfg.get("chi") or item.get("chi") or (
                compiler_opts.get("chi") if isinstance(compiler_opts, dict) else None
            )
            trunc_fid = cfg.get("truncation_fidelity") or item.get("truncation_fidelity")
            precision = cfg.get("precision") or item.get("precision")

        if not is_syntax_checker:
            # Verify multi-batch QIR shot-recovery integrity when both requested & parsed shots are reported
            req_shots = item.get("requested_shots", item.get("shots"))
            parsed_shots = item.get("parsed_shots")
            if req_shots is not None and parsed_shots is not None:
                if int(parsed_shots) != int(req_shots):
                    checks["qir_shot_recovery_complete"] = False
                    defects.append(
                        f"Item {idx} ({device}): QIR shot recovery mismatch parsed_shots={parsed_shots} != "
                        f"requested_shots={req_shots} (possible multi-chunk TSV drop or duplicate-prefix bug)"
                    )
                else:
                    checks.setdefault("qir_shot_recovery_complete", True)

            if not sim_name:
                checks["simulator_provenance_recorded"] = False
                defects.append(f"Item {idx} ({device}): missing simulator specification")

            noise_recorded = (err_obj is not None) or (noisy_flag is not None)
            if not noise_recorded:
                checks["noise_model_provenance_recorded"] = False
                defects.append(
                    f"Item {idx} ({device}): missing noise provenance (error_model or noisy_simulation)"
                )
            elif noisy_flag is True and error_params is None and err_obj is None and "noise_model_provenance" not in item:
                # Allow default device noise only if explicitly labelled
                if not item.get("default_device_noise_acknowledged", False):
                    checks["noise_model_provenance_recorded"] = False
                    defects.append(
                        f"Item {idx} ({device}): noisy_simulation=True without explicit error_params or "
                        "default_device_noise_acknowledged=True"
                    )

            is_mps = bool(sim_name and ("mps" in sim_name.lower() or "matrix" in sim_name.lower()))
            if device == "Helios-2E" or is_mps:
                if chi is None and trunc_fid is None:
                    checks["mps_chi_or_truncation_recorded"] = False
                    defects.append(
                        f"Item {idx} ({device}): MPS/Helios-2E run missing explicit bond dimension `chi` "
                        "or `truncation_fidelity`"
                    )
                if chi is not None and trunc_fid is not None:
                    checks["mps_chi_or_truncation_recorded"] = False
                    defects.append(
                        f"Item {idx} ({device}): invalid MPS config specifying both chi and truncation_fidelity"
                    )

        summaries.append(
            {
                "index": idx,
                "device": device,
                "config_type": cfg.get("type"),
                "simulator": sim_name,
                "chi": chi,
                "truncation_fidelity": trunc_fid,
                "precision": precision,
                "noisy_simulation": noisy_flag,
                "error_model": err_obj,
                "shots": item.get("shots"),
                "hqc": item.get("hqc", item.get("actual_hqc")),
            }
        )

    passed = all(checks.values())
    return {
        "schema_version": 1,
        "gate": "gate_8_helios_config",
        "tool": "results/audits/audit_helios.py",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PASS" if passed else "FAIL",
        "items_audited": len(items),
        "summaries": summaries,
        "checks": checks,
        "defects": defects,
    }


def audit_chi_ladder(
    ladder_data: dict[str, Any],
    *,
    energy_tol_eh: float = 1e-4,
    tvd_tol: float = 0.05,
    ffsim_energy_tol_eh: float = 1e-3,
    ffsim_z_max: float = 3.5,
) -> dict[str, Any]:
    """Audit MPS chi-convergence ladder and optional noiseless ffsim exact cross-check."""
    defects: list[str] = []
    checks: dict[str, bool] = {}

    raw_points = ladder_data.get("points", [])
    if not isinstance(raw_points, list) or len(raw_points) < 2:
        return {
            "schema_version": 1,
            "gate": "gate_8_chi_convergence",
            "status": "FAIL",
            "checks": {"at_least_two_chi_points": False},
            "defects": ["chi-ladder requires at least 2 distinct increasing chi values"],
        }

    # Validate each point has positive integer chi and sort ascending
    points = sorted(raw_points, key=lambda p: int(p["chi"]))
    chis = [int(p["chi"]) for p in points]
    checks["strictly_increasing_chi"] = len(set(chis)) == len(chis) and all(c > 0 for c in chis)
    if not checks["strictly_increasing_chi"]:
        defects.append(f"Duplicate or non-positive chi values in ladder: {chis}")

    # Check consecutive deltas at the top of the ladder
    p_prev, p_top = points[-2], points[-1]
    e_delta = None
    if "energy_eh" in p_prev and "energy_eh" in p_top and p_prev["energy_eh"] is not None and p_top["energy_eh"] is not None:
        e_delta = abs(float(p_top["energy_eh"]) - float(p_prev["energy_eh"]))
        checks["chi_energy_converged"] = e_delta <= energy_tol_eh
        if not checks["chi_energy_converged"]:
            defects.append(
                f"MPS chi ladder not converged in energy: |E(chi={p_top['chi']}) - E(chi={p_prev['chi']})| = "
                f"{e_delta:.3e} Eh > {energy_tol_eh:.1e} Eh"
            )

    tvd_top = p_top.get("tvd_vs_exact")
    tvd_prev = p_prev.get("tvd_vs_exact")
    tvd_delta = None
    if tvd_top is not None:
        checks["tvd_within_tol"] = float(tvd_top) <= tvd_tol
        if not checks["tvd_within_tol"]:
            defects.append(f"Top chi={p_top['chi']} TVD vs exact = {float(tvd_top):.4f} > {tvd_tol:.4f}")
        if tvd_prev is not None:
            tvd_delta = abs(float(tvd_top) - float(tvd_prev))
            checks["tvd_stabilized"] = tvd_delta <= tvd_tol
            if not checks["tvd_stabilized"]:
                defects.append(f"TVD still changing rapidly across top chi step: delta={tvd_delta:.4f}")

    if "chi_energy_converged" not in checks and "tvd_within_tol" not in checks:
        # Also allow marginal/z-score convergence metrics (e.g., max_marginal_err, rms_z_score)
        if p_top.get("rms_z_score") is not None or p_top.get("max_marginal_err") is not None:
            if p_top.get("rms_z_score") is not None:
                checks["rms_z_within_tol"] = float(p_top["rms_z_score"]) <= ffsim_z_max
                if not checks["rms_z_within_tol"]:
                    defects.append(
                        f"Top chi={p_top['chi']} rms_z_score={float(p_top['rms_z_score']):.3f} > {ffsim_z_max}"
                    )
        else:
            checks["convergence_metric_present"] = False
            defects.append("chi-ladder points must report energy_eh, tvd_vs_exact, or marginal/z-score metrics")

    # Track Lean-MPS particle-number leakage rate if reported
    top_retention = p_top.get("sector_retention_rate")
    if top_retention is not None:
        checks["sector_retention_reported"] = True
        if not (0.0 <= float(top_retention) <= 1.0):
            checks["sector_retention_valid"] = False
            defects.append(f"Invalid sector_retention_rate={top_retention} outside [0, 1]")

    # Optional noiseless exact ffsim cross-check
    ffsim_ref = ladder_data.get("ffsim_exact")
    noisy = bool(ladder_data.get("noisy_simulation", False))
    ffsim_diag: dict[str, Any] | None = None
    if ffsim_ref is not None:
        ffsim_diag = {"ffsim_energy_eh": ffsim_ref.get("energy_eh"), "noisy_simulation": noisy}
        if not noisy and ffsim_ref.get("energy_eh") is not None and p_top.get("energy_eh") is not None:
            diff = abs(float(p_top["energy_eh"]) - float(ffsim_ref["energy_eh"]))
            ffsim_diag["abs_energy_diff_eh"] = diff
            sigma = p_top.get("energy_stderr_eh")
            if sigma is not None and float(sigma) > 0:
                z = diff / float(sigma)
                ffsim_diag["z_score"] = z
                checks["ffsim_noiseless_crosscheck"] = (diff <= ffsim_energy_tol_eh) or (z <= ffsim_z_max)
            else:
                checks["ffsim_noiseless_crosscheck"] = diff <= ffsim_energy_tol_eh
            if not checks["ffsim_noiseless_crosscheck"]:
                defects.append(
                    f"Noiseless Helios-2E vs exact ffsim mismatch at chi={p_top['chi']}: "
                    f"|Delta E|={diff:.3e} Eh (tol={ffsim_energy_tol_eh:.1e})"
                )
    elif not noisy and ladder_data.get("require_ffsim_crosscheck", False):
        checks["ffsim_noiseless_crosscheck"] = False
        defects.append("Noiseless 2Fe-2S calibration requires exact ffsim cross-check (ffsim_exact missing)")

    passed = all(checks.values()) and len(checks) > 0
    return {
        "schema_version": 1,
        "gate": "gate_8_chi_convergence",
        "tool": "results/audits/audit_helios.py",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PASS" if passed else "FAIL",
        "chis": chis,
        "top_chi_energy_delta_eh": e_delta,
        "top_chi_tvd_vs_exact": tvd_top,
        "top_chi_tvd_delta": tvd_delta,
        "ffsim_crosscheck": ffsim_diag,
        "tolerances": {
            "energy_tol_eh": energy_tol_eh,
            "tvd_tol": tvd_tol,
            "ffsim_energy_tol_eh": ffsim_energy_tol_eh,
            "ffsim_z_max": ffsim_z_max,
        },
        "checks": checks,
        "defects": defects,
    }


def _is_nonneg_finite(v: Any) -> bool:
    if isinstance(v, bool) or v is None:
        return False
    try:
        x = float(v)
    except (TypeError, ValueError):
        return False
    return math.isfinite(x) and x >= 0.0


def audit_resource_and_control_ledger(ledger: dict[str, Any]) -> dict[str, Any]:
    """Audit Gate 6 (full resource ledger + zero QPU) and Gate 7 (oracle separation + matched controls)."""
    defects: list[str] = []
    checks: dict[str, bool] = {}

    # Gate 6: Core resource fields
    missing_res = [k for k in REQUIRED_RESOURCE_FIELDS if not _is_nonneg_finite(ledger.get(k))]
    checks["core_resources_complete"] = len(missing_res) == 0
    if missing_res:
        defects.append(f"Gate 6: missing or invalid resource fields: {missing_res}")

    # Gate 6: Honest classical prep cost
    prep = ledger.get("classical_prep")
    if not isinstance(prep, dict):
        checks["classical_prep_complete"] = False
        defects.append("Gate 6: missing classical_prep dictionary (orbital_gen_s, circuit_training_s, dmrg_warmup_s)")
    else:
        missing_prep = [k for k in REQUIRED_CLASSICAL_PREP_FIELDS if not _is_nonneg_finite(prep.get(k))]
        checks["classical_prep_complete"] = len(missing_prep) == 0
        if missing_prep:
            defects.append(f"Gate 6: missing or invalid classical_prep fields: {missing_prep}")

    # Gate 6: Zero real QPU submissions
    real_qpu = ledger.get("real_qpu_submissions")
    backends = ledger.get("backends_used", [])
    bad_backends = []
    for b in backends:
        forb, reason = is_forbidden_real_qpu(str(b))
        if forb:
            bad_backends.append(f"{b} ({reason})")
    checks["zero_real_qpu_submissions"] = (real_qpu == 0) and (len(bad_backends) == 0)
    if real_qpu != 0:
        defects.append(f"Gate 6: HARD FAIL - real_qpu_submissions={real_qpu} (must be 0)")
    if bad_backends:
        defects.append(f"Gate 6: HARD FAIL - forbidden QPU backends used: {bad_backends}")

    # Gate 7: Oracle vs Deployable separation
    lane = ledger.get("lane")
    valid_lanes = {"deployable", "oracle", "classical-calibration", "emulator-calibration"}
    checks["lane_declared"] = lane in valid_lanes
    if not checks["lane_declared"]:
        defects.append(f"Gate 7: lane='{lane}' not in {sorted(valid_lanes)}")

    oracle_used = ledger.get("oracle_used")
    oracle_inputs = ledger.get("oracle_inputs", [])
    if lane == "deployable":
        zero_leakage = (oracle_used is False) and (isinstance(oracle_inputs, list) and len(oracle_inputs) == 0)
        checks["zero_oracle_leakage"] = zero_leakage
        if not zero_leakage:
            defects.append(
                f"Gate 7: deployable lane has oracle leakage (oracle_used={oracle_used}, oracle_inputs={oracle_inputs})"
            )
    else:
        checks["zero_oracle_leakage"] = True

    # Gate 7: Matched controls (required whenever claim compares hybrid vs classical)
    mc = ledger.get("matched_control")
    if mc is not None:
        if not isinstance(mc, dict):
            checks["matched_control_valid"] = False
            defects.append("Gate 7: matched_control must be a JSON object")
        else:
            eq_pp = mc.get("equal_post_processing") is True
            eq_prep = mc.get("classical_prep_included_in_comparison") is True
            dim_a = mc.get("candidate_spin_completed_dim")
            dim_b = mc.get("control_spin_completed_dim")
            dim_ok = (
                (mc.get("equal_spin_completed_dim") is True)
                or (dim_a is not None and dim_b is not None and int(dim_a) == int(dim_b))
                or (mc.get("pareto_dimension_reported") is True and dim_a is not None and dim_b is not None)
            )
            checks["matched_control_equal_postprocessing"] = eq_pp
            checks["matched_control_dimension_matched"] = dim_ok
            checks["matched_control_prep_accounted"] = eq_prep
            if not eq_pp:
                defects.append("Gate 7: matched control lacks equal_post_processing=True")
            if not dim_ok:
                defects.append(
                    f"Gate 7: matched control spin-completed dimensions unmatched "
                    f"(candidate={dim_a}, control={dim_b})"
                )
            if not eq_prep:
                defects.append("Gate 7: matched control does not include classical prep cost in comparison")

    passed = all(checks.values()) and len(checks) > 0
    return {
        "schema_version": 1,
        "gates": ["gate_6_resource_ledger", "gate_7_oracle_and_controls"],
        "tool": "results/audits/audit_helios.py",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PASS" if passed else "FAIL",
        "lane": lane,
        "checks": checks,
        "defects": defects,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    pc = sub.add_parser("config")
    pc.add_argument("receipt", type=Path, help="JSON file with backend config or list of receipts")
    pc.add_argument("--output", type=Path, default=None)

    pl = sub.add_parser("chi-ladder")
    pl.add_argument("ladder", type=Path, help="JSON file with chi-ladder points and optional ffsim_exact")
    pl.add_argument("--energy-tol", type=float, default=1e-4)
    pl.add_argument("--tvd-tol", type=float, default=0.05)
    pl.add_argument("--ffsim-energy-tol", type=float, default=1e-3)
    pl.add_argument("--output", type=Path, default=None)

    pr = sub.add_parser("ledger")
    pr.add_argument("ledger_file", type=Path, help="JSON file with resource ledger and control metadata")
    pr.add_argument("--output", type=Path, default=None)

    args = ap.parse_args(argv)
    if args.cmd == "config":
        data = json.loads(args.receipt.read_text(encoding="utf-8"))
        report = audit_helios_config(data)
    elif args.cmd == "chi-ladder":
        data = json.loads(args.ladder.read_text(encoding="utf-8"))
        report = audit_chi_ladder(
            data,
            energy_tol_eh=args.energy_tol,
            tvd_tol=args.tvd_tol,
            ffsim_energy_tol_eh=args.ffsim_energy_tol,
        )
    else:
        data = json.loads(args.ledger_file.read_text(encoding="utf-8"))
        report = audit_resource_and_control_ledger(data)

    text = json.dumps(report, indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
