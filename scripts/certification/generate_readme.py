"""Generate the README headline-results table from canonical project state."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / "results/project_state/CANONICAL_STATUS.json"
README = ROOT / "README.md"
BEGIN = "<!-- GENERATED:HEADLINE_RESULTS:BEGIN -->"
END = "<!-- GENERATED:HEADLINE_RESULTS:END -->"

LABELS = {"2fe2s": "2Fe-2S", "n2": "N2 3.00 A", "4fe4s": "4Fe-4S"}


def energy(record: dict) -> float | None:
    value = record.get("energy_eh")
    return None if value is None else float(value)


def result_record(item: dict) -> dict:
    certified = item["our_best_certified"]
    return certified if energy(certified) is not None else item["our_best_exploratory"]


def format_energy(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.12f}"


def certification(record: dict) -> str:
    if record.get("scientific_label"):
        return str(record["scientific_label"])
    if record.get("energy_eh") is None:
        return "Not established"
    if record.get("variational") and record.get("converged"):
        return "Certified variational; converged"
    if record.get("variational"):
        return "Certified variational; unconverged"
    return "Exploratory / unconverged"


def render_table(data: dict) -> str:
    rows = [
        "| System | Our best result (Eh) | Classical reference (Eh) | Difference (mHa) | Scientific label |",
        "|---|---:|---:|---:|---|",
    ]
    for name in ("2fe2s", "n2", "4fe4s"):
        item = data["systems"][name]
        record = result_record(item)
        ours = energy(record)
        reference = energy(item["accepted_external"]["classical"])
        delta = "n/a" if ours is None or reference is None else f"{(ours - reference) * 1000:.6f}"
        rows.append(
            f"| {LABELS[name]} | {format_energy(ours)} | {format_energy(reference)} | {delta} | {certification(record)} |"
        )
    return "\n".join(rows)


def generated_block(data: dict) -> str:
    return f"{BEGIN}\n{render_table(data)}\n{END}"


def main() -> None:
    data = json.loads(STATE.read_text(encoding="utf-8"))
    text = README.read_text(encoding="utf-8")
    pattern = re.compile(re.escape(BEGIN) + r".*?" + re.escape(END), re.DOTALL)
    updated, count = pattern.subn(generated_block(data), text, count=1)
    if count != 1:
        raise RuntimeError("README generated headline markers are missing or duplicated")
    README.write_text(updated, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
