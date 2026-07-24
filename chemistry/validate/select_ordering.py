"""Pick the best orbital ordering from a completed phase-1 diagnostic.

Prints one word on stdout -- the ordering with the lowest variational energy --
so a shell runner can feed it straight into the depth stage. Everything
explanatory goes to stderr so it cannot contaminate the captured value.

Falls back to `fiedler` whenever the phase-1 results are missing or unusable,
because a depth run with a defensible default beats no depth run at all.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

FALLBACK = "fiedler"
# Only these are valid values for run_n2_curve.py --orderings. Directory names
# are not trusted: pointed at the wrong path, an unguarded scan would return
# something like "phase2_depth" and the depth stage would be launched with it.
VALID_ORDERINGS = {"none", "fiedler", "gaopt"}


def note(message: str) -> None:
    print(f"  [select-ordering] {message}", file=sys.stderr)


def best_energy(directory: Path) -> float | None:
    """Lowest final variational energy across every result under `directory`.

    The curve summary stores the per-run energy under ``final_variational_energy``
    (with ``latest_variational_energy`` as a fallback for a run that stopped
    before its top stage). It does *not* carry ``forward_stages`` -- those live
    only in the per-run ``result.json`` -- so read the summary's own fields.
    """
    best = None
    for path in directory.rglob("n2_dissociation_curve_v2.json"):
        try:
            data = json.loads(path.read_text())
        except Exception:
            continue
        for run in data.get("runs", []):
            energy = run.get("final_variational_energy")
            if energy is None:
                energy = run.get("latest_variational_energy")
            if energy is not None:
                candidate = float(energy)
                best = candidate if best is None else min(best, candidate)
    return best


def main() -> int:
    phase1 = Path(sys.argv[1])
    if not phase1.is_dir():
        note(f"no phase-1 directory at {phase1}; falling back to {FALLBACK}")
        print(FALLBACK)
        return 0

    scored: dict[str, float] = {}
    for child in sorted(phase1.iterdir()):
        if not child.is_dir():
            continue
        if child.name not in VALID_ORDERINGS:
            note(f"ignoring {child.name!r}: not an ordering name")
            continue
        energy = best_energy(child)
        if energy is not None:
            scored[child.name] = energy

    if not scored:
        note(f"no usable phase-1 energies; falling back to {FALLBACK}")
        print(FALLBACK)
        return 0

    winner = min(scored, key=lambda k: scored[k])
    if winner not in VALID_ORDERINGS:  # belt and braces
        note(f"selected {winner!r} is not a valid ordering; falling back to {FALLBACK}")
        print(FALLBACK)
        return 0
    for name in sorted(scored, key=lambda k: scored[k]):
        marker = "<-- selected" if name == winner else ""
        note(f"{name:<10} {scored[name]:.10f} Ha  {marker}")

    spread = (max(scored.values()) - min(scored.values())) * 1000.0
    note(f"spread across orderings: {spread:.3f} mHa")
    if len(scored) > 1 and spread < 1e-4:
        note("spread is negligible; ordering is not the limiting factor")

    print(winner)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
