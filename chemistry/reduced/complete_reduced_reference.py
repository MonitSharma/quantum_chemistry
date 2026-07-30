"""Add active-RHF, CCSD amplitudes, and FCI references to a reduced N2 package."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from pyscf import ao2mo, cc, fci

from downfold import _fake_mf


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--max-memory-mb", type=int, default=20_000)
    parser.add_argument("--ccsd-max-cycle", type=int, default=200)
    parser.add_argument("--allow-unconverged-ccsd", action="store_true")
    return parser.parse_args()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def atomic_npz(path: Path, **arrays) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(
        prefix=f".{path.stem}.", suffix=".npz", dir=path.parent
    )
    os.close(descriptor)
    try:
        np.savez_compressed(temporary, **arrays)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def atomic_json(path: Path, payload: dict) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def main() -> None:
    args = parse_args()
    source = args.input.expanduser().resolve()
    output = args.output.expanduser().resolve()
    source_report_path = source.with_suffix(".json")
    source_report = None
    if source_report_path.is_file():
        source_report = json.loads(source_report_path.read_text(encoding="utf-8"))
        recorded_hash = source_report.get("artifact_sha256")
        if recorded_hash is not None and recorded_hash != sha256_file(source):
            raise RuntimeError(
                f"Source provenance hash does not match {source}: "
                f"{recorded_hash} != {sha256_file(source)}"
            )
    with np.load(source, allow_pickle=False) as archive:
        required = {"h1e", "eri", "ecore", "norb", "nelec"}
        missing = sorted(required.difference(archive.files))
        if missing:
            raise RuntimeError(f"{source} is missing {missing}")
        original = {name: archive[name] for name in archive.files}
    norb = int(original["norb"])
    nelec = tuple(map(int, np.asarray(original["nelec"]).tolist()))
    if nelec[0] != nelec[1]:
        raise RuntimeError("Current reference builder requires a closed-shell package")
    h1e = np.asarray(original["h1e"])
    eri = np.asarray(original["eri"])
    ecore = float(original["ecore"])

    mf = _fake_mf(h1e, eri, norb, sum(nelec))
    mf.max_memory = args.max_memory_mb
    if not mf.converged:
        raise RuntimeError("Active-space RHF did not converge")
    coefficients = np.asarray(mf.mo_coeff)
    h1_mo = coefficients.T @ h1e @ coefficients
    eri_mo = ao2mo.restore(1, ao2mo.kernel(mf._eri, coefficients), norb)

    coupled_cluster = cc.CCSD(mf)
    coupled_cluster.max_memory = args.max_memory_mb
    coupled_cluster.max_cycle = args.ccsd_max_cycle
    coupled_cluster.kernel()
    if not coupled_cluster.converged and not args.allow_unconverged_ccsd:
        raise RuntimeError("Active-space CCSD did not converge")
    fci_solver = fci.FCI(mf)
    fci_solver.max_memory = args.max_memory_mb
    e_fci, _ = fci_solver.kernel()

    arrays = {
        **original,
        "h1e": h1_mo,
        "eri": eri_mo,
        "ecore": np.asarray(ecore),
        "e_hf": np.asarray(float(mf.e_tot + ecore)),
        "e_ccsd": np.asarray(float(coupled_cluster.e_tot + ecore)),
        "e_fci": np.asarray(float(e_fci + ecore)),
        "t1": np.asarray(coupled_cluster.t1),
        "t2": np.asarray(coupled_cluster.t2),
        "active_rhf_rotation": coefficients,
    }
    atomic_npz(output, **arrays)
    report = {
        "schema_version": 1,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source": str(source),
        "source_sha256": sha256_file(source),
        "source_report": (
            str(source_report_path) if source_report is not None else None
        ),
        "source_report_sha256": (
            sha256_file(source_report_path) if source_report is not None else None
        ),
        "source_provenance": source_report,
        "output": str(output),
        "output_sha256": sha256_file(output),
        "norb": norb,
        "nelec": list(nelec),
        "basis": "active-RHF rotation of the source basis-labelled Hamiltonian",
        "e_hf": float(arrays["e_hf"]),
        "e_ccsd": float(arrays["e_ccsd"]),
        "e_fci": float(arrays["e_fci"]),
        "ccsd_converged": bool(coupled_cluster.converged),
        "ccsd_energy_certified": bool(coupled_cluster.converged),
        "ccsd_status": (
            "converged_reference"
            if coupled_cluster.converged
            else "unconverged_diagnostic_only"
        ),
        "ccsd_max_cycle": int(args.ccsd_max_cycle),
        "ccsd_amplitudes_usable_as_uncertified_seed": bool(
            coupled_cluster.converged or args.allow_unconverged_ccsd
        ),
        "contains_fci_reference": True,
        "contains_ccsd_seed": bool(
            coupled_cluster.converged or args.allow_unconverged_ccsd
        ),
        "rhf_converged": bool(mf.converged),
    }
    atomic_json(output.with_suffix(".json"), report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
