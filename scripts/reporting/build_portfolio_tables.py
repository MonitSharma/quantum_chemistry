"""Build machine-derived portfolio and system summary markdown files."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATE_PATH = ROOT / "results/project_state/CANONICAL_STATUS.json"
OUT = ROOT / "generated"
SYSTEMS = ("2fe2s", "n2", "4fe4s")
LABELS = {"2fe2s": "2Fe–2S", "n2": "N₂", "4fe4s": "4Fe–4S"}


def energy(record: dict) -> float | None:
    value = record.get("energy_eh")
    return None if value is None else float(value)


def selected(item: dict) -> dict:
    return item["our_best_certified"] if energy(item["our_best_certified"]) is not None else item["our_best_exploratory"]


def fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.12f}"


def record_label(record: dict) -> str:
    return str(record.get("scientific_label") or "UNLABELED")


def promotion_rows() -> list[dict]:
    rows = []
    for scope in ("certified", "promoted"):
        for path in sorted((ROOT / "results" / scope).glob("*/PROMOTION_MANIFEST.json")):
            manifest = json.loads(path.read_text(encoding="utf-8"))
            rows.append({"scope": scope, "system": manifest["system"], "status": manifest["scientific_status"], "label": manifest["scientific_label"], "count": len(manifest["artifacts"])})
    return rows


def portfolio(data: dict) -> str:
    rows = [
        "# Generated portfolio summary",
        "",
        "<!-- GENERATED:PORTFOLIO:BEGIN -->",
        "| System | Best project energy (Eh) | Classical reference (Eh) | Δ ref (mHa) | Scientific label | State |",
        "|---|---:|---:|---:|---|---|",
    ]
    for name in SYSTEMS:
        item = data["systems"][name]
        record = selected(item)
        ours = energy(record)
        ref = energy(item["accepted_external"]["classical"])
        delta = "n/a" if ours is None or ref is None else f"{(ours - ref) * 1000:.6f}"
        rows.append(f"| {LABELS[name]} | {fmt(ours)} | {fmt(ref)} | {delta} | `{record_label(record)}` | `{item['current_state']}` |")
    rows.extend(["", "## Promoted artifact inventory", "", "| Scope | System | Scientific label | Packaging status | Artifacts |", "|---|---|---|---|---:|"])
    for row in promotion_rows():
        rows.append(f"| {row['scope']} | {LABELS[row['system']]} | `{row['label']}` | `{row['status']}` | {row['count']} |")
    rows.extend(["", "<!-- GENERATED:PORTFOLIO:END -->", ""])
    return "\n".join(rows)


def system_page(name: str, item: dict) -> str:
    record = selected(item)
    ref = energy(item["accepted_external"]["classical"])
    ours = energy(record)
    delta = "n/a" if ours is None or ref is None else f"{(ours - ref) * 1000:.6f}"
    promotions = [row for row in promotion_rows() if row["system"] == name]
    lines = [
        f"# Generated {LABELS[name]} summary",
        "",
        "<!-- GENERATED:SYSTEM_SUMMARY:BEGIN -->",
        "| Field | Value |",
        "|---|---|",
        f"| Hamiltonian | `{item['hamiltonian_id']}` |",
        f"| Best project energy (Eh) | {fmt(ours)} |",
        f"| Classical reference (Eh) | {fmt(ref)} |",
        f"| Δ ref (mHa) | {delta} |",
        f"| Method | {record.get('method') or 'n/a'} |",
        f"| Scientific label | `{record_label(record)}` |",
        f"| Variational | {record.get('variational')} |",
        f"| Converged | {record.get('converged')} |",
        f"| Current state | `{item['current_state']}` |",
        f"| Current blocker | {item['current_blocker']} |",
        f"| Next experiment | {item['next_experiment']} |",
        "",
        "| Promotion scope | Scientific label | Packaging status | Artifacts |",
        "|---|---|---|---:|",
    ]
    for row in promotions:
        lines.append(f"| {row['scope']} | `{row['label']}` | `{row['status']}` | {row['count']} |")
    if not promotions:
        lines.append("| — | — | 0 |")
    lines.extend(["", "<!-- GENERATED:SYSTEM_SUMMARY:END -->", ""])
    return "\n".join(lines)


def main() -> None:
    data = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    OUT.mkdir(exist_ok=True)
    (OUT / "portfolio_summary.md").write_text(portfolio(data), encoding="utf-8", newline="\n")
    for name in SYSTEMS:
        (OUT / f"{name}_results.md").write_text(system_page(name, data["systems"][name]), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
