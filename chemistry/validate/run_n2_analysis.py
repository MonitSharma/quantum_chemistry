"""Guarded analysis of a retained N2 block2 MPS.

This program never creates or optimizes an MPS.  It reconstructs the block2
driver from the archived run metadata, verifies the FCIDUMP and checkpoint, and
then loads the retained MPS for observables and CSF extraction.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

WORKSPACE_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(WORKSPACE_DIR / "chemistry" / "validate"))
sys.path.insert(0, str(WORKSPACE_DIR / "chemistry" / "reduced"))

from dmrg import atomic_write_json, sha256_file
from downfold import downfold_fcidump


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Reopen a retained N2 MPS without running DMRG sweeps"
    )
    parser.add_argument(
        "--results-dir",
        type=Path,
        required=True,
        help="Completed run directory, or its result.json file",
    )
    parser.add_argument(
        "--fcidump",
        type=Path,
        help="Override the FCIDUMP path recorded in result.json",
    )
    parser.add_argument(
        "--scratch",
        type=Path,
        help="Override the block2 scratch path recorded in result.json",
    )
    parser.add_argument(
        "--expected-config-hash",
        help="Refuse the checkpoint unless result.json has this configuration hash",
    )
    parser.add_argument(
        "--sample-csfs",
        type=int,
        default=100_000,
        help="Weighted draws from the retained-MPS CSFs (default: 100000)",
    )
    parser.add_argument(
        "--csf-cutoff",
        type=float,
        default=1e-4,
        help="Minimum absolute MPS coefficient to enumerate (default: 1e-4)",
    )
    parser.add_argument("--seed", type=int, default=None, help="Sampling seed override")
    parser.add_argument(
        "--skip-correlations",
        action="store_true",
        help="Skip the block2 orbital-interaction calculation",
    )
    parser.add_argument(
        "--skip-downfold",
        action="store_true",
        help="Skip exact tracker-FCIDUMP reduced Hamiltonians",
    )
    parser.add_argument(
        "--downfold-only",
        action="store_true",
        help="Build requested reduced systems after provenance checks; do not reopen the MPS",
    )
    parser.add_argument(
        "--downfold-sizes",
        nargs="+",
        choices=("12q", "16q", "24q", "28q"),
        default=["12q"],
        help="Reduced systems to build (default: 12q; expand only after its gate passes)",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        help="Artifact directory (default: beside result.json)",
    )
    parser.add_argument("--stack-memory-gb", type=float, default=8,
                        help="block2 replay memory arena in decimal GB (default: 8)")
    parser.add_argument(
        "--replay-only",
        action="store_true",
        help="Load and evaluate the retained checkpoint, then write only the replay report",
    )
    return parser.parse_args()


def find_result_json(path: Path) -> Path:
    path = path.expanduser().resolve()
    if path.is_file():
        if path.name != "result.json":
            raise ValueError(f"Expected result.json, got {path}")
        return path
    matches = sorted(path.glob("**/result.json"))
    if len(matches) != 1:
        raise RuntimeError(
            f"Expected exactly one result.json under {path}; found {len(matches)}"
        )
    return matches[0]


def require_file(path: Path, label: str) -> Path:
    resolved = path.expanduser().resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"{label} not found: {resolved}")
    return resolved


def validate_metadata(meta: dict, args: argparse.Namespace) -> tuple[Path, Path]:
    required = {
        "config_hash",
        "fcidump_path",
        "fcidump_sha256",
        "scratch",
        "mps_tag",
        "n_sites",
        "n_electrons",
        "two_s",
        "symmetry",
        "point_group",
        "ordering_indices",
        "completed_bond_dimensions",
        "requested_bond_dimensions",
    }
    missing = sorted(required.difference(meta))
    if missing:
        raise RuntimeError(f"result.json is missing guarded fields: {missing}")
    if args.expected_config_hash and meta["config_hash"] != args.expected_config_hash:
        raise RuntimeError(
            "Configuration hash mismatch: "
            f"expected {args.expected_config_hash}, recorded {meta['config_hash']}"
        )
    completed = list(map(int, meta["completed_bond_dimensions"]))
    requested = list(map(int, meta["requested_bond_dimensions"]))
    if not completed or not requested or max(completed) != max(requested):
        raise RuntimeError("The retained run did not complete its top bond dimension")

    fcidump = require_file(
        args.fcidump if args.fcidump else Path(meta["fcidump_path"]), "FCIDUMP"
    )
    digest = sha256_file(fcidump)
    if digest != meta["fcidump_sha256"]:
        raise RuntimeError(
            f"FCIDUMP SHA-256 mismatch: recorded {meta['fcidump_sha256']}, got {digest}"
        )

    scratch = (
        args.scratch.expanduser().resolve()
        if args.scratch
        else Path(meta["scratch"]).expanduser().resolve()
    )
    if not scratch.is_dir():
        raise FileNotFoundError(f"block2 scratch directory not found: {scratch}")
    info_files = list(scratch.glob(f"F.MPS.INFO.{meta['mps_tag']}.*"))
    tensors = list(scratch.glob(f"F.MPS.{meta['mps_tag']}.*"))
    if not info_files or not tensors:
        raise RuntimeError(
            f"Scratch does not contain a complete {meta['mps_tag']!r} MPS checkpoint"
        )
    return fcidump, scratch


def reopen_mps(meta: dict, fcidump: Path, scratch: Path, *, stack_mem_gb: float = 8):
    if not np.isfinite(stack_mem_gb) or stack_mem_gb <= 0:
        raise ValueError("Replay stack memory must be finite and positive")
    # Imported only after all cheap guards have passed.
    from pyblock2.driver.core import DMRGDriver, SymmetryTypes

    symmetry = str(meta["symmetry"]).upper()
    symmetry_type = {
        "SU2": SymmetryTypes.SU2,
        "SZ": SymmetryTypes.SZ,
    }.get(symmetry)
    if symmetry_type is None:
        raise ValueError(f"Unsupported retained-MPS symmetry: {symmetry}")

    driver = DMRGDriver(
        scratch=str(scratch),
        symm_type=symmetry_type,
        n_threads=int(meta.get("n_threads", 1)),
        stack_mem=int(stack_mem_gb * 1e9),
    )
    driver.read_fcidump(
        filename=str(fcidump),
        pg=str(meta["point_group"]).lower(),
        iprint=0,
    )
    if int(driver.n_sites) != int(meta["n_sites"]):
        raise RuntimeError(
            f"Orbital mismatch: FCIDUMP has {driver.n_sites}, metadata has {meta['n_sites']}"
        )
    if int(driver.n_elec) != int(meta["n_electrons"]):
        raise RuntimeError(
            "Electron-count mismatch: "
            f"FCIDUMP has {driver.n_elec}, metadata has {meta['n_electrons']}"
        )
    if int(driver.spin) != int(meta["two_s"]):
        raise RuntimeError(
            f"Spin mismatch: FCIDUMP has 2S={driver.spin}, metadata has {meta['two_s']}"
        )

    ordering = np.asarray(meta["ordering_indices"], dtype=int)
    if ordering.shape != (int(driver.n_sites),) or sorted(ordering.tolist()) != list(
        range(int(driver.n_sites))
    ):
        raise RuntimeError("Recorded orbital ordering is not a valid permutation")
    driver.initialize_system(
        n_sites=int(driver.n_sites),
        n_elec=int(driver.n_elec),
        spin=int(driver.spin),
        orb_sym=[int(driver.orb_sym[i]) for i in ordering]
        if driver.orb_sym is not None
        else None,
    )
    ket = driver.load_mps(str(meta["mps_tag"]), nroots=1)
    if int(ket.n_sites) != int(meta["n_sites"]):
        raise RuntimeError("Loaded MPS site count does not match result.json")
    return driver, ket


def save_mps_csfs(
    driver,
    ket,
    destination: Path,
    n_samples: int,
    cutoff: float,
    seed: int,
) -> dict:
    if n_samples < 0:
        raise ValueError("--sample-csfs must be non-negative")
    if not 0.0 < cutoff < 1.0:
        raise ValueError("--csf-cutoff must be between zero and one")
    configurations, coefficients = driver.get_csf_coefficients(
        ket,
        cutoff=float(cutoff),
        max_print=0,
        iprint=0,
    )
    configurations = np.asarray(configurations, dtype=np.uint8)
    coefficients = np.asarray(coefficients)
    weights = np.abs(coefficients) ** 2
    captured_weight = float(weights.sum())
    if len(weights) == 0 or captured_weight <= 0:
        raise RuntimeError(f"No MPS CSFs found at coefficient cutoff {cutoff:g}")
    probabilities = weights / captured_weight
    counts = np.zeros(len(probabilities), dtype=np.int64)
    if n_samples:
        rng = np.random.default_rng(seed)
        sampled = rng.choice(len(probabilities), size=n_samples, p=probabilities)
        counts = np.bincount(sampled, minlength=len(probabilities))
    np.savez_compressed(
        destination,
        configurations=configurations,
        coefficients=coefficients,
        conditional_probabilities=probabilities,
        sampled_counts=counts,
    )
    return {
        "path": str(destination),
        "enumerated_csfs": int(len(configurations)),
        "coefficient_cutoff": float(cutoff),
        "captured_mps_weight": captured_weight,
        "weighted_draws": int(n_samples),
        "sampling_seed": int(seed),
        "sampling_note": (
            "Draws are from the normalized distribution of retained-MPS CSFs "
            "enumerated above the coefficient cutoff."
        ),
    }


def density_covariance_from_rdms(one_pdm: np.ndarray, two_pdm: np.ndarray) -> np.ndarray:
    """Spin-summed |<n_i n_j> - <n_i><n_j>| from block2 spatial RDMs."""
    norb = one_pdm.shape[0]
    if two_pdm.shape != (norb, norb, norb, norb):
        raise ValueError(f"Unexpected 2-PDM shape: {two_pdm.shape}")
    occupations = np.real(np.diag(one_pdm))
    covariance = np.empty((norb, norb), dtype=float)
    for i in range(norb):
        for j in range(norb):
            nij = np.real(two_pdm[i, i, j, j])
            if i == j:
                # Gamma_iiii = <n_i(n_i-1)> for the spin-summed spatial RDM.
                nij += occupations[i]
            covariance[i, j] = abs(nij - occupations[i] * occupations[j])
    return covariance


def save_reduced_systems(
    fcidump: Path, out_dir: Path, requested_sizes: list[str]
) -> dict:
    summaries = {}
    for label, ncas, nelecas in (
        ("12q", 6, 6),
        ("16q", 8, 8),
        ("24q", 12, 12),
        ("28q", 14, 14),
    ):
        if label not in requested_sizes:
            continue
        system = downfold_fcidump(str(fcidump), ncas=ncas, nelecas=nelecas)
        npz_path = out_dir / f"n2_{label}.npz"
        np.savez_compressed(
            npz_path,
            h1e=system["h1e"],
            eri=system["eri"],
            t1=system["t1"],
            t2=system["t2"],
            ecore=system["ecore"],
            norb=system["norb"],
            nelec=np.asarray(system["nelec"], dtype=int),
            e_fci=system["e_fci"],
            e_hf=system["e_hf"],
            e_ccsd=system["e_ccsd"],
            ncore=system["ncore"],
        )
        summaries[label] = {
            "path": str(npz_path),
            "basis": "active-RHF orbitals from the exact tracker FCIDUMP",
            "qubits": 2 * ncas,
            "norb": ncas,
            "nelec": list(system["nelec"]),
            "e_hf": float(system["e_hf"]),
            "e_ccsd": float(system["e_ccsd"]),
            "e_fci": float(system["e_fci"]),
            "ecore": float(system["ecore"]),
        }
        atomic_write_json(out_dir / f"n2_{label}.json", summaries[label])
    return summaries


def main() -> None:
    args = parse_args()
    result_json = find_result_json(args.results_dir)
    with result_json.open(encoding="utf-8") as handle:
        meta = json.load(handle)
    fcidump, scratch = validate_metadata(meta, args)
    out_dir = (
        args.out_dir.expanduser().resolve()
        if args.out_dir
        else result_json.parent / "retained_mps_analysis"
    )
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"Validated FCIDUMP : {fcidump}")
    print(f"Validated scratch : {scratch}")
    print(f"Configuration hash: {meta['config_hash']}")
    if args.downfold_only:
        if args.skip_downfold:
            raise ValueError("--downfold-only and --skip-downfold are incompatible")
        reduced = save_reduced_systems(fcidump, out_dir, args.downfold_sizes)
        atomic_write_json(
            out_dir / "DOWNFOLD_SUMMARY.json",
            {
                "source_result_json": str(result_json),
                "config_hash": meta["config_hash"],
                "fcidump_path": str(fcidump),
                "fcidump_sha256": meta["fcidump_sha256"],
                "downfolded_spaces": reduced,
            },
        )
        print(f"Reduced-system generation complete: {out_dir}")
        return

    print("Loading retained MPS (no optimization sweeps will be run)...")
    driver, ket = reopen_mps(meta, fcidump, scratch, stack_mem_gb=args.stack_memory_gb)

    replayed_energy = None
    replay_warning = None
    try:
        n_sites = int(driver.n_sites)
        replay_h1e = np.asarray(driver.h1e)
        replay_g2e = driver.unpack_g2e(driver.g2e, n_sites=n_sites)
        if str(meta.get("ordering_method", "none")).lower() != "none":
            ordering = np.asarray(meta["ordering_indices"], dtype=int)
            replay_h1e = replay_h1e[np.ix_(ordering, ordering)]
            replay_g2e = replay_g2e[np.ix_(ordering, ordering, ordering, ordering)]
        replay_mpo = driver.get_qc_mpo(
            h1e=replay_h1e,
            g2e=replay_g2e,
            ecore=float(meta.get("ecore", 0.0)),
            unpack_g2e=False,
            iprint=0,
        )
        replayed_energy = float(
            driver.expectation(ket, replay_mpo, ket)
        )
    except Exception as exc:
        replay_warning = f"independent MPS energy replay failed: {exc!r}"

    if args.replay_only:
        recorded_energy = (
            meta.get("persisted_checkpoint_energy")
            if meta.get("persisted_checkpoint_energy") is not None
            else meta.get("final_variational_energy")
            if meta.get("final_variational_energy") is not None
            else meta.get("latest_variational_energy")
        )
        difference = (
            None if replayed_energy is None or recorded_energy is None
            else abs(replayed_energy - float(recorded_energy))
        )
        atomic_write_json(out_dir / "REPLAY_REPORT.json", {
            "schema_version": 2,
            "source_result_json": str(result_json),
            "source_run_id": meta.get("run_id"),
            "recorded_energy": recorded_energy,
            "replayed_checkpoint_energy": replayed_energy,
            "absolute_difference_eh": difference,
            "replay_tolerance_eh": 1e-8,
            "energy_match": difference is not None and difference < 1e-8,
            "checkpoint_load": "FAIL" if replay_warning else "PASS",
            "hamiltonian_identity": "PASS",
            "sector_identity": "PASS",
            "ordering_identity": "PASS",
            "expectation_evaluation": "FAIL" if replay_warning else "PASS",
            "fcidump_sha256": meta["fcidump_sha256"],
            "config_hash": meta["config_hash"],
            "mps_tag": meta["mps_tag"],
            "warnings": [replay_warning] if replay_warning else [],
        })
        print(f"Retained-checkpoint replay complete: {out_dir / 'REPLAY_REPORT.json'}")
        return

    one_pdm = np.asarray(driver.get_1pdm(ket, iprint=0))
    np.save(out_dir / "one_pdm.npy", one_pdm)
    hermitian = 0.5 * (one_pdm + one_pdm.T.conj())
    occupations, orbitals = np.linalg.eigh(hermitian)
    order = np.argsort(occupations)[::-1]
    occupations, orbitals = occupations[order], orbitals[:, order]
    np.save(out_dir / "natural_orbital_coefficients.npy", orbitals)
    atomic_write_json(
        out_dir / "natural_occupations.json",
        {"natural_occupations": occupations.tolist()},
    )

    seed = int(meta.get("seed", 1234) if args.seed is None else args.seed)
    csf_summary = save_mps_csfs(
        driver,
        ket,
        out_dir / "mps_csf_distribution.npz",
        args.sample_csfs,
        args.csf_cutoff,
        seed,
    )

    warnings = []
    if replay_warning:
        warnings.append(replay_warning)
    correlation_path = None
    if not args.skip_correlations:
        try:
            interaction = np.asarray(
                driver.get_orbital_interaction_matrix(ket, use_npdm=True, iprint=0)
            )
            correlation_path = out_dir / "orbital_interaction_matrix.npy"
            np.save(correlation_path, interaction)
        except Exception as exc:
            warnings.append(
                f"block2 orbital interaction helper failed ({exc!r}); "
                "using the explicit 2-PDM density covariance"
            )
            try:
                two_pdm = np.asarray(driver.get_2pdm(ket, iprint=0))
                np.save(out_dir / "two_pdm.npy", two_pdm)
                interaction = density_covariance_from_rdms(one_pdm, two_pdm)
                correlation_path = out_dir / "density_covariance.npy"
                np.save(correlation_path, interaction)
            except Exception as fallback_exc:
                warnings.append(
                    f"Explicit 2-PDM covariance failed: {fallback_exc!r}"
                )

    reduced = {}
    if not args.skip_downfold:
        reduced = save_reduced_systems(fcidump, out_dir, args.downfold_sizes)

    report = {
        "schema_version": 2,
        "source_result_json": str(result_json),
        "source_run_id": meta.get("run_id"),
        "recorded_energy": meta.get("persisted_checkpoint_energy")
        if meta.get("persisted_checkpoint_energy") is not None
        else meta.get("final_variational_energy")
        if meta.get("final_variational_energy") is not None
        else meta.get("latest_variational_energy"),
        "replayed_checkpoint_energy": replayed_energy,
        "absolute_difference_eh": (
            None
            if replayed_energy is None
            or (meta.get("persisted_checkpoint_energy") is None
                and meta.get("final_variational_energy") is None
                and meta.get("latest_variational_energy") is None)
            else abs(replayed_energy - float(
                meta.get("persisted_checkpoint_energy")
                if meta.get("persisted_checkpoint_energy") is not None
                else meta.get("final_variational_energy")
                if meta.get("final_variational_energy") is not None
                else meta["latest_variational_energy"]
            ))
        ),
        "replay_tolerance_eh": 1e-8,
        "energy_match": (
            replayed_energy is not None
            and (
                meta.get("persisted_checkpoint_energy") is not None
                or meta.get("final_variational_energy") is not None
                or meta.get("latest_variational_energy") is not None
            )
            and abs(replayed_energy - float(
                meta.get("persisted_checkpoint_energy")
                if meta.get("persisted_checkpoint_energy") is not None
                else meta.get("final_variational_energy")
                if meta.get("final_variational_energy") is not None
                else meta["latest_variational_energy"]
            )) < 1e-8
        ),
        "config_hash": meta["config_hash"],
        "fcidump_path": str(fcidump),
        "fcidump_sha256": meta["fcidump_sha256"],
        "scratch": str(scratch),
        "mps_tag": meta["mps_tag"],
        "one_pdm": str(out_dir / "one_pdm.npy"),
        "natural_orbitals": str(out_dir / "natural_orbital_coefficients.npy"),
        "csf_distribution": csf_summary,
        "orbital_interaction_matrix": str(correlation_path)
        if correlation_path
        else None,
        "downfolded_spaces": reduced,
        "warnings": warnings,
    }
    atomic_write_json(out_dir / "ANALYSIS_SUMMARY.json", report)
    print(f"Retained-MPS analysis complete: {out_dir}")
    if warnings:
        print("Warnings:")
        for warning in warnings:
            print(f"  - {warning}")


if __name__ == "__main__":
    main()
