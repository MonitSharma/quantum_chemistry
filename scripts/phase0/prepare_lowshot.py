"""Freeze deployable-teacher samples and count fragment spaces before expensive solves."""
import argparse
import json
import sys
from pathlib import Path
from math import comb
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from chemistry.teacher.package import write_manifest, sha256_file, load_teacher
from chemistry.teacher.basis import basis_identity, read_metadata
from chemistry.spinsafe.fragments import local_spaces, sector_dimension
from chemistry.spinsafe.workflow import write_json


def prepare(source_record, hamiltonian_metadata, out, shots=(1000, 3000, 10000, 30000), seeds=range(5), cap=250_000):
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if (out / "census.json").exists():
        raise FileExistsError("refuse to replace frozen samples")
    original = json.loads(Path(source_record).read_text())
    if original.get("lane") != "deployable" or not original["steps"][-1]["gate"]["passed"]:
        raise ValueError("source must be a gate-passing deployable retained state")
    source = original["final_vector"]["path"]
    if sha256_file(source) != original["final_vector"]["sha256"]:
        raise ValueError("retained source hash mismatch")
    metadata = read_metadata(hamiltonian_metadata)
    manifest = out / "teacher.json"
    record = original["steps"][-1]
    m = write_manifest(str(manifest), name="arm_a_retained_deployable", lane="deployable", source_format="masked_npz",
                       source=source, fcidump=metadata["fcidump"], fcidump_sha256=metadata["fcidump_sha256"],
                       norb=metadata["norb"], nelec=metadata["nelec"], recorded=record,
                       notes="Classical Arm A source; preparation and expansion costs must count in comparisons.")
    T = load_teacher(manifest)
    bid = basis_identity(T.fcidump_sha256, T.U, T.norb, T.nelec)
    m.update(basis_identity=bid, source_record=str(Path(source_record).resolve()),
             source_record_sha256=sha256_file(source_record), source_wall_s=original.get("wall_s"))
    write_json(str(manifest), m)
    n = T.norb
    partitions = {"halves": [list(range(n // 2)), list(range(n // 2, n))],
                  "alternating": [list(range(0, n, 2)), list(range(1, n, 2))],
                  "blocks5": [list(range(i, min(i + 5, n))) for i in range(0, n, 5)]}
    report = dict(teacher=str(manifest), teacher_sha256=sha256_file(manifest), basis_identity=bid,
                  max_determinants=cap, shots=list(shots), seeds=list(seeds), partitions=partitions, cases=[])
    samples = out / "samples"
    samples.mkdir(exist_ok=True)
    for seed in seeds:
        alpha, beta = T.sample(max(shots), seed)
        for count in shots:
            a, b = alpha[:count], beta[:count]
            path = samples / f"shots{count}_seed{seed}.npz"
            np.savez(path, alpha=a, beta=b, seed=seed, basis_id=bid["id"])
            patterns = {(int(x & y), int(x ^ y)) for x, y in zip(a, b)}
            complete_dim = sum(comb(o.bit_count(), o.bit_count() // 2) for _, o in patterns)
            row = dict(shots=count, seed=seed, sample=str(path), sample_sha256=sha256_file(path),
                       distinct=len(set(zip(a, b))), completed_dimension=complete_dim, fragments={})
            for name, groups in partitions.items():
                spaces = local_spaces(a, b, n, T.nelec, groups)
                dim = sector_dimension(spaces, T.nelec)
                row["fragments"][name] = dict(local_dimensions=list(map(len, spaces)), sector_dimension=dim,
                                               within_cap=dim <= cap)
            report["cases"].append(row)
            write_json(str(out / "census.json"), report)
            print(json.dumps(row), flush=True)
    report["status"] = "complete"
    write_json(str(out / "census.json"), report)
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-record", required=True)
    ap.add_argument("--hamiltonian-metadata", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-determinants", type=int, default=250_000)
    args = ap.parse_args()
    prepare(args.source_record, args.hamiltonian_metadata, args.out, cap=args.max_determinants)


if __name__ == "__main__":
    main()
