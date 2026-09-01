"""Rank N2 result records by their gap to the QAT HCI references."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def load_refs(path: Path) -> dict[str, float]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {key: float(value["HCI_energy"]) for key, value in payload["geometries"].items()
            if value.get("availability_status") == "available" and value.get("HCI_energy") is not None}


def records(root: Path, refs: dict[str, float]) -> list[dict]:
    rows = []
    for result_path in sorted(root.glob("**/result.json")):
        data = json.loads(result_path.read_text(encoding="utf-8"))
        geometry = f"{float(data['instance'].split('_')[-1]):.2f}A"
        energy = data.get("final_variational_energy")
        source = "final_variational_energy"
        if energy is None:
            energy = data.get("latest_variational_energy")
            source = "latest_variational_energy (provisional)"
        if energy is None or geometry not in refs:
            continue
        rows.append({
            "geometry": geometry,
            "ordering": data.get("ordering_method"),
            "energy_eh": float(energy),
            "hci_energy_eh": refs[geometry],
            "gap_to_hci_mha": (float(energy) - refs[geometry]) * 1000.0,
            "energy_source": source,
            "status": data.get("status"),
            "result_path": str(result_path),
        })
    return sorted(rows, key=lambda row: (row["gap_to_hci_mha"], row["geometry"], row["ordering"] or ""))


def render(rows: list[dict]) -> str:
    lines = [
        "# N₂ gap-to-HCI ranking", "",
        "Negative gaps are lower than HCI. Partial/latest energies are provisional and are not certification claims.", "",
        "| Rank | R (Å) | Ordering | Energy (Ha) | HCI (Ha) | Gap (mHa) | Source | Status |",
        "|---:|---:|---|---:|---:|---:|---|---|",
    ]
    for index, row in enumerate(rows, 1):
        lines.append(f"| {index} | {row['geometry'][:-1]} | {row['ordering']} | {row['energy_eh']:.12f} | {row['hci_energy_eh']:.12f} | {row['gap_to_hci_mha']:+.6f} | {row['energy_source']} | {row['status']} |")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--references", type=Path, default=Path("benchmarks/reference_results/N2_QAT_REFERENCE.json"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = records(args.results, load_refs(args.references))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(render(rows), encoding="utf-8")
    args.output.with_suffix(".json").write_text(json.dumps({"schema_version": 1, "rows": rows}, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(rows)} N2 gap-ranking rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
