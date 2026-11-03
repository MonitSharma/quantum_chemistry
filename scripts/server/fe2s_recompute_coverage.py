"""Recompute Stage A ideal-sampling coverage with the joint (alpha, beta) shot model.

The archived progress.json "coverage" step used two independent draws per shot from the pooled
marginal. This reads the same vectors and writes coverage_joint.json beside it, leaving the
archived record unchanged.
"""
import argparse, json, os, time
import numpy as np

from fe2s_common import coverage, log, sha256


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ci", required=True, help="Phase-B fci_ritz_vector.npy (canonical basis)")
    ap.add_argument("--ci-no", required=True, help="Stage A ci_no.npy (natural-orbital basis)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rec = dict(created_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), supersedes="progress.json steps.coverage")
    for basis, path in (("canonical", a.ci), ("natural", a.ci_no)):
        v = np.load(path, mmap_mode="r")
        na = int(round(np.sqrt(v.size)))
        v = np.asarray(v, dtype=np.float64).reshape(na, na)
        rec[basis] = dict(source=os.path.abspath(path), source_sha256=sha256(path), **coverage(v))
        log(basis, "done")
    json.dump(rec, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
