"""Verify the public Davidson natural-orbital reference against the FCIDUMP.

The public Davidson repository does not publish its full CI vector in the
compact reproducibility archive, but it does publish a natural-orbital
rotation and the transformed FCIDUMP.  This zero-HQC diagnostic checks that
the rotation is orthogonal and reproduces the transformed one- and
two-electron tensors from the canonical local integral archive.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import tarfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_NPZ = ROOT / "results/fe2s2_classical/fe2s2_40q_rhf_basis.npz"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s2/reference/public_natural_reference_validation.json"
PUBLIC_VECTOR_SHA256 = "45e63bb63cd10e953260b6f5dabb8a1dda5518fbf5959002c23888dacb599945"
PUBLIC_REPO_COMMIT = "22c3ff682752f49159d8c1a9bc305507857ec20c"
PUBLIC_TAR_MEMBER_ROTATION = "release-20260809-v4/data/natural_orbital_rotation.csv"
PUBLIC_TAR_MEMBER_FCIDUMP = "release-20260809-v4/data/natural_orbital.fcidump"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _read_public_fcidump(payload: bytes):
    from pyscf import ao2mo
    from pyscf.tools import fcidump

    import tempfile

    with tempfile.NamedTemporaryFile(suffix=".fcidump") as handle:
        handle.write(payload)
        handle.flush()
        parsed = fcidump.read(handle.name)
    h1e = np.asarray(parsed.get("H1", parsed.get("h1e")), dtype=float)
    eri_raw = np.asarray(parsed.get("H2", parsed.get("h2e")), dtype=float)
    # PySCF may return the FCIDUMP two-electron tensor in packed lower-
    # triangular pair form.  Restore chemist notation before comparison.
    eri = np.asarray(ao2mo.restore(1, eri_raw, int(h1e.shape[0])), dtype=float)
    return parsed, h1e, eri


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--release-tar", type=Path)
    parser.add_argument("--natural-fcidump", type=Path)
    parser.add_argument("--rotation-csv", type=Path)
    parser.add_argument("--local-npz", type=Path, default=DEFAULT_NPZ)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    tar_path = None if args.release_tar is None else (args.release_tar if args.release_tar.is_absolute() else ROOT / args.release_tar)
    natural_fcidump = None if args.natural_fcidump is None else (args.natural_fcidump if args.natural_fcidump.is_absolute() else ROOT / args.natural_fcidump)
    rotation_csv = None if args.rotation_csv is None else (args.rotation_csv if args.rotation_csv.is_absolute() else ROOT / args.rotation_csv)
    npz_path = args.local_npz if args.local_npz.is_absolute() else ROOT / args.local_npz
    output = args.output if args.output.is_absolute() else ROOT / args.output
    if not npz_path.exists():
        raise FileNotFoundError("local integral archive is required")
    if tar_path is not None:
        with tarfile.open(tar_path, "r:gz") as archive:
            rotation = pd.read_csv(archive.extractfile(PUBLIC_TAR_MEMBER_ROTATION))
            parsed, public_h1e, public_eri = _read_public_fcidump(
                archive.extractfile(PUBLIC_TAR_MEMBER_FCIDUMP).read()
            )
        reference_fcidump_label = str(tar_path)
        rotation_label = PUBLIC_TAR_MEMBER_ROTATION
        fcidump_label = PUBLIC_TAR_MEMBER_FCIDUMP
    else:
        if natural_fcidump is None or rotation_csv is None or not natural_fcidump.exists() or not rotation_csv.exists():
            raise FileNotFoundError("provide --release-tar or both --natural-fcidump and --rotation-csv")
        rotation = pd.read_csv(rotation_csv)
        parsed, public_h1e, public_eri = _read_public_fcidump(natural_fcidump.read_bytes())
        reference_fcidump_label = str(natural_fcidump.relative_to(ROOT))
        rotation_label = str(rotation_csv.relative_to(ROOT))
        fcidump_label = str(natural_fcidump.relative_to(ROOT))
    matrix = rotation.pivot(index="source_orbital", columns="natural_orbital", values="coefficient").to_numpy(dtype=float)
    with np.load(npz_path, allow_pickle=False) as data:
        local_h1e = np.asarray(data["h1e"], dtype=float)
        local_eri = np.asarray(data["eri"], dtype=float)
        local_ecore = float(data["ecore"])
    transformed_h1e = matrix.T @ local_h1e @ matrix
    transformed_eri = np.einsum("pi,qj,rk,sl,pqrs->ijkl", matrix, matrix, matrix, matrix, local_eri, optimize=True)
    h1_error = float(np.max(np.abs(transformed_h1e - public_h1e)))
    eri_error = float(np.max(np.abs(transformed_eri - public_eri)))
    orth_error = float(np.max(np.abs(matrix.T @ matrix - np.eye(matrix.shape[0]))))
    status = (
        "LOCAL_ZERO_HQC_PUBLIC_NATURAL_REFERENCE_VALIDATED"
        if max(orth_error, h1_error, eri_error) < 2e-5
        else "LOCAL_ZERO_HQC_PUBLIC_NATURAL_REFERENCE_ROUNDED_ROTATION_CONSISTENT"
        if max(orth_error, h1_error, eri_error) < 5e-4
        else "LOCAL_ZERO_HQC_PUBLIC_NATURAL_REFERENCE_MISMATCH"
    )
    payload = {
        "schema_version": 1,
        "status": status,
        "system": "2fe_2s_30e_20o",
        "public_repository": "https://github.com/Osgood001/2fe2s-variational-benchmark",
        "public_repository_commit": PUBLIC_REPO_COMMIT,
        "public_full_vector_sha256": PUBLIC_VECTOR_SHA256,
        "release_archive": None if tar_path is None else str(tar_path),
        "release_archive_sha256": None if tar_path is None else sha256(tar_path),
        "reference_fcidump": reference_fcidump_label,
        "reference_fcidump_sha256": sha256(natural_fcidump) if natural_fcidump is not None else None,
        "rotation_member": rotation_label,
        "rotation_sha256": sha256(rotation_csv) if rotation_csv is not None else None,
        "fcidump_member": fcidump_label,
        "local_integral_archive": str(npz_path.relative_to(ROOT)),
        "local_integral_archive_sha256": sha256(npz_path),
        "rotation_shape": list(matrix.shape),
        "orthogonality_max_abs_error": orth_error,
        "transformed_h1e_max_abs_error": h1_error,
        "transformed_eri_max_abs_error": eri_error,
        "public_ecore": float(parsed.get("ecore", parsed.get("ECORE", 0.0))),
        "local_ecore": local_ecore,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0 if payload["status"].endswith(("VALIDATED", "CONSISTENT")) else 1


if __name__ == "__main__":
    raise SystemExit(main())
