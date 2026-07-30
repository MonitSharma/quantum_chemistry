"""Evaluate retained full-space N2 MPS samples in nested SQD subspaces.

The expanded SU(2) MPS samples are determinants of the full CAS(14e,28o)
FCIDUMP (56 spin orbitals).  They must never be evaluated with a reduced
``n2_28q.npz`` Hamiltonian, whose 28 qubits represent only 14 spatial orbitals.
The reported HCI difference is an independent comparison reference, not an
exact error or a claim that HCI used this precise integral file.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import resource
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from pyscf import ao2mo
from pyscf.tools import fcidump

import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "chemistry" / "sqd"))

from sqd_core import qiskit_sqd_energy

DEFAULT_HCI_REFERENCE_HA = -108.9614962


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fcidump", type=Path, required=True)
    parser.add_argument("--samples", type=Path, required=True)
    parser.add_argument(
        "--samples-report",
        type=Path,
        help="Expansion JSON used to validate source/output hashes",
    )
    parser.add_argument(
        "--prefixes",
        type=int,
        nargs="+",
        default=[100, 500, 1_000, 2_000, 5_000, 10_000],
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--reference-energy",
        type=float,
        default=DEFAULT_HCI_REFERENCE_HA,
    )
    parser.add_argument(
        "--reference-label",
        default="independent tracker HCI comparison reference",
    )
    parser.add_argument(
        "--max-cartesian-dimension",
        type=int,
        default=200_000,
        help="Fail before diagonalization if a prefix exceeds this dimension",
    )
    return parser.parse_args()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def atomic_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def load_full_fcidump(path: Path) -> dict:
    data = fcidump.read(str(path), verbose=False)
    norb = int(data["NORB"])
    nelec = int(data["NELEC"])
    ms2 = int(data["MS2"])
    if norb != 28 or nelec != 14 or ms2 != 0:
        raise RuntimeError(
            "Retained N2 MPS baseline requires the singlet 14e/28o FCIDUMP; "
            f"received {nelec}e/{norb}o with 2Sz={ms2}"
        )
    return {
        "h1e": np.asarray(data["H1"], dtype=float),
        "eri": ao2mo.restore(1, np.asarray(data["H2"]), norb),
        "ecore": float(data["ECORE"]),
        "norb": norb,
        "nelec": (nelec // 2, nelec // 2),
        "ms2": ms2,
    }


def validate_samples(
    alpha: np.ndarray, beta: np.ndarray, norb: int, nelec: tuple[int, int]
) -> None:
    if alpha.shape != beta.shape or alpha.ndim != 1:
        raise ValueError("sampled alpha/beta strings must be equal-length vectors")
    if not np.issubdtype(alpha.dtype, np.integer) or not np.issubdtype(
        beta.dtype, np.integer
    ):
        raise TypeError("sampled determinant strings must be integers")
    limit = 1 << norb
    if np.any(alpha >= limit) or np.any(beta >= limit):
        raise RuntimeError(
            f"sample strings contain occupations beyond {norb} spatial orbitals"
        )
    alpha_counts = np.fromiter(
        (int(value).bit_count() for value in alpha),
        dtype=np.int16,
        count=len(alpha),
    )
    beta_counts = np.fromiter(
        (int(value).bit_count() for value in beta),
        dtype=np.int16,
        count=len(beta),
    )
    if np.any(alpha_counts != nelec[0]) or np.any(beta_counts != nelec[1]):
        raise RuntimeError(
            "expanded MPS samples do not remain in the required 7-alpha/7-beta sector"
        )


def validate_samples_report(
    path: Path | None, samples_path: Path, samples_sha256: str
) -> dict | None:
    if path is None:
        return None
    report = json.loads(path.read_text(encoding="utf-8"))
    if report.get("output_sha256") != samples_sha256:
        raise RuntimeError("samples expansion report does not match samples SHA-256")
    if Path(report["output"]).resolve() != samples_path:
        raise RuntimeError("samples expansion report points at a different output")
    if report.get("source_symmetry", "").upper() != "SU2":
        raise RuntimeError("samples report is not a retained SU2 MPS expansion")
    return {
        "path": str(path),
        "sha256": sha256_file(path),
        "source_result_json": report.get("source_result_json"),
        "source_result_sha256": report.get("source_result_sha256"),
        "source_csf_sha256": report.get("source_csf_sha256"),
        "captured_determinant_weight": report.get("captured_determinant_weight"),
        "occupation_validation_max_abs_error": report.get(
            "occupation_validation_max_abs_error"
        ),
        "sampling_seed": report.get("sampling_seed"),
    }


def write_markdown(path: Path, payload: dict) -> None:
    lines = [
        "# Retained-MPS classical sampling baseline",
        "",
        "The expanded determinant samples and Hamiltonian both use the full "
        "CAS(14e,28o), corresponding to 56 spin orbitals/qubits.",
        "",
        f"Reference: `{payload['comparison_reference']['energy_Ha']:.7f} Ha` "
        f"({payload['comparison_reference']['label']}). This is an independent "
        "comparison reference, not an exact error for the canonical FCIDUMP.",
        "",
        "| Samples | Joint | Alpha × beta | Energy (Ha) | Δ vs HCI (mHa) | "
        "Diagonalization (s) | Peak RSS (GiB) |",
        "|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in payload["rows"]:
        lines.append(
            f"| {row['samples']} | {row['unique_joint_determinants']} | "
            f"{row['n_unique_alpha']} × {row['n_unique_beta']} = "
            f"{row['cartesian_subspace_dimension']} | {row['energy_Ha']:.9f} | "
            f"{row['difference_vs_reference_mHa']:.3f} | "
            f"{row['diagonalization_seconds']:.3f} | "
            f"{row['process_peak_rss_gib']:.3f} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    args = parse_args()
    fcidump_path = args.fcidump.expanduser().resolve()
    samples_path = args.samples.expanduser().resolve()
    report_path = (
        args.samples_report.expanduser().resolve()
        if args.samples_report
        else None
    )
    output_path = args.output.expanduser().resolve()
    markdown_path = output_path.with_suffix(".md")

    fcidump_sha = sha256_file(fcidump_path)
    samples_sha = sha256_file(samples_path)
    system = load_full_fcidump(fcidump_path)
    with np.load(samples_path, allow_pickle=False) as archive:
        required = {"sampled_alpha_strings", "sampled_beta_strings"}
        missing = required.difference(archive.files)
        if missing:
            raise RuntimeError(f"samples archive is missing {sorted(missing)}")
        sampled_alpha = np.asarray(archive["sampled_alpha_strings"], dtype=np.uint64)
        sampled_beta = np.asarray(archive["sampled_beta_strings"], dtype=np.uint64)
    validate_samples(
        sampled_alpha, sampled_beta, system["norb"], system["nelec"]
    )
    sample_report = validate_samples_report(report_path, samples_path, samples_sha)

    prefixes = sorted(set(args.prefixes))
    if not prefixes or prefixes[0] < 1 or prefixes[-1] > len(sampled_alpha):
        raise ValueError(
            f"prefixes must lie in [1, {len(sampled_alpha)}], got {prefixes}"
        )
    if args.max_cartesian_dimension < 1:
        raise ValueError("--max-cartesian-dimension must be positive")

    identity = {
        "fcidump_sha256": fcidump_sha,
        "samples_sha256": samples_sha,
        "reference_energy_Ha": float(args.reference_energy),
        "max_cartesian_dimension": args.max_cartesian_dimension,
    }
    payload = {
        "schema_version": 2,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "driver_path": str(Path(__file__).resolve()),
        "driver_sha256": sha256_file(Path(__file__).resolve()),
        "fcidump_path": str(fcidump_path),
        "fcidump_sha256": fcidump_sha,
        "samples_path": str(samples_path),
        "samples_sha256": samples_sha,
        "samples_report": sample_report,
        "n_spatial_orbitals": system["norb"],
        "n_spin_orbitals_or_qubits": 2 * system["norb"],
        "nelec": list(system["nelec"]),
        "ecore_Ha": system["ecore"],
        "method": "retained-DMRG-MPS SU2-to-Sz determinant samples",
        "solver": "qiskit-addon-sqd Cartesian alpha/beta solve_fermion",
        "solver_space": (
            "Cartesian product of unique alpha and beta strings in each nested "
            "sample prefix; unique observed joint determinants also reported"
        ),
        "comparison_reference": {
            "energy_Ha": float(args.reference_energy),
            "label": args.reference_label,
            "relationship_to_fcidump": (
                "independent comparison reference; not asserted as an exact "
                "eigenvalue of this canonical FCIDUMP"
            ),
        },
        "identity": identity,
        "rows": [],
    }
    if output_path.is_file():
        existing = json.loads(output_path.read_text(encoding="utf-8"))
        existing_identity = dict(existing.get("identity", {}))
        # Schema-v2 preview files included the requested prefixes in identity.
        # They are nested and safe to extend without invalidating completed rows.
        existing_identity.pop("prefixes", None)
        if existing_identity != identity:
            raise RuntimeError("existing output identity differs; choose a new output")
        existing["identity"] = identity
        existing["driver_sha256"] = sha256_file(Path(__file__).resolve())
        payload = existing
    completed = {int(row["samples"]) for row in payload["rows"]}

    for prefix in prefixes:
        if prefix in completed:
            print(f"resume: prefix {prefix} already complete", flush=True)
            continue
        alpha_prefix = sampled_alpha[:prefix]
        beta_prefix = sampled_beta[:prefix]
        alpha = np.unique(alpha_prefix)
        beta = np.unique(beta_prefix)
        joint = np.unique(np.column_stack((alpha_prefix, beta_prefix)), axis=0)
        dimension = int(len(alpha) * len(beta))
        if dimension > args.max_cartesian_dimension:
            raise MemoryError(
                f"prefix {prefix} has Cartesian dimension {dimension}, exceeding "
                f"the configured ceiling {args.max_cartesian_dimension}"
            )
        started = time.perf_counter()
        energy = qiskit_sqd_energy(
            system["h1e"],
            system["eri"],
            system["norb"],
            system["nelec"],
            alpha,
            beta,
            ecore=system["ecore"],
        )
        row = {
            "samples": int(prefix),
            "unique_joint_determinants": int(len(joint)),
            "n_unique_alpha": int(len(alpha)),
            "n_unique_beta": int(len(beta)),
            "cartesian_subspace_dimension": dimension,
            "energy_Ha": float(energy),
            "difference_vs_reference_mHa": float(
                (energy - args.reference_energy) * 1000.0
            ),
            "diagonalization_seconds": float(time.perf_counter() - started),
            "process_peak_rss_gib": float(
                resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024**2
            ),
        }
        payload["rows"].append(row)
        payload["rows"].sort(key=lambda item: item["samples"])
        payload["updated_utc"] = datetime.now(timezone.utc).isoformat()
        atomic_json(output_path, payload)
        write_markdown(markdown_path, payload)
        print(json.dumps(row), flush=True)

    write_markdown(markdown_path, payload)
    print(output_path)
    print(markdown_path)


if __name__ == "__main__":
    main()
