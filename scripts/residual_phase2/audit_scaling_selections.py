"""Independently replay determinant/coefficient artifacts from residual scaling."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from pyscf.tools import fcidump

from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-dir", required=True, type=Path)
    ap.add_argument("--result", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    args = ap.parse_args()
    source = args.source_dir.resolve()
    result = json.loads(args.result.read_text())
    inp = fcidump.read(str(source / "input.fcidump"), verbose=0)
    h1 = np.load(source / "final_h1.npy")
    eri = np.load(source / "final_eri.npy")
    ecore = float(inp.get("ECORE", 0.0))
    checks = []
    for core in result["cores"]:
        for row in core["budget_results"]:
            artifact = Path(row["selection_artifact"])
            data = np.load(artifact)
            dets = [Determinant(int(a), int(b)) for a, b in zip(data["alpha"], data["beta"])]
            coeff = np.asarray(data["coefficients"], dtype=np.float64)
            H = build_hamiltonian_matrix(dets, h1.shape[0], h1, eri, ecore,
                                          nelec=(dets[0].alpha.bit_count(), dets[0].beta.bit_count()))
            energy = float(data["energy_eh"])
            rayleigh = float(np.vdot(coeff, H @ coeff).real / np.vdot(coeff, coeff).real)
            residual = float(np.linalg.norm(H @ coeff - energy * coeff))
            checks.append({
                "artifact": str(artifact),
                "sha256": sha256(artifact),
                "energy_match": abs(rayleigh - row["energy_eh"]) < 1e-10,
                "rayleigh_energy_eh": rayleigh,
                "reported_energy_eh": row["energy_eh"],
                "residual_norm": residual,
                "residual_pass": residual < 1e-10,
                "basis_size": len(dets),
                "basis_hash_match": str(data["basis_hash"]) == row["basis_hash"],
                "file_hash_match": sha256(artifact) == row["selection_sha256"],
            })
    payload = {"status": "PASS" if all(c["energy_match"] and c["residual_pass"] and c["basis_hash_match"] and c["file_hash_match"] for c in checks) else "FAIL_SCIENTIFIC", "checks": checks, "count": len(checks), "fcidump_sha256": sha256(source / "input.fcidump")}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(json.dumps(payload, indent=2))
    return 0 if payload["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
