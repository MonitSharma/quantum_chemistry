"""Update canonical status blocks from CANONICAL_STATUS.json."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / "results/project_state/CANONICAL_STATUS.json"
SYSTEMS = ("2fe2s", "n2", "4fe4s")


def block(item: dict) -> str:
    certified = item["our_best_certified"]["energy_eh"]
    exploratory = item["our_best_exploratory"]
    certified_text = "null" if certified is None else str(certified)
    certified_method = item["our_best_certified"].get("method")
    certified_suffix = f" (`{certified_method}`)" if certified is not None and certified_method else ""
    certified_units = " Eh" if certified is not None else ""
    lines = [
        "<!-- CANONICAL-STATUS:BEGIN -->",
        f"- State: `{item['current_state']}`",
    ]
    if item.get("numerical_convergence"):
        lines.append(f"- Numerical convergence: `{item['numerical_convergence']}`")
    lines.extend([
        f"- Hamiltonian: `{item['hamiltonian_id']}`",
        f"- Certified energy: `{certified_text}{certified_units}`{certified_suffix}",
        f"- Exploratory energy: `{exploratory['energy_eh']} Eh` (`{exploratory['method']}`{', unconverged' if exploratory.get('converged') is False else ''})",
        f"- Blocker: {item['current_blocker']}",
        f"- Next experiment: {item['next_experiment']}",
        "<!-- CANONICAL-STATUS:END -->",
    ])
    return "\n".join(lines)


def main() -> None:
    data = json.loads(STATE.read_text(encoding="utf-8"))
    pattern = re.compile(r"<!-- CANONICAL-STATUS:BEGIN -->.*?<!-- CANONICAL-STATUS:END -->", re.DOTALL)
    for name in SYSTEMS:
        path = ROOT / "research" / name / "STATUS.md"
        text = path.read_text(encoding="utf-8")
        updated, count = pattern.subn(block(data["systems"][name]), text, count=1)
        if count != 1:
            raise RuntimeError(f"{path} must contain exactly one canonical status block")
        path.write_text(updated, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
