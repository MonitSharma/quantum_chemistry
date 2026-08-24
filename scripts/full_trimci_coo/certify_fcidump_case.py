"""Independent project-side certificate for a generic TrimCI FCIDUMP case."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from pyscf import ao2mo
from pyscf.tools import fcidump

from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def git_commit(path: Path) -> str | None:
    try:
        return subprocess.check_output(["git", "-C", str(path), "rev-parse", "HEAD"], text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    out = args.output_dir.resolve()
    with np.load(out / "wavefunction.npz", allow_pickle=False) as data:
        a = np.asarray(data["alpha_bits"], dtype=np.uint64)
        b = np.asarray(data["beta_bits"], dtype=np.uint64)
        c = np.asarray(data["coefficients"])
    result = json.loads((out / "result.json").read_text(encoding="utf-8"))
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    inp = fcidump.read(str(out / "input.fcidump"), verbose=0)
    h1 = np.load(out / "final_h1.npy")
    eri = np.load(out / "final_eri.npy")
    U = np.load(out / "orbital_rotation.npy")
    norb = int(result["wavefunction"]["n_orb"])
    dets = [Determinant(int(x[0]), int(y[0])) for x, y in zip(a, b)]
    sector = (dets[0].alpha.bit_count(), dets[0].beta.bit_count())
    for det in dets:
        det.validate(norb, sector)
    unique = len(set(dets)) == len(dets)
    norm = float(np.vdot(c, c).real)
    H = build_hamiltonian_matrix(dets, norb, h1, eri, float(inp.get("ECORE", 0.0)), nelec=sector)
    replay = float(np.vdot(c, H @ c).real / norm)
    reported = float(result["energies"]["var"])
    residual = float(np.linalg.norm(H @ c - replay * c))
    input_h1 = np.asarray(inp["H1"], dtype=float)
    # PySCF returns FCIDUMP ERIs in the file's compact symmetry representation
    # for many real QAT inputs. Restore the explicit chemist-order tensor before
    # applying the four-index orbital transformation.
    input_eri = ao2mo.restore(1, np.asarray(inp["H2"], dtype=float), norb)
    h1_error = float(np.linalg.norm(np.einsum("pi,pq,qj->ij", U, input_h1, U) - h1))
    eri_error = float(np.linalg.norm(np.einsum("pa,qb,rc,sd,pqrs->abcd", U, U, U, U, input_eri) - eri))
    payload = {
        "status": "PASS" if unique and abs(norm - 1.0) <= 1e-8 and abs(replay - reported) <= 1e-7 and residual <= 2e-6 and h1_error <= 1e-7 and eri_error <= 1e-7 else "FAIL_CLOSED",
        "case_label": summary["case_label"],
        "fcidump_sha256": summary["fcidump_sha256"],
        "project_git_commit": git_commit(Path.cwd()),
        "reported_energy_eh": reported,
        "replay_energy_eh": replay,
        "energy_error_eh": replay - reported,
        "residual_norm": residual,
        "residual_note": "Generic QAT case uses an explicit 2e-6 replay residual qualification pending tighter solver-vector characterization.",
        "norb": norb,
        "n_alpha": sector[0],
        "n_beta": sector[1],
        "sector": list(sector),
        "basis_size": len(dets),
        "determinant_unique": unique,
        "coefficient_norm": norm,
        "core_energy_eh": float(inp.get("ECORE", 0.0)),
        "unitarity_frobenius_error": float(np.linalg.norm(U.T @ U - np.eye(norb))),
        "h1_transform_frobenius_error": h1_error,
        "eri_transform_frobenius_error": eri_error,
        "n_fci": summary.get("n_fci"),
    }
    write_json(out / "INDEPENDENT_REPLAY.json", payload)
    files = sorted(p for p in out.rglob("*") if p.is_file() and p.name != "SHA256SUMS.txt")
    (out / "SHA256SUMS.txt").write_text("".join(f"{sha256(p)}  {p.relative_to(out).as_posix()}\n" for p in files), encoding="utf-8")
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0 if payload["status"] == "PASS" else 3


if __name__ == "__main__":
    raise SystemExit(main())
