#!/usr/bin/env python3
"""Hard validator for local-only Phase B.2 artifacts."""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "qat_phase_b2_2fe2s"


def load(relative: str):
    path = OUT / relative
    if not path.is_file() or path.stat().st_size == 0:
        raise ValueError(f"missing or empty artifact: {relative}")
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    errors: list[str] = []
    try:
        protocol = load("protocol/production_sci_protocol.json")
        if protocol.get("primary_cartesian_padding") is not False:
            errors.append("primary Cartesian padding is not disabled")
        if protocol.get("hardware", {}).get("submission_permitted") is not False:
            errors.append("submission_permitted is not false")
    except Exception as exc:
        errors.append(str(exc))
    try:
        account = load("resource_accounting/resource_accounting.json")
        for key in ("new_real_hqc_spent", "new_emulator_hqc_spent", "new_physical_jobs_submitted", "new_emulator_jobs_submitted", "provider_calls", "costing_calls"):
            if account.get(key) != 0:
                errors.append(f"{key} is not zero")
        if account.get("submission_permitted") is not False:
            errors.append("resource ledger allows submission")
    except Exception as exc:
        errors.append(str(exc))
    for relative in ("seeds/quantum/seed_manifest.json", "seeds/classical/seed_manifest.json", "seeds/random/random_seed_manifest.json", "seeds/random/excitation_matched_seed_manifest.json"):
        try:
            payload = load(relative)
            rows = payload.get("rows", payload.get("replicates", []))
            for row in rows:
                if row.get("status", "ok") == "ok":
                    dets = row.get("joint_determinants", [])
                    if row.get("initial_space_size") != len(dets) + 1:
                        errors.append(f"seed cardinality mismatch in {relative}")
                    if row.get("cartesian_padding_used") is not False:
                        errors.append(f"Cartesian padding in {relative}")
        except Exception as exc:
            errors.append(str(exc))
    try:
        validation = load("solver_validation/solver_validation.json")
        if validation.get("status") != "PASS":
            errors.append("solver validation did not pass")
        if validation.get("nested_space_monotonicity") != "PASS":
            errors.append("nested-space monotonicity did not pass")
        if float(validation.get("matrix_free_matvec_max_abs_error", 1.0)) > 1e-10:
            errors.append("matrix-free matvec error exceeds tolerance")
    except Exception as exc:
        errors.append(str(exc))
    try:
        with (OUT / "production_classical/convergence.csv").open(newline="", encoding="utf-8") as handle:
            production = list(csv.DictReader(handle))
        if not production:
            errors.append("production curve is empty")
        if any(row.get("cartesian_padding_used") != "False" for row in production):
            errors.append("production curve declares Cartesian padding")
        if any(float(row["energy_Eh"]) < -116.7 for row in production):
            errors.append("unexpected energy below certified comparison target")
    except Exception as exc:
        errors.append(str(exc))
    try:
        crossings = load("target_crossings/target_crossings.json")["rows"]
        if any(x.get("K_to_target") is not None for x in crossings):
            # A crossing is not impossible, but it must be accompanied by a
            # variational row and is not allowed to be an extrapolation.
            with (OUT / "trajectories/seed_trajectories.csv").open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            observed = {(x["method"], x["replicate"], x["checkpoint"]) for x in rows}
            for item in crossings:
                if item.get("K_to_target") is not None and (item["method"], item["replicate"], str(item["K_to_target"])) not in observed:
                    errors.append("target crossing lacks an observed variational row")
    except Exception as exc:
        errors.append(str(exc))
    figures = list((OUT / "figures").glob("*.png"))
    if len(figures) < 10 or any(path.stat().st_size == 0 for path in figures):
        errors.append(f"expected ten nonempty figures, found {len(figures)}")
    result = {
        "schema_version": 1, "status": "PASS" if not errors else "FAIL", "errors": errors,
        "new_real_hqc_spent": 0, "new_emulator_hqc_spent": 0,
        "new_physical_jobs_submitted": 0, "new_provider_calls": 0,
        "submission_permitted": False,
    }
    output = OUT / "validation/validate_qat_phase_b2.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
