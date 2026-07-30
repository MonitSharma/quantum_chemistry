"""Validate and summarize the local three-geometry N2 campaign artifacts."""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs-root", type=Path, required=True)
    parser.add_argument("--systems-root", type=Path, required=True)
    parser.add_argument("--pilot-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    inputs_root = args.inputs_root.expanduser().resolve()
    systems_root = args.systems_root.expanduser().resolve()
    pilot_dir = args.pilot_dir.expanduser().resolve()
    jobs = [
        (1.1, "canonical_frontier"),
        (1.5, "canonical_frontier"),
        (3.0, "canonical_frontier"),
        (3.0, "dmrg_natural_frontier"),
    ]
    references = []
    for geometry, basis in jobs:
        for size in ("16q", "24q"):
            source = inputs_root / f"R{geometry:.1f}" / basis / f"n2_{size}.npz"
            output = systems_root / f"R{geometry:.1f}" / basis / f"n2_{size}.npz"
            report_path = output.with_suffix(".json")
            report = json.loads(report_path.read_text(encoding="utf-8"))
            checks = {
                "source_hash_matches": report["source_sha256"] == sha256_file(source),
                "output_hash_matches": report["output_sha256"] == sha256_file(output),
                "geometry_matches": (
                    report["source_provenance"]["bond_length_angstrom"] == geometry
                ),
                "basis_matches": (
                    report["source_provenance"]["basis_variant"] == basis
                ),
                "geometry_specific_basis": bool(
                    report["source_provenance"]["basis_is_geometry_specific"]
                ),
                "fci_present": bool(report["contains_fci_reference"]),
            }
            if not all(checks.values()):
                raise RuntimeError(
                    f"Reference validation failed for R={geometry} {basis} {size}: "
                    f"{checks}"
                )
            references.append(
                {
                    "geometry_angstrom": geometry,
                    "basis_variant": basis,
                    "size": size,
                    "source": str(source),
                    "output": str(output),
                    "report": str(report_path),
                    "checks": checks,
                    "e_hf": report["e_hf"],
                    "e_ccsd": report["e_ccsd"],
                    "e_fci": report["e_fci"],
                    "ccsd_converged": report["ccsd_converged"],
                    "ccsd_energy_certified": report["ccsd_energy_certified"],
                    "ccsd_status": report["ccsd_status"],
                    "source_fcidump_sha256": report["source_provenance"][
                        "source_fcidump_sha256"
                    ],
                    "output_sha256": report["output_sha256"],
                }
            )
    pilot_json = pilot_dir / "THREE_GEOMETRY_PILOT_RESULTS.json"
    pilot_summary = pilot_dir / "THREE_GEOMETRY_PILOT_SUMMARY.md"
    pilot = json.loads(pilot_json.read_text(encoding="utf-8"))
    payload = {
        "schema_version": 1,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "scope": (
            "Independent geometry-specific 16q/24q references and a matched local "
            "16q sampling pilot. No Nexus or emulator job is part of this artifact."
        ),
        "inputs_manifest": str(inputs_root / "THREE_GEOMETRY_INPUTS.json"),
        "inputs_manifest_sha256": sha256_file(
            inputs_root / "THREE_GEOMETRY_INPUTS.json"
        ),
        "references": references,
        "pilot": {
            "results": str(pilot_json),
            "results_sha256": sha256_file(pilot_json),
            "summary": str(pilot_summary),
            "summary_sha256": sha256_file(pilot_summary),
            "frozen_policy": pilot["frozen_policy"],
            "shot_counts": pilot["shot_counts"],
            "sampling_seeds": pilot["sampling_seeds"],
        },
        "scientific_caveats": [
            (
                "R=3.0 canonical 24q CCSD did not converge after 500 cycles. Its "
                "FCI energy is certified, but the CCSD energy is diagnostic only "
                "and its amplitudes may be used only as an explicitly uncertified seed."
            ),
            (
                "The R=3.0 natural-orbital basis derives from a completed retained "
                "DMRG MPS that did not satisfy the strict DMRG convergence gate."
            ),
            (
                "The local bit-flip proxy plus S-CORE can produce a lower error than "
                "the noiseless raw sample because stochastic recovery expands the "
                "determinant proposal set. This does not mean physical noise improves "
                "the prepared quantum state."
            ),
            (
                "The DMRG-natural R=3.0 active space differs from the canonical "
                "frontier active space and is a basis/active-space diagnostic, not "
                "another seed for the same Hamiltonian."
            ),
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    lines = [
        "# N2 three-geometry local campaign",
        "",
        f"Manifest: `{args.output}`",
        "",
        "All source/output hashes, geometry labels, basis labels, and FCI-presence "
        "checks passed.",
        "",
        "## Reference energies",
        "",
        "| R (A) | Basis | Size | RHF (Ha) | CCSD (Ha) | FCI (Ha) | CCSD status |",
        "|---:|---|---|---:|---:|---:|---|",
    ]
    for row in references:
        lines.append(
            f"| {row['geometry_angstrom']:.1f} | {row['basis_variant']} | "
            f"{row['size']} | {row['e_hf']:.9f} | {row['e_ccsd']:.9f} | "
            f"{row['e_fci']:.9f} | {row['ccsd_status']} |"
        )
    lines += [
        "",
        "## Scientific caveats",
        "",
        *[f"- {item}" for item in payload["scientific_caveats"]],
        "",
        f"Pilot report: `{pilot_summary}`",
    ]
    args.output.with_suffix(".md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    print(f"Manifest: {args.output}")


if __name__ == "__main__":
    main()
