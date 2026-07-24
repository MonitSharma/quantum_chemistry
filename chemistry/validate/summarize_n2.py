"""Summarise an N2 overnight run and answer the phase-1 diagnostic question.

Phase 1 varies only the orbital ordering at R=3.0 A. If the spread in energy
across orderings is comparable to the 2 mHa gap to the tracker's HCI entry, the
limitation is the ordering or a local minimum, not the bond dimension.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

# Tracker reference values at R = 3.0 A. Both are variational upper bounds.
HI_VQE = -108.9612287
HCI = -108.9614962


def load(path: Path):
    try:
        return json.loads(path.read_text())
    except Exception:
        return None


def curve_files(root: Path):
    return sorted(root.rglob("n2_dissociation_curve_v2.json"))


def stages_of(run: dict) -> list[tuple[int, float, float, bool]]:
    """Return (M, energy, discarded_weight, converged) for each forward stage.

    The per-stage schedule lives in the run's ``result.json`` (pointed to by
    ``result_path``), not in the curve summary that holds this ``run`` dict. If
    that file is unavailable, fall back to the single summary energy so the
    caller still gets the final number.
    """
    result_path = run.get("result_path")
    if result_path:
        try:
            detail = json.loads(Path(result_path).read_text())
        except Exception:
            detail = None
        if detail:
            out = []
            for stage in detail.get("forward_stages", []) or []:
                m = stage.get("requested_bond_dimension")
                e = stage.get("energy")
                w = stage.get("discarded_weight")
                if m is not None and e is not None:
                    out.append((int(m), float(e),
                                float(w) if w is not None else float("nan"),
                                bool(stage.get("converged"))))
            if out:
                return sorted(out)

    energy = run.get("final_variational_energy") or run.get("latest_variational_energy")
    if energy is not None:
        return [(0, float(energy), float("nan"), bool(run.get("converged")))]
    return []


def extrapolate(stages) -> float | None:
    """Linear E = E_inf + a*DW through the two largest-M points."""
    usable = [s for s in stages if s[2] == s[2]]
    if len(usable) < 2:
        return None
    (_, e1, w1, _), (_, e2, w2, _) = usable[-2], usable[-1]
    if w1 == w2:
        return None
    a = (e1 - e2) / (w1 - w2)
    return e2 - a * w2


def main() -> int:
    root = Path(sys.argv[1])

    # ---- Phase 1 -------------------------------------------------------
    phase1 = root / "phase1_ordering"
    if phase1.is_dir():
        print("\n  PHASE 1 -- orbital-ordering diagnostic, R = 3.0 A")
        rows = []
        for ordering_dir in sorted(phase1.iterdir()):
            if not ordering_dir.is_dir():
                continue
            for f in curve_files(ordering_dir):
                data = load(f)
                if not data:
                    continue
                for run in data.get("runs", []):
                    st = stages_of(run)
                    if st:
                        rows.append((ordering_dir.name, st[-1][1], st[-1][2], st[-1][3]))
        if rows:
            print(f"    {'ordering':<10} {'E(M=500)':>17} {'DW':>11}  {'conv':>5}  {'vs HCI':>10}")
            for name, e, w, conv in rows:
                print(f"    {name:<10} {e:>17.10f} {w:>11.3e}  {str(conv):>5}  "
                      f"{(e-HCI)*1000:>+7.3f} mHa")
            energies = [r[1] for r in rows]
            spread = (max(energies) - min(energies)) * 1000
            gap = (min(energies) - HCI) * 1000
            print(f"\n    spread across orderings : {spread:.3f} mHa")
            print(f"    best ordering vs HCI    : {gap:+.3f} mHa")
            print()
            if spread > 0.5 * abs(gap):
                print("    => Ordering matters at the scale of the gap. The limitation is")
                print("       the orbital ordering / a local minimum, NOT bond dimension.")
                print("       Next: use the best ordering, and seed the MPS better, before")
                print("       spending compute on larger M.")
            else:
                print("    => Ordering is not the limiting factor (spread is small next to")
                print("       the gap). The gap is most likely genuine bond-dimension error")
                print("       or an active-space mismatch. Next: confirm the FCIDUMP hash")
                print("       against the tracker entry, then push M.")
        else:
            print("    no phase-1 results found")

    # ---- Phase 2 -------------------------------------------------------
    phase2 = root / "phase2_depth"
    if phase2.is_dir():
        print("\n  PHASE 2 -- convergence with bond dimension")
        for bond_dir in sorted(phase2.iterdir()):
            if not bond_dir.is_dir():
                continue
            for f in curve_files(bond_dir):
                data = load(f)
                if not data:
                    continue
                for run in data.get("runs", []):
                    st = stages_of(run)
                    if not st:
                        continue
                    label = run.get("instance", bond_dir.name)
                    print(f"\n    {label}")
                    print(f"      {'M':>6} {'E (Ha)':>17} {'DW':>11}  {'conv':>5}")
                    for m, e, w, conv in st:
                        print(f"      {m:>6} {e:>17.10f} {w:>11.3e}  {str(conv):>5}")
                    e_inf = extrapolate(st)
                    if e_inf is not None:
                        print(f"      {'DW->0':>6} {e_inf:>17.10f}   (2-point extrapolation)")
                    if "3.0" in label or "3p0" in bond_dir.name.lower():
                        best = st[-1][1]
                        print(f"\n      vs HI-VQE {HI_VQE:.7f} : {(best-HI_VQE)*1000:+.3f} mHa")
                        print(f"      vs HCI    {HCI:.7f} : {(best-HCI)*1000:+.3f} mHa")
                        if e_inf is not None:
                            print(f"      extrapolated vs HCI            : "
                                  f"{(e_inf-HCI)*1000:+.3f} mHa")
                            if e_inf > HCI:
                                print("      NOTE: the extrapolation still sits above HCI. Two")
                                print("            variational bounds on the same H cannot do")
                                print("            that, so either the fit is unreliable or the")
                                print("            active spaces differ. See N2_CAMPAIGN.md s3.")
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
