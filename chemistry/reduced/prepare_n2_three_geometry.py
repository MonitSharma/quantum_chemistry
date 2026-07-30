"""Prepare provenance-rich N2 reduced Hamiltonians at R=1.1, 1.5 and 3.0 A.

R=3.0 may additionally use natural orbitals derived from its retained DMRG MPS.
The other geometries remain explicitly ``canonical_frontier`` until their own
geometry-specific density matrices exist.  Natural orbitals are never copied
between geometries.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

WORKSPACE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(WORKSPACE / "chemistry" / "reduced"))

from orbital_basis import (
    compose_dmrg_ordering,
    frontier_partition,
    frozen_core_reduce,
    rotate_spatial_integrals,
    sha256_file,
)

GEOMETRIES = {1.1: "1-10", 1.5: "1-50", 3.0: "3-00"}
SPACES = {"16q": (8, 8), "24q": (12, 12), "28q": (14, 14)}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fcidump-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--sizes", nargs="+", choices=tuple(SPACES), default=list(SPACES))
    parser.add_argument(
        "--r3-result-json",
        type=Path,
        help="R=3.0 result.json recording the DMRG site permutation and FCIDUMP hash",
    )
    parser.add_argument(
        "--r3-natural-orbitals",
        type=Path,
        help="R=3.0 natural_orbital_coefficients.npy in DMRG site order",
    )
    parser.add_argument(
        "--r3-natural-occupations",
        type=Path,
        help="R=3.0 natural_occupations.json (required with natural orbitals)",
    )
    parser.add_argument(
        "--manifest-only",
        action="store_true",
        help="Discover and hash inputs without loading PySCF or writing reduced NPZs",
    )
    return parser.parse_args()


def read_fcidump(path: Path) -> tuple[np.ndarray, np.ndarray, float, int, int]:
    try:
        from pyscf import ao2mo
        from pyscf.tools import fcidump
    except ImportError as exc:
        raise RuntimeError("PySCF is required unless --manifest-only is used") from exc
    data = fcidump.read(str(path))
    norb = int(data["NORB"])
    return (
        np.asarray(data["H1"]),
        ao2mo.restore(1, np.asarray(data["H2"]), norb),
        float(data["ECORE"]),
        norb,
        int(data["NELEC"]),
    )


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(path)


def natural_orbital_inputs(args: argparse.Namespace, r3_fcidump: Path) -> tuple[np.ndarray, np.ndarray, dict] | None:
    provided = (
        args.r3_result_json,
        args.r3_natural_orbitals,
        args.r3_natural_occupations,
    )
    if not any(provided):
        return None
    if not all(provided):
        raise ValueError("All three R=3.0 natural-orbital arguments must be supplied together")
    metadata = json.loads(args.r3_result_json.read_text(encoding="utf-8"))
    actual_hash = sha256_file(r3_fcidump)
    if metadata.get("fcidump_sha256") != actual_hash:
        raise RuntimeError("R=3.0 result.json does not match the discovered FCIDUMP")
    site_coeff = np.load(args.r3_natural_orbitals)
    coefficients = compose_dmrg_ordering(site_coeff, metadata.get("ordering_indices"))
    occupations_payload = json.loads(args.r3_natural_occupations.read_text(encoding="utf-8"))
    occupations = np.asarray(occupations_payload["natural_occupations"], dtype=float)
    if occupations.shape != (coefficients.shape[0],):
        raise ValueError("Natural occupations and coefficient dimensions differ")
    provenance = {
        "source_result_json": str(args.r3_result_json.resolve()),
        "source_result_config_hash": metadata.get("config_hash"),
        "natural_orbitals_path": str(args.r3_natural_orbitals.resolve()),
        "natural_orbitals_sha256": sha256_file(args.r3_natural_orbitals),
        "natural_occupations_path": str(args.r3_natural_occupations.resolve()),
        "natural_occupations_sha256": sha256_file(args.r3_natural_occupations),
        "dmrg_ordering_indices": metadata.get("ordering_indices"),
        "dmrg_converged": bool(metadata.get("converged", False)),
        "diagnostic_warning": (
            None
            if metadata.get("converged")
            else "Natural orbitals derive from a completed top-M MPS that did not pass the strict convergence gate."
        ),
    }
    return coefficients, occupations, provenance


def save_reduction(
    destination: Path,
    h1: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    nelec: int,
    ncas: int,
    nelecas: int,
    source: dict,
) -> dict:
    core, active = frontier_partition(nelec, ncas, nelecas, h1.shape[0])
    h1e, erie, ecore_eff = frozen_core_reduce(h1, eri, ecore, core, active)
    np.savez_compressed(
        destination,
        h1e=h1e,
        eri=erie,
        ecore=ecore_eff,
        norb=ncas,
        nelec=np.asarray((nelecas // 2, nelecas // 2), dtype=int),
        core_indices=np.asarray(core, dtype=int),
        active_indices=np.asarray(active, dtype=int),
    )
    report = {
        **source,
        "artifact_path": str(destination.resolve()),
        "artifact_sha256": sha256_file(destination),
        "norb": ncas,
        "nelec": [nelecas // 2, nelecas // 2],
        "qubits": 2 * ncas,
        "core_indices_in_basis": core,
        "active_indices_in_basis": active,
        "ecore_effective": ecore_eff,
        "contains_fci_reference": False,
        "contains_ccsd_seed": False,
    }
    write_json(destination.with_suffix(".json"), report)
    return report


def main() -> None:
    args = parse_args()
    fcidump_dir = args.fcidump_dir.expanduser().resolve()
    out_dir = args.out_dir.expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    points: dict[float, Path] = {}
    for bond, token in GEOMETRIES.items():
        path = fcidump_dir / f"n2_{token}_14e_28o.fcidump"
        if not path.is_file():
            raise FileNotFoundError(path)
        points[bond] = path

    natural = natural_orbital_inputs(args, points[3.0])
    manifest: dict = {
        "schema_version": 1,
        "scientific_scope": (
            "Geometry-specific reduced Hamiltonian inputs. Natural orbitals are used only "
            "at R=3.0 A because no natural-orbital data were supplied for R=1.1 or 1.5 A."
        ),
        "geometries": {},
    }
    for bond, fcidump_path in points.items():
        point = {
            "bond_length_angstrom": bond,
            "fcidump_path": str(fcidump_path),
            "fcidump_sha256": sha256_file(fcidump_path),
            "basis_variants": {},
        }
        if args.manifest_only:
            point["basis_variants"]["canonical_frontier"] = {
                "status": "planned",
                "basis": "original tracker FCIDUMP orbitals",
            }
            if bond == 3.0 and natural is not None:
                point["basis_variants"]["dmrg_natural_frontier"] = {
                    "status": "planned",
                    "basis": "R=3.0 retained-MPS natural orbitals mapped from DMRG site order",
                    **natural[2],
                }
            manifest["geometries"][str(bond)] = point
            continue

        h1, eri, ecore, norb, nelec = read_fcidump(fcidump_path)
        if norb != 28 or nelec != 14:
            raise RuntimeError(f"Unexpected N2 FCIDUMP dimensions at R={bond}: {nelec}e/{norb}o")
        basis_jobs = [
            (
                "canonical_frontier",
                h1,
                eri,
                {
                    "basis": "original tracker FCIDUMP orbitals",
                    "basis_selection": "contiguous frontier window after occupation-ordered frozen core",
                    "basis_is_geometry_specific": True,
                },
            )
        ]
        if bond == 3.0 and natural is not None:
            coefficients, occupations, provenance = natural
            h1_no, eri_no = rotate_spatial_integrals(h1, eri, coefficients)
            basis_jobs.append(
                (
                    "dmrg_natural_frontier",
                    h1_no,
                    eri_no,
                    {
                        "basis": "natural orbitals from the R=3.0 retained DMRG MPS",
                        "basis_selection": "frontier window in descending natural-occupation order",
                        "basis_is_geometry_specific": True,
                        "natural_occupations": occupations.tolist(),
                        **provenance,
                    },
                )
            )
        for basis_name, basis_h1, basis_eri, provenance in basis_jobs:
            reports = {}
            for size in args.sizes:
                ncas, nelecas = SPACES[size]
                destination = out_dir / f"R{bond:.1f}" / basis_name / f"n2_{size}.npz"
                destination.parent.mkdir(parents=True, exist_ok=True)
                reports[size] = save_reduction(
                    destination,
                    basis_h1,
                    basis_eri,
                    ecore,
                    nelec,
                    ncas,
                    nelecas,
                    {
                        "bond_length_angstrom": bond,
                        "source_fcidump": str(fcidump_path),
                        "source_fcidump_sha256": point["fcidump_sha256"],
                        "basis_variant": basis_name,
                        **provenance,
                    },
                )
            point["basis_variants"][basis_name] = {"status": "materialized", "spaces": reports}
        manifest["geometries"][str(bond)] = point
    write_json(out_dir / "THREE_GEOMETRY_INPUTS.json", manifest)
    print(f"Prepared campaign manifest: {out_dir / 'THREE_GEOMETRY_INPUTS.json'}")


if __name__ == "__main__":
    main()
