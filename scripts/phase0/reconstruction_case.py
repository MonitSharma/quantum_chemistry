"""One low-shot reconstruction case; samples are frozen externally and shared across methods."""
import argparse
import json
import os
import sys
import time
import resource
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import numpy as np
from chemistry.teacher.package import sha256_file
from chemistry.teacher.basis import read_metadata, basis_identity
from chemistry.teacher.hamiltonian import load_fcidump, rotate
from chemistry.spinsafe.sparse import complete, solve_sparse
from chemistry.spinsafe.fragments import reconstruct
from chemistry.spinsafe.workflow import gate, write_json


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--teacher", required=True)
    ap.add_argument("--sample", required=True)
    ap.add_argument("--method", choices=["sampled", "fragment", "expand"], required=True)
    ap.add_argument("--fragments", help="JSON list of orbital groups")
    ap.add_argument("--max-determinants", type=int, default=250_000)
    ap.add_argument("--max-csr-gib", type=float, default=8)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if (out / "result.json").exists():
        raise FileExistsError("refuse to overwrite an existing case")
    started = time.time()
    meta = read_metadata(a.teacher)
    H = load_fcidump(meta["fcidump"], meta["fcidump_sha256"])
    # Read only the tiny U member; this worker does not load teacher coefficients.
    with np.load(meta["source"]) as z:
        U = np.asarray(z["U"])
    bid = basis_identity(H["sha256"], U, H["norb"], H["nelec"])
    h, g = rotate(H, U)
    sample = np.load(a.sample)
    if str(sample["basis_id"]) != bid["id"]:
        raise ValueError("sample orbital identity mismatch")
    alpha, beta = sample["alpha"], sample["beta"]
    record = dict(method=a.method, args=vars(a), sample_sha256=sha256_file(a.sample),
                  teacher_manifest_sha256=sha256_file(a.teacher), basis_identity=bid,
                  shots=len(alpha), seed=int(sample["seed"]), lane=meta["lane"],
                  initial_distinct=len(set(zip(alpha, beta))))
    try:
        if a.method == "fragment":
            pairs, info = reconstruct(alpha, beta, H["norb"], H["nelec"], json.loads(a.fragments), a.max_determinants)
            record["fragment"] = info
            if pairs is None:
                record.update(status="capacity_gate", gate=dict(passed=False))
                write_json(str(out / "result.json"), record)
                raise SystemExit(3)
        else:
            pairs = complete(alpha, beta, H["norb"], H["nelec"], a.max_determinants)
        if a.method == "expand":
            from chemistry.spinsafe.expansion import FullSpace, expand
            from chemistry.spinsafe import completion
            fs = FullSpace(h, g, H["norb"], H["nelec"], H["ecore"])
            mask = completion.mask_from_determinants(pairs[:, 0], pairs[:, 1], fs.A, fs.B)
            record["steps"] = []

            def on_step(step):
                step["gate"] = gate(step)
                record["steps"].append(step)
                write_json(str(out / "progress.json"), record)
                if not step["gate"]["passed"]:
                    raise RuntimeError("expansion physical gate failed")

            steps, mask, full_x = expand(fs, mask, [a.max_determinants], on_step=on_step,
                                         max_bytes=int(a.max_csr_gib * 2**30))
            idx = np.flatnonzero(mask.ravel())
            pairs = np.column_stack((fs.A[idx // len(fs.B)], fs.B[idx % len(fs.B)]))
            x, solution = full_x[idx], steps[-1]
        else:
            x, op, solution = solve_sparse(h, g, H["norb"], H["nelec"], pairs, H["ecore"],
                                           max_bytes=int(a.max_csr_gib * 2**30), tol=1e-8, maxsub=30, keep=8)
        record.update(solution=solution, gate=solution.get("gate", gate(solution)))
        path = out / "state.npz"
        np.savez(path, alpha=pairs[:, 0], beta=pairs[:, 1], x=x, U=U, norb=H["norb"], nelec=H["nelec"],
                 fcidump_sha256=H["sha256"], energy_eh=solution["energy_eh"], basis_identity_json=json.dumps(bid))
        record.update(state=str(path.resolve()), state_sha256=sha256_file(path),
                      status="passed" if record["gate"]["passed"] else "physical_gate_failed")
    except (MemoryError, RuntimeError) as exc:
        record.update(status="capacity_gate" if isinstance(exc, MemoryError) else "physical_gate_failed",
                      reason=str(exc), gate=dict(passed=False))
    record.update(wall_s=time.time() - started,
                  peak_rss_gib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20)
    write_json(str(out / "result.json"), record)
    print(json.dumps(record), flush=True)
    if not record["gate"]["passed"]:
        raise SystemExit(3 if record["status"] == "capacity_gate" else 1)


if __name__ == "__main__":
    main()
