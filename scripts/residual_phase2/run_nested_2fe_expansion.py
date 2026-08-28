"""Strictly solve and certify S0 plus a persisted 2Fe residual batch."""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from pyscf.tools import fcidump
from scipy.linalg import eigh

from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def git_head() -> str | None:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def basis_hash(dets: list[Determinant]) -> str:
    payload = np.asarray([[d.alpha, d.beta] for d in dets], dtype=np.uint64)
    return hashlib.sha256(payload.tobytes()).hexdigest()


def load_determinants(path: Path, alpha_key: str, beta_key: str) -> list[Determinant]:
    with np.load(path, allow_pickle=False) as data:
        alpha = np.asarray(data[alpha_key], dtype=np.uint64).reshape(-1)
        beta = np.asarray(data[beta_key], dtype=np.uint64).reshape(-1)
    if len(alpha) != len(beta):
        raise ValueError("alpha/beta determinant arrays have different lengths")
    return [Determinant(int(a), int(b)) for a, b in zip(alpha, beta)]


def source_energy(source: Path) -> float:
    payload = json.loads((source / "result.json").read_text(encoding="utf-8"))
    value = payload.get("energy", payload.get("reported_energy_eh"))
    if value is None:
        value = payload.get("energies", {}).get("var")
    if value is None:
        raise ValueError("source result has no variational energy")
    return float(value)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-dir", required=True, type=Path)
    ap.add_argument("--selection", required=True, type=Path)
    ap.add_argument("--output-dir", required=True, type=Path)
    ap.add_argument("--tolerance", type=float, default=1e-8)
    args = ap.parse_args()

    started = time.perf_counter()
    started_utc = datetime.now(timezone.utc).isoformat()
    source = args.source_dir.resolve()
    selection_path = args.selection.resolve()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)

    inp = fcidump.read(str(source / "input.fcidump"), verbose=0)
    h1 = np.load(source / "final_h1.npy")
    eri = np.load(source / "final_eri.npy")
    norb = int(h1.shape[0])
    ecore = float(inp.get("ECORE", 0.0))
    parents = load_determinants(source / "determinants.npz", "alpha_bits", "beta_bits")
    if len(parents) != 53158:
        raise ValueError(f"expected 53158 certified parents, found {len(parents)}")
    selected = load_determinants(selection_path, "alpha", "beta")
    if not selected:
        raise ValueError("selection batch is empty")
    if len(set(parents)) != len(parents):
        raise ValueError("duplicate determinant in S0")
    if len(set(selected)) != len(selected):
        raise ValueError("duplicate determinant in selected batch")
    overlap = set(parents).intersection(selected)
    if overlap:
        raise ValueError(f"selected batch overlaps S0 by {len(overlap)} determinants")
    for det in parents + selected:
        det.validate(norb, (15, 15))
    basis = parents + selected
    if len(basis) != len(parents) + len(selected):
        raise ValueError("nested basis cardinality mismatch")

    hamiltonian_sha = sha256(source / "input.fcidump")
    s0_energy = source_energy(source)
    print(f"building nested Hamiltonian K={len(basis)}", flush=True)
    matrix = build_hamiltonian_matrix(basis, norb, h1, eri, ecore, nelec=(15, 15))
    if not np.allclose(matrix, matrix.T, atol=1e-12):
        raise ValueError("projected Hamiltonian is not Hermitian")
    print("strict diagonalization", flush=True)
    values, vectors = eigh(matrix, subset_by_index=[0, 0], driver="evr", check_finite=False, overwrite_a=True)
    energy = float(values[0])
    coefficients = np.asarray(vectors[:, 0], dtype=np.float64)
    norm = float(np.vdot(coefficients, coefficients).real)
    residual = float(np.linalg.norm(matrix @ coefficients - energy * coefficients))
    rayleigh = float(np.vdot(coefficients, matrix @ coefficients).real / np.vdot(coefficients, coefficients).real)
    monotonicity_delta = energy - s0_energy
    status = "PASS" if residual <= args.tolerance and monotonicity_delta <= 1e-8 else "FAIL_SCIENTIFIC"

    state_path = output / "S1_STATE.npz"
    np.savez_compressed(
        state_path,
        alpha=np.asarray([d.alpha for d in basis], dtype=np.uint64),
        beta=np.asarray([d.beta for d in basis], dtype=np.uint64),
        coefficients=coefficients,
        energy_eh=np.asarray(energy, dtype=np.float64),
        residual_norm=np.asarray(residual, dtype=np.float64),
        source_basis_size=np.asarray(len(parents), dtype=np.int64),
        batch_size=np.asarray(len(selected), dtype=np.int64),
    )
    summary = {
        "status": status,
        "method": "2Fe OO-ARSCI first nested expansion",
        "orbital_epoch": "ORBITAL_EPOCH_1_ORBOPT",
        "source_basis_size": len(parents),
        "selected_batch_size": len(selected),
        "nested_basis_size": len(basis),
        "sector": [15, 15],
        "norb": norb,
        "s0_energy_eh": s0_energy,
        "s1_energy_eh": energy,
        "delta_s1_minus_s0_eh": monotonicity_delta,
        "gain_mha": (s0_energy - energy) * 1000.0,
        "rayleigh_replay_eh": rayleigh,
        "rayleigh_error_eh": rayleigh - energy,
        "coefficient_norm": norm,
        "residual_norm": residual,
        "residual_tolerance": args.tolerance,
        "variational": True,
        "basis_hash": basis_hash(basis),
        "selection_sha256": sha256(selection_path),
        "fcidump_sha256": hamiltonian_sha,
        "execution_sha": git_head(),
        "started_utc": started_utc,
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "wall_seconds": time.perf_counter() - started,
        "platform": platform.platform(),
        "selection_path": str(selection_path),
        "state_path": str(state_path),
        "provider_calls": 0,
        "emulator_hqc": 0,
        "physical_hqc": 0,
    }
    (output / "S1_CERTIFICATE.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    manifest = {
        "job": "2fe_nested_strict_expansion",
        "execution_sha": git_head(),
        "command": sys.argv,
        "started_utc": started_utc,
        "completed_utc": summary["completed_utc"],
        "completion_status": status,
        "source_basis_hash": basis_hash(parents),
        "basis_hash": summary["basis_hash"],
        "hamiltonian_sha256": hamiltonian_sha,
        "selection_sha256": summary["selection_sha256"],
        "output_state_sha256": sha256(state_path),
        "wall_seconds": summary["wall_seconds"],
        "resource_ledger": {"provider_calls": 0, "emulator_hqc": 0, "physical_hqc": 0},
    }
    (output / "RUN_MANIFEST.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2), flush=True)
    return 0 if status == "PASS" else 3


if __name__ == "__main__":
    raise SystemExit(main())
