"""WP0.3: the teacher-sampling control every circuit must beat.

Draw T ideal shots from the teacher's joint |c(alpha, beta)|^2, keep the distinct determinants,
complete them by spatial pattern, and (with --solve) diagonalize the physical Hamiltonian there.
This is what direct classical sampling of the teacher supplies; a circuit trained on the same
teacher adds value only if it beats this curve after identical reconstruction.

  python scripts/phase0/teacher_sampling_control.py <manifest> --out <dir> \
      --shots 1e3,1e4,1e5,1e6 --seeds 0,1,2,3,4 [--solve --solve-shots 1e5]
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
    ap.add_argument("--shots", default="1e3,1e4,1e5,1e6")
    ap.add_argument("--seeds", default="0,1,2,3,4")
    ap.add_argument("--solve", action="store_true")
    ap.add_argument("--solve-shots", default="", help="comma list; default: all shot counts")
    ap.add_argument("--penalty", type=float, default=0.05)
    ap.add_argument("--tol", type=float, default=1e-8)
    ap.add_argument("--maxsub", type=int, default=12)
    ap.add_argument("--keep", type=int, default=3, help="vectors kept on Davidson restart")
    ap.add_argument("--backend", choices=["auto", "full", "detlist"], default="auto")
    a = ap.parse_args()
    t0 = time.time()
    os.makedirs(a.out, exist_ok=True)
    T = load_teacher(a.manifest)
    h, g, ecore, _ = teacher_hamiltonian(T)
    ctx = Context(T, h, g, ecore)
    solve_set = {int(float(x)) for x in a.solve_shots.split(",") if x} or None
    out = os.path.join(a.out, f"{T.name}.sampling_control.json")
    report = dict(manifest=os.path.abspath(a.manifest), teacher=T.name, lane=T.lane, args=vars(a),
                  shot_model="independent ideal draws of (alpha, beta) from |c|^2", rows=[])
    for shots in (int(float(x)) for x in a.shots.split(",")):
        for seed in (int(x) for x in a.seeds.split(",")):
            spec = f"shots:{shots}:{seed}"
            m, cm, rec = describe(ctx, spec)
            log(spec, "distinct", rec["selected_dimension"], "completed", rec["completed_dimension"])
            report["rows"].append(rec)
            write_json(out, report)
            if a.solve and (solve_set is None or shots in solve_set):
                # never warm-started from the teacher: the control may only use what the shots supply
                rec["completed_solve"] = s = run_solve(ctx, cm, spin_closed=True, penalty=a.penalty, warm_start="none",
                                                       tol=a.tol, maxsub=a.maxsub, keep=a.keep, backend=a.backend, label=spec)
                s["gate"] = gate(s)
                write_json(out, report)
    report["wall_s"] = time.time() - t0
    write_json(out, report)
    log("wrote", out)


if __name__ == "__main__":
    main()
