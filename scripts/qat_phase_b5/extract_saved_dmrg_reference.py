"""Extract diagnostics from an existing block2 MPS without rerunning DMRG.

This is deliberately a read-only analysis tool.  It loads a saved MPS tag,
exports RDM/entropy diagnostics when supported by the installed block2 build,
and records failures instead of silently treating a partial MPS as converged.
Run it inside the block2 environment, for example::

    python scripts/qat_phase_b5/extract_saved_dmrg_reference.py \
      --fcidump results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump \
      --scratch /home/monitsharma/fe2s2_dmrg_smoke_goal_20260727/2fe_2s_30e_20o/smoke_fiedler_seed1234/scratch \
      --out results/qat_phase_b5_2fe2s/dmrg

No provider or HQC operation is performed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
from pathlib import Path
from typing import Any

import numpy as np


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def write_array(path: Path, value: Any) -> dict[str, Any]:
    array = np.asarray(value)
    np.save(path, array)
    return {
        "path": str(path),
        "shape": list(array.shape),
        "dtype": str(array.dtype),
        "sha256": sha256_file(path),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fcidump", type=Path, required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--mps-tag", default="KET")
    parser.add_argument("--symmetry", choices=("SU2", "SZ"), default="SU2")
    parser.add_argument("--max-csf", type=int, default=10000)
    parser.add_argument(
        "--csf-cutoff",
        type=float,
        default=1e-4,
        help="Absolute CSF coefficient cutoff passed to block2 (default: 1e-4).",
    )
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--stack-mem-gb", type=float, default=8.0)
    parser.add_argument(
        "--source-status",
        default="PARTIAL_NON_CONVERGED_MPS",
        help="Recorded convergence status of the source MPS; this tool never promotes it to a converged reference.",
    )
    parser.add_argument(
        "--source-warning",
        action="append",
        default=[],
        help="Additional provenance warning to preserve in the extraction report.",
    )
    parser.add_argument(
        "--skip-observables",
        action="store_true",
        help="Skip one-/two-RDM and optional orbital diagnostics when only CSF coefficients are needed.",
    )
    args = parser.parse_args()

    fcidump = args.fcidump.expanduser().resolve()
    scratch = args.scratch.expanduser().resolve()
    out = args.out.expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    if not fcidump.is_file():
        raise FileNotFoundError(f"FCIDUMP not found: {fcidump}")
    if not scratch.is_dir():
        raise FileNotFoundError(f"MPS scratch directory not found: {scratch}")

    from pyblock2.driver.core import DMRGDriver, SymmetryTypes

    symmetry_type = SymmetryTypes.SU2 if args.symmetry == "SU2" else SymmetryTypes.SZ
    driver = DMRGDriver(
        scratch=str(scratch),
        symm_type=symmetry_type,
        n_threads=max(1, int(args.threads)),
        stack_mem=int(float(args.stack_mem_gb) * 1e9),
    )
    driver.read_fcidump(filename=str(fcidump), pg="c1", iprint=0)
    n_sites = int(driver.n_sites)
    h1e = np.asarray(driver.h1e)
    g2e = driver.unpack_g2e(driver.g2e, n_sites=n_sites)
    ordering = np.asarray(driver.orbital_reordering(h1e, g2e, method="fiedler"), dtype=int)
    h1e = h1e[np.ix_(ordering, ordering)]
    g2e = g2e[np.ix_(ordering, ordering, ordering, ordering)]
    driver.initialize_system(
        n_sites=n_sites,
        n_elec=int(driver.n_elec),
        spin=int(driver.spin),
        orb_sym=None,
    )
    ket = driver.load_mps(args.mps_tag, nroots=1)

    report: dict[str, Any] = {
        "schema_version": 1,
        "status": "PARTIAL_MPS_ANALYSIS",
        "source_fcidump": str(fcidump),
        "fcidump_sha256": sha256_file(fcidump),
        "scratch": str(scratch),
        "mps_tag": args.mps_tag,
        "symmetry": args.symmetry,
        "source_status": args.source_status,
        "n_sites": n_sites,
        "n_electrons": int(driver.n_elec),
        "two_s": int(driver.spin),
        "ordering_method": "fiedler",
        "ordering_indices": ordering.tolist(),
        "software": {
            "python": sys.version.replace("\n", " "),
            "platform": platform.platform(),
            "block2": "0.5.3 (environment-recorded)",
            "numpy": np.__version__,
        },
        "observables": {},
        "optional_diagnostics": {},
        "warnings": [
            "The source MPS is retained as a diagnostic and is not promoted to a converged target-state reference.",
            "Observables from this MPS are diagnostic and must not be promoted to a converged reference energy.",
        ] + [str(item) for item in args.source_warning],
    }

    if args.skip_observables:
        report["warnings"].append("RDM and optional orbital diagnostics were explicitly skipped.")
    else:
        try:
            one_pdm = np.asarray(driver.get_1pdm(ket, iprint=0))
            report["observables"]["one_pdm"] = write_array(out / "one_pdm.npy", one_pdm)
        except Exception as exc:  # pragma: no cover - depends on block2 symmetry bindings
            report["warnings"].append(f"one_pdm extraction failed: {exc!r}")
        try:
            two_pdm = np.asarray(driver.get_2pdm(ket, iprint=0))
            report["observables"]["two_pdm"] = write_array(out / "two_pdm.npy", two_pdm)
        except Exception as exc:  # pragma: no cover - depends on block2 build
            report["warnings"].append(f"two_pdm extraction failed: {exc!r}")

        try:
            entropies = np.asarray(driver.get_orbital_entropies_use_npdm(ket, orb_type=1, iprint=0))
            report["optional_diagnostics"]["single_orbital_entropies"] = write_array(
                out / "single_orbital_entropies.npy", entropies
            )
        except Exception as exc:  # pragma: no cover - depends on block2 pybind
            report["warnings"].append(f"single-orbital entropy extraction failed: {exc!r}")

        try:
            interaction = np.asarray(
                driver.get_orbital_interaction_matrix(ket, use_npdm=True, iprint=0)
            )
            report["optional_diagnostics"]["orbital_interaction_matrix"] = write_array(
                out / "orbital_interaction_matrix.npy", interaction
            )
        except Exception as exc:  # pragma: no cover - depends on block2 pybind
            report["warnings"].append(f"orbital interaction extraction failed: {exc!r}")

    if args.max_csf > 0:
        try:
            if not hasattr(driver, "get_csf_coefficients"):
                raise RuntimeError("installed block2 driver lacks get_csf_coefficients")
            configurations, coefficients = driver.get_csf_coefficients(
                ket,
                cutoff=float(args.csf_cutoff),
                max_print=int(args.max_csf),
                fci_conv=True,
                iprint=0,
            )
            configurations = np.asarray(configurations, dtype=np.uint8)
            coefficients = np.asarray(coefficients)
            order = np.argsort(-np.abs(coefficients), kind="stable")
            configurations = configurations[order]
            coefficients = coefficients[order]
            sample_path = out / "mps_csf_samples.npz"
            np.savez_compressed(
                sample_path,
                configurations=configurations,
                coefficients=coefficients,
            )
            report["csf_samples"] = {
                "path": str(sample_path),
                "count": int(coefficients.size),
                "configuration_shape": list(configurations.shape),
                "coefficient_dtype": str(coefficients.dtype),
                "coefficient_norm_squared": float(np.sum(np.abs(coefficients) ** 2)),
                "sha256": sha256_file(sample_path),
                "cutoff": float(args.csf_cutoff),
            }
        except Exception as exc:  # pragma: no cover - depends on block2 version
            report["warnings"].append(f"CSF coefficient extraction failed: {exc!r}")

    report["status"] = "PARTIAL_MPS_ANALYSIS_COMPLETE"
    report_path = out / "dmrg_reference_extraction.json"
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
