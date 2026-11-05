"""WP0.2: measure configuration completion of teacher selections, optionally solve on them.

For each selection (see chemistry/spinsafe/workflow.py) record the selected and completed
dimensions, pattern counts and teacher weight. With --solve, diagonalize the physical
Hamiltonian on the completed space (spin penalty allowed, since the space is S^2-invariant) and,
with --matched, on the uncompleted top-K space of the same dimension (no penalty), so the two are
compared at equal dimension. Every solved state is checked against the Stage 1 tolerances.

  python scripts/phase0/spin_completion.py <manifest> --out <dir> \
      --selections support,top:1e5,top:1e6,top:1e7            # counts only
  python scripts/phase0/spin_completion.py <manifest> --out <dir> --selections top:1e6 --solve --matched
"""
import argparse
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
from chemistry.spinsafe.workflow import Context, describe, gate, log, run_solve, write_json  # noqa: E402
from chemistry.teacher.hamiltonian import teacher_hamiltonian  # noqa: E402
from chemistry.teacher.package import load_teacher  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest")
    ap.add_argument("--out", required=True)
    ap.add_argument("--selections", default="support,top:1e5,top:1e6,top:1e7")
    ap.add_argument("--solve", action="store_true")
    ap.add_argument("--matched", action="store_true", help="also solve uncompleted top-K at the completed dimension")
    ap.add_argument("--penalty", type=float, default=0.05)
    ap.add_argument("--warm-start", choices=["teacher", "none"], default="none")
    ap.add_argument("--tol", type=float, default=1e-8)
    ap.add_argument("--maxsub", type=int, default=12)
    ap.add_argument("--keep", type=int, default=3, help="vectors kept on Davidson restart")
    ap.add_argument("--backend", choices=["auto", "full", "detlist"], default="auto")
    ap.add_argument("--save-vectors", action="store_true")
    a = ap.parse_args()
    t0 = time.time()
    os.makedirs(a.out, exist_ok=True)
    T = load_teacher(a.manifest)
    h, g, ecore, _ = teacher_hamiltonian(T)
    ctx = Context(T, h, g, ecore)
    out = os.path.join(a.out, f"{T.name}.spin_completion.json")
    report = dict(manifest=os.path.abspath(a.manifest), teacher=T.name, lane=T.lane, args=vars(a),
                  full_dimension=int(ctx.full.size), rows=[])
    for spec in a.selections.split(","):
        m, cm, rec = describe(ctx, spec)
        log(spec, "selected", rec["selected_dimension"], "completed", rec["completed_dimension"],
            "patterns", rec["n_patterns"])
        report["rows"].append(rec)
        write_json(out, report)
        if not a.solve:
            continue
        tag = spec.replace(":", "_")
        rec["completed_solve"] = s = run_solve(
            ctx, cm, spin_closed=True, penalty=a.penalty, warm_start=a.warm_start, tol=a.tol, maxsub=a.maxsub, keep=a.keep, backend=a.backend,
            out_npz=os.path.join(a.out, f"{T.name}.{tag}.completed.npz") if a.save_vectors else None,
            label=f"{spec} completed")
        s["gate"] = gate(s)
        write_json(out, report)
        if a.matched:
            k = rec["completed_dimension"]
            mm = ctx.mask_top(k)
            rec["matched_uncompleted_solve"] = s = run_solve(
                ctx, mm, spin_closed=False, penalty=0.0, warm_start=a.warm_start, tol=a.tol, maxsub=a.maxsub, keep=a.keep, backend=a.backend,
                out_npz=os.path.join(a.out, f"{T.name}.{tag}.matched.npz") if a.save_vectors else None,
                label=f"top:{k} uncompleted")
            s["selection"] = f"top:{k}"
            s["gate"] = gate(s)
            write_json(out, report)
    report["wall_s"] = time.time() - t0
    write_json(out, report)
    log("wrote", out)


if __name__ == "__main__":
    main()
