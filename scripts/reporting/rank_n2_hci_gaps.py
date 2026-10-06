"""Rank N2 result records by their gap to the QAT HCI references."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def load_refs(path: Path) -> dict[str, float]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {key: float(value["HCI_energy"]) for key, value in payload["geometries"].items()
            if value.get("availability_status") == "available" and value.get("HCI_energy") is not None}


def replay_report_for(result_path: Path, data: dict) -> Path | None:
    candidates = [result_path.parent / "retained_checkpoint_replay" / "REPLAY_REPORT.json"]
    recorded = data.get("analysis_files", {}).get("retained_checkpoint_replay")
    if recorded:
        candidates.append(Path(recorded))
    return next((path for path in candidates if path.is_file()), None)


def records(root: Path, refs: dict[str, float]) -> tuple[list[dict], list[dict]]:
    rows = []
    pending = []
    for result_path in sorted(root.glob("**/result.json")):
        data = json.loads(result_path.read_text(encoding="utf-8"))
        geometry = f"{float(data['instance'].split('_')[-1]):.2f}A"
        if geometry not in refs:
            continue
        replay_path = replay_report_for(result_path, data)
        replay = json.loads(replay_path.read_text(encoding="utf-8")) if replay_path else None
        energy = replay.get("replayed_checkpoint_energy") if replay else None
        if energy is None or replay.get("energy_match") is not True:
            pending.append({"geometry": geometry, "ordering": data.get("ordering_method"), "result_path": str(result_path), "replay_report": str(replay_path) if replay_path else None, "reason": "replay missing or energy_match is not true"})
            continue
        rows.append({
            "geometry": geometry,
            "ordering": data.get("ordering_method"),
            "energy_eh": float(energy),
            "hci_energy_eh": refs[geometry],
            "gap_to_hci_mha": (float(energy) - refs[geometry]) * 1000.0,
            "energy_source": "replayed_checkpoint_energy",
            "status": data.get("status"),
            "result_path": str(result_path),
        })
    return sorted(rows, key=lambda row: (row["gap_to_hci_mha"], row["geometry"], row["ordering"] or "")), pending


def render(rows: list[dict]) -> str:
    lines = [
        "# N₂ gap-to-HCI ranking", "",
        "Negative gaps are lower than HCI. Only checkpoint-replayed energies passing the replay gate are ranked.", "",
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
    rows, pending = records(args.results, load_refs(args.references))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(render(rows), encoding="utf-8")
    args.output.with_suffix(".json").write_text(json.dumps({"schema_version": 2, "rows": rows, "pending": pending}, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(rows)} N2 gap-ranking rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
