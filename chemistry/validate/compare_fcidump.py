"""Read-only identity check between two FCIDUMP files (numpy only).

Decides whether two byte-distinct FCIDUMPs describe the same Hamiltonian, at
increasing levels of strength:

  BYTE_IDENTICAL            SHA-256 equal.
  NUMERICALLY_IDENTICAL     same header/ECORE; h1, (pq|rs) equal within --tol.
  PERMUTATION_EQUIVALENT    equal after an orbital relabelling and sign gauge
                            (the permutation and signs are reported; a qubit
                            mapping must carry them).
  INVARIANTS_MATCH_ONLY     orbital-rotation invariants agree (necessary, not
                            sufficient): same spectrum of h1 and of the (pq,rs)
                            ERI supermatrix, same ECORE.  A general rotation
                            is possible; prove it with an explicit rotation.
  DIFFERENT                 at least one invariant or header field disagrees.

The script never writes next to its inputs.  Run it on copies, at low
priority, away from any cores used by a live job, e.g.

  numactl --cpunodebind=3 --membind=3 nice -n 19 ionice -c3 \
      python3 compare_fcidump.py A.fcidump B.fcidump --output cmp.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_fcidump(path: Path) -> dict:
    text = path.read_text()
    end = re.search(r"&END|/\s*$", text, flags=re.IGNORECASE | re.MULTILINE)
    if end is None:
        raise ValueError(f"{path}: no &END in header")
    header, body = text[: end.start()], text[end.end():]

    def field(name: str) -> int | None:
        match = re.search(rf"\b{name}\s*=\s*(-?\d+)", header, flags=re.IGNORECASE)
        return int(match.group(1)) if match else None

    norb, nelec, ms2 = field("NORB"), field("NELEC"), field("MS2")
    if norb is None or nelec is None:
        raise ValueError(f"{path}: NORB/NELEC missing")
    h1 = np.zeros((norb, norb))
    eri = np.zeros((norb,) * 4)
    ecore = 0.0
    ecore_lines = 0
    for line in body.splitlines():
        parts = line.split()
        if len(parts) != 5:
            continue
        value = float(parts[0].replace("D", "E").replace("d", "e"))
        i, j, k, l = (int(x) - 1 for x in parts[1:])
        if i < 0 and j < 0 and k < 0 and l < 0:
            ecore += value
            ecore_lines += 1
        elif k < 0 and l < 0:
            h1[i, j] = h1[j, i] = value
        else:
            for p, q, r, s in (
                (i, j, k, l), (j, i, k, l), (i, j, l, k), (j, i, l, k),
                (k, l, i, j), (l, k, i, j), (k, l, j, i), (l, k, j, i),
            ):
                eri[p, q, r, s] = value
    return {
        "path": str(path), "sha256": sha256(path), "bytes": path.stat().st_size,
        "norb": norb, "nelec": nelec, "ms2": ms2, "ecore": ecore,
        "ecore_lines": ecore_lines, "h1": h1, "eri": eri,
    }


def max_abs(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.abs(a - b).max(initial=0.0))


def invariants(d: dict) -> dict:
    n = d["norb"]
    return {
        "h1_eigenvalues": np.linalg.eigvalsh(d["h1"]),
        "eri_supermatrix_eigenvalues": np.linalg.eigvalsh(d["eri"].reshape(n * n, n * n)),
        "h1_trace": float(np.trace(d["h1"])),
        "eri_frobenius": float(np.linalg.norm(d["eri"])),
    }


def find_permutation_and_signs(a: dict, b: dict, tol: float):
    """Relabel b onto a using diagonal fingerprints, then fix the sign gauge."""
    n = a["norb"]

    def fingerprint(d, p):
        return (round(d["h1"][p, p], 8), round(d["eri"][p, p, p, p], 8))

    fa = {p: fingerprint(a, p) for p in range(n)}
    fb = {p: fingerprint(b, p) for p in range(n)}
    perm = np.full(n, -1)
    used: set[int] = set()
    for p in range(n):
        match = [q for q in range(n) if q not in used and fb[q] == fa[p]]
        if len(match) != 1:
            return None
        perm[p] = match[0]
        used.add(match[0])
    h1b = b["h1"][np.ix_(perm, perm)]
    erib = b["eri"][np.ix_(perm, perm, perm, perm)]
    # Sign gauge from h1 off-diagonals, falling back to (pp|pq).
    coupling = np.abs(a["h1"]) + np.abs(np.einsum("pppq->pq", a["eri"]))
    ratio_h1 = np.divide(a["h1"], h1b, out=np.zeros_like(h1b), where=np.abs(h1b) > 1e-8)
    ratio_x = np.divide(np.einsum("pppq->pq", a["eri"]), np.einsum("pppq->pq", erib),
                        out=np.zeros((n, n)), where=np.abs(np.einsum("pppq->pq", erib)) > 1e-8)
    signs = np.zeros(n)
    signs[0] = 1.0
    frontier = [0]
    while frontier:
        p = frontier.pop()
        for q in np.argsort(-coupling[p]):
            if signs[q] != 0 or coupling[p, q] < 1e-8:
                continue
            r = ratio_h1[p, q] if ratio_h1[p, q] != 0 else ratio_x[p, q]
            if r == 0:
                continue
            signs[q] = signs[p] * np.sign(r)
            frontier.append(int(q))
    signs[signs == 0] = 1.0
    h1b = np.einsum("p,pq,q->pq", signs, h1b, signs)
    erib = np.einsum("p,q,r,s,pqrs->pqrs", signs, signs, signs, signs, erib)
    return perm, signs, max_abs(a["h1"], h1b), max_abs(a["eri"], erib)


def compare(path_a: Path, path_b: Path, tol: float) -> dict:
    a, b = read_fcidump(path_a), read_fcidump(path_b)
    report: dict = {
        "schema_version": 1,
        "tool": "chemistry/validate/compare_fcidump.py",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "tolerance_eh": tol,
        "files": {k: {f: d[f] for f in ("path", "sha256", "bytes", "norb", "nelec", "ms2",
                                          "ecore", "ecore_lines")}
                  for k, d in (("a", a), ("b", b))},
    }
    if a["sha256"] == b["sha256"]:
        report["verdict"] = "BYTE_IDENTICAL"
        return report
    header_ok = all(a[f] == b[f] for f in ("norb", "nelec", "ms2"))
    ecore_diff = abs(a["ecore"] - b["ecore"])
    report["header_match"] = header_ok
    report["ecore_abs_diff_eh"] = ecore_diff
    if not header_ok:
        report["verdict"] = "DIFFERENT"
        return report
    direct = {"h1_max_abs_diff": max_abs(a["h1"], b["h1"]),
              "eri_max_abs_diff": max_abs(a["eri"], b["eri"])}
    report["direct"] = direct
    ia, ib = invariants(a), invariants(b)
    inv = {k: (max_abs(ia[k], ib[k]) if isinstance(ia[k], np.ndarray) else abs(ia[k] - ib[k]))
           for k in ia}
    report["rotation_invariant_diffs"] = inv
    invariants_ok = ecore_diff <= tol and all(v <= max(tol, 1e-9) for v in inv.values())
    report["rotation_invariants_match"] = invariants_ok

    if ecore_diff <= tol and max(direct.values()) <= tol:
        report["verdict"] = "NUMERICALLY_IDENTICAL"
        return report
    found = find_permutation_and_signs(a, b, tol) if invariants_ok else None
    if found is not None:
        perm, signs, dh1, deri = found
        report["permutation_search"] = {
            "b_index_for_a_orbital_zero_based": perm.tolist(),
            "signs": signs.astype(int).tolist(),
            "h1_max_abs_diff": dh1, "eri_max_abs_diff": deri,
        }
        if max(dh1, deri) <= tol:
            report["verdict"] = "PERMUTATION_EQUIVALENT"
            return report
    report["verdict"] = "INVARIANTS_MATCH_ONLY" if invariants_ok else "DIFFERENT"
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("a", type=Path)
    parser.add_argument("b", type=Path)
    parser.add_argument("--tol", type=float, default=1e-10)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = compare(args.a, args.b, args.tol)
    text = json.dumps(report, indent=2, sort_keys=True)
    if args.output:
        args.output.write_text(text + "\n")
    print(text)
    return 0 if report["verdict"] != "DIFFERENT" else 2


if __name__ == "__main__":
    sys.exit(main())
