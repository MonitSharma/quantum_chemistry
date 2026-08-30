"""Independently certify a saved 2Fe-2S PySCF CI vector.

The production runner's scalar energy is deliberately not trusted here.  This
tool reloads the FCIDUMP, applies the Hamiltonian to the saved vector, and
reports the fresh Rayleigh quotient, residual, spin, and particle number.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import sys
from pathlib import Path
from typing import Any


def sha256_file(path: Path, chunk_size: int = 8 * 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True)
        handle.write("\n")
        handle.flush()
    temporary.replace(path)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fcidump", type=Path, required=True)
    parser.add_argument("--vector", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--solver", choices=("spin0", "spin1"), default="spin0")
    parser.add_argument("--expected-fcidump-sha256")
    parser.add_argument("--qat-threshold", type=float, default=-116.605426)
    parser.add_argument("--norm-tol", type=float, default=1e-10)
    parser.add_argument("--trace-tol", type=float, default=1e-8)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    import numpy as np
    from pyscf import fci, tools

    fcidump = args.fcidump.expanduser().resolve()
    vector_path = args.vector.expanduser().resolve()
    if not fcidump.is_file():
        raise FileNotFoundError(f"FCIDUMP does not exist: {fcidump}")
    if not vector_path.is_file():
        raise FileNotFoundError(f"CI vector does not exist: {vector_path}")

    fcidump_sha256 = sha256_file(fcidump)
    if args.expected_fcidump_sha256 and fcidump_sha256 != args.expected_fcidump_sha256:
        raise ValueError(
            f"FCIDUMP SHA-256 mismatch: {fcidump_sha256} != {args.expected_fcidump_sha256}"
        )

    data = tools.fcidump.read(str(fcidump))
    h1e = np.asarray(data["H1"])
    eri = np.asarray(data["H2"])
    ecore = float(data["ECORE"])
    norb = int(data["NORB"])
    ms2 = int(data.get("MS2", 0))
    nelec = (int(data["NELEC"]) + ms2) // 2, (int(data["NELEC"]) - ms2) // 2
    expected_shape = (math.comb(norb, nelec[0]), math.comb(norb, nelec[1]))
    expected_size = expected_shape[0] * expected_shape[1]

    vector = np.load(vector_path, allow_pickle=False)
    if vector.size != expected_size:
        raise ValueError(f"CI vector has {vector.size} elements; expected {expected_size}")
    vector = np.asarray(vector.reshape(expected_shape), dtype=np.float64, order="C")
    norm2 = float(np.vdot(vector, vector).real)
    if abs(norm2 - 1.0) > args.norm_tol:
        raise ValueError(f"CI vector norm^2 {norm2} exceeds tolerance {args.norm_tol}")

    solver = fci.direct_spin0.FCI() if args.solver == "spin0" else fci.direct_spin1.FCI()
    h2e = solver.absorb_h1e(h1e, eri, norb, nelec, 0.5)
    sigma = np.asarray(solver.contract_2e(h2e, vector, norb, nelec))
    sigma = sigma + ecore * vector
    rho = float((np.vdot(vector, sigma) / norm2).real)
    residual_vector = sigma - rho * vector
    residual = float(np.linalg.norm(residual_vector) / np.sqrt(norm2))
    variance = float((np.vdot(residual_vector, residual_vector) / norm2).real)
    spin_square, multiplicity = solver.spin_square(vector, norb, nelec)
    one_rdm = np.asarray(solver.make_rdm1(vector, norb, nelec))
    trace = float(np.trace(one_rdm).real)

    payload: dict[str, Any] = {
        "schema_version": 1,
        "status": "PASS" if rho < args.qat_threshold and abs(trace - sum(nelec)) <= args.trace_tol else "FAIL",
        "fcidump_path": str(fcidump),
        "fcidump_sha256": fcidump_sha256,
        "vector_path": str(vector_path),
        "vector_sha256": sha256_file(vector_path),
        "vector_shape": list(vector.shape),
        "vector_dtype": str(vector.dtype),
        "vector_bytes": int(vector.nbytes),
        "n_orbitals": norb,
        "n_electrons": int(sum(nelec)),
        "n_alpha": int(nelec[0]),
        "n_beta": int(nelec[1]),
        "ms2": ms2,
        "ecore": ecore,
        "solver": f"direct_{args.solver}",
        "norm_squared": norm2,
        "rayleigh_quotient_eh": rho,
        "residual_norm_eh": residual,
        "residual_squared_eh2": variance,
        "spin_square": float(spin_square),
        "multiplicity": float(multiplicity),
        "one_rdm_trace": trace,
        "qat_threshold_eh": args.qat_threshold,
        "python": sys.version.replace("\n", " "),
        "numpy": np.__version__,
        "platform": platform.platform(),
    }
    payload["margin_vs_qat_threshold_mEh"] = (args.qat_threshold - rho) * 1000.0
    atomic_write_json(args.output.expanduser().resolve(), payload)
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0 if payload["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
