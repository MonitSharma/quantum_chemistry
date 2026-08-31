"""Aggregate already-completed B7 control result JSONs; never launches work."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


REQUIRED = ("final_energy_Eh", "final_residual_norm", "returned_basis_size", "basis_hash_ordered", "rank_counts", "rank_3_plus_count", "mixed_spin_count", "wall_time_s", "source_proposal_hash")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("results", nargs="+", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = []
    for path in args.results:
        payload = json.loads(path.read_text(encoding="utf-8"))
        missing = [key for key in REQUIRED if key not in payload]
        if missing:
            raise SystemExit(f"REFUSED: {path} missing metrics {missing}")
        rows.append({"path": str(path), **{key: payload[key] for key in REQUIRED}, "control": payload.get("control"), "seed": payload.get("seed"), "overlap_against_c0_g128": payload.get("overlap_against_c0_g128"), "provider_calls": payload.get("provider_calls", 0), "emulator_hqc": payload.get("emulator_hqc", 0), "physical_hqc": payload.get("physical_hqc", 0)})
    if any(int(row[key]) != 0 for row in rows for key in ("provider_calls", "emulator_hqc", "physical_hqc")):
        raise SystemExit("REFUSED: resource ledger is nonzero")
    output = {"schema_version": 1, "status": "B7_CONTROL_RESULTS_AGGREGATED", "count": len(rows), "results": rows}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
