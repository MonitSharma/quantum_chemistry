"""Build a machine-derived N2 orbital-ordering-tournament report."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def rows(root: Path) -> list[dict]:
    output = []
    for path in sorted(root.glob("**/result.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        stages = data.get("forward_stages", [])
        latest = stages[-1] if stages else {}
        stage_resources = [
            {
                "bond_dimension": stage.get("requested_bond_dimension"),
                "peak_rss_bytes": stage.get("peak_rss_bytes"),
                "peak_scratch_bytes": stage.get("peak_scratch_bytes"),
                "cpu_time_s": stage.get("cpu_time_s"),
                "wall_time_s": stage.get("wall_time_s"),
            }
            for stage in stages
        ]
        output.append(
            {
                "geometry_angstrom": float(data["instance"].split("_")[-1]),
                "ordering": data.get("ordering_method"),
                "seed": data.get("seed"),
                "fcidump_sha256": data.get("fcidump_sha256"),
                "completed_bond_dimensions": data.get("completed_bond_dimensions", []),
                "latest_energy_eh": data.get("latest_variational_energy"),
                "latest_bond_dimension": latest.get("requested_bond_dimension"),
                "discarded_weight": latest.get("discarded_weight"),
                "optimization_converged": data.get("converged", False),
                "peak_rss_bytes": data.get("peak_rss_bytes"),
                "peak_scratch_bytes": data.get("peak_scratch_bytes"),
                "wall_time_s": data.get("wall_time_s"),
                "cpu_time_s": data.get("cpu_time_s"),
                "stage_resources": stage_resources,
                "status": data.get("status"),
                "result_path": str(path),
            }
        )
    return output


def render(records: list[dict]) -> str:
    lines = [
        "# N₂ orbital-ordering tournament",
        "",
        "This table compares orbital orderings on the same live orbital basis; it is not a full orbital-representation comparison.",
        "",
        "| R (Å) | Ordering | Completed M | Energy (Ha) | Discarded weight | Peak RSS (GiB) | Wall time (h) | Status |",
        "|---:|---|---|---:|---:|---:|---:|---|",
    ]
    for row in records:
        rss = "n/a" if row["peak_rss_bytes"] is None else f"{row['peak_rss_bytes'] / 2**30:.2f}"
        wall = "n/a" if row["wall_time_s"] is None else f"{row['wall_time_s'] / 3600:.2f}"
        energy = "n/a" if row["latest_energy_eh"] is None else f"{row['latest_energy_eh']:.12f}"
        discarded = "n/a" if row["discarded_weight"] is None else f"{row['discarded_weight']:.3e}"
        lines.append(f"| {row['geometry_angstrom']:.2f} | {row['ordering']} | {row['completed_bond_dimensions']} | {energy} | {discarded} | {rss} | {wall} | {row['status']} |")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    records = rows(args.input)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "TOURNAMENT_SUMMARY.json").write_text(json.dumps({"schema_version": 1, "records": records}, indent=2) + "\n", encoding="utf-8")
    (args.output / "TOURNAMENT_SUMMARY.md").write_text(render(records), encoding="utf-8")
    print(f"wrote {len(records)} tournament records")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
