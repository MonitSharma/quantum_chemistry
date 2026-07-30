"""Expand retained block2 SU(2) CSFs into an Sz determinant distribution.

The block2 symbols ``+`` and ``-`` are sequential spin-coupling choices, not
alpha/beta occupations.  This script applies the corresponding Clebsch-Gordan
tree, coherently sums contributions from all retained CSFs, and only then forms
determinant probabilities.  Coherent summation is essential because multiple
CSFs can contribute to the same Slater determinant.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import tempfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csf-distribution", type=Path, required=True)
    parser.add_argument("--result-json", type=Path, required=True)
    parser.add_argument("--one-pdm", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--samples", type=int, default=100_000)
    parser.add_argument("--seed", type=int, default=1234)
    parser.add_argument("--max-occupation-error", type=float, default=1e-3)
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


def spin_expansion(path: tuple[int, ...]) -> list[tuple[int, float]]:
    """Return ``(alpha_assignment_bits, amplitude)`` for one SU(2) path."""
    # State keys are (alpha assignment bits, doubled M); j2 is doubled J.
    states = {(0, 0): 1.0}
    j2 = 0
    for position, coupling in enumerate(path):
        if coupling not in (1, 2):
            raise ValueError(f"Invalid singly occupied coupling label {coupling}")
        next_j2 = j2 + (1 if coupling == 1 else -1)
        if next_j2 < 0:
            raise ValueError(f"Invalid SU(2) coupling path {path}")
        next_states = {}
        denominator = 2 * (j2 + 1)
        for (bits, m2), amplitude in states.items():
            for spin2 in (1, -1):
                next_m2 = m2 + spin2
                if abs(next_m2) > next_j2:
                    continue
                if coupling == 1:  # J -> J + 1/2
                    numerator = (
                        j2 + m2 + 2 if spin2 == 1 else j2 - m2 + 2
                    )
                    cg = math.sqrt(numerator / denominator)
                else:  # J -> J - 1/2, Condon-Shortley convention
                    numerator = j2 - m2 if spin2 == 1 else j2 + m2
                    phase = -1.0 if spin2 == 1 else 1.0
                    cg = phase * math.sqrt(numerator / denominator)
                if cg:
                    key = (bits | ((spin2 == 1) << position), next_m2)
                    next_states[key] = amplitude * cg
        states = next_states
        j2 = next_j2
    if j2 != 0:
        raise ValueError(f"Expected a singlet CSF path, reached 2S={j2}: {path}")
    expansion = [
        (bits, amplitude)
        for (bits, m2), amplitude in states.items()
        if m2 == 0
    ]
    norm = sum(amplitude * amplitude for _, amplitude in expansion)
    if not math.isclose(norm, 1.0, rel_tol=0.0, abs_tol=1e-12):
        raise RuntimeError(f"Clebsch-Gordan path is not normalized: {path}: {norm}")
    return expansion


def remap_string(site_string: int, ordering: np.ndarray) -> int:
    """Map DMRG site bits to original FCIDUMP orbital indices."""
    mapped = 0
    for site, original in enumerate(ordering):
        if (site_string >> site) & 1:
            mapped |= 1 << int(original)
    return mapped


def main() -> None:
    args = parse_args()
    if args.samples < 0:
        raise ValueError("--samples cannot be negative")
    csf_path = args.csf_distribution.expanduser().resolve()
    result_path = args.result_json.expanduser().resolve()
    one_pdm_path = args.one_pdm.expanduser().resolve()
    with np.load(csf_path, allow_pickle=False) as archive:
        configurations = np.asarray(archive["configurations"], dtype=np.uint8)
        coefficients = np.asarray(archive["coefficients"], dtype=float)
    metadata = json.loads(result_path.read_text(encoding="utf-8"))
    if str(metadata.get("symmetry", "")).upper() != "SU2":
        raise RuntimeError("This conversion is only defined for a retained SU2 MPS")
    norb = int(metadata["n_sites"])
    ordering = np.asarray(metadata["ordering_indices"], dtype=int)
    if ordering.shape != (norb,) or not np.array_equal(
        np.sort(ordering), np.arange(norb)
    ):
        raise RuntimeError("ordering_indices is not a permutation of all orbitals")
    if configurations.shape != (len(coefficients), norb):
        raise RuntimeError("CSF configuration/coefficient dimensions disagree")

    path_cache: dict[tuple[int, ...], list[tuple[int, float]]] = {}
    determinant_amplitudes: defaultdict[tuple[int, int], float] = defaultdict(float)
    for configuration, csf_amplitude in zip(configurations, coefficients):
        singly = np.flatnonzero(
            (configuration == 1) | (configuration == 2)
        )
        path = tuple(map(int, configuration[singly]))
        expansion = path_cache.get(path)
        if expansion is None:
            expansion = spin_expansion(path)
            path_cache[path] = expansion
        doubles = np.flatnonzero(configuration == 3)
        base = sum(1 << int(site) for site in doubles)
        for assignment, spin_amplitude in expansion:
            alpha = base
            beta = base
            for position, site in enumerate(singly):
                if (assignment >> position) & 1:
                    alpha |= 1 << int(site)
                else:
                    beta |= 1 << int(site)
            determinant_amplitudes[(alpha, beta)] += (
                float(csf_amplitude) * spin_amplitude
            )

    site_pairs = list(determinant_amplitudes)
    amplitudes = np.asarray(
        [determinant_amplitudes[pair] for pair in site_pairs], dtype=float
    )
    captured_weight = float(np.dot(amplitudes, amplitudes))
    csf_weight = float(np.dot(coefficients, coefficients))
    if not math.isclose(captured_weight, csf_weight, rel_tol=0.0, abs_tol=1e-10):
        raise RuntimeError(
            "SU2->Sz expansion did not preserve retained wavefunction weight: "
            f"{captured_weight} versus {csf_weight}"
        )
    probabilities = amplitudes * amplitudes / captured_weight

    # Validate diagonal occupations in DMRG site order before orbital remapping.
    occupations = np.zeros(norb)
    for (alpha, beta), probability in zip(site_pairs, probabilities):
        for site in range(norb):
            occupations[site] += probability * (
                ((alpha >> site) & 1) + ((beta >> site) & 1)
            )
    one_pdm = np.load(one_pdm_path, allow_pickle=False)
    reference_occupations = np.real(np.diag(one_pdm))
    max_occupation_error = float(
        np.max(np.abs(occupations - reference_occupations))
    )
    if max_occupation_error > args.max_occupation_error:
        raise RuntimeError(
            "Expanded determinant occupations disagree with the retained-MPS "
            f"1-RDM: max error={max_occupation_error:.3e}"
        )

    alpha = np.asarray(
        [remap_string(pair[0], ordering) for pair in site_pairs], dtype=np.uint64
    )
    beta = np.asarray(
        [remap_string(pair[1], ordering) for pair in site_pairs], dtype=np.uint64
    )
    order = np.argsort(probabilities)[::-1]
    alpha, beta = alpha[order], beta[order]
    amplitudes, probabilities = amplitudes[order], probabilities[order]
    counts = np.zeros(len(probabilities), dtype=np.int64)
    sampled_alpha = np.empty(0, dtype=np.uint64)
    sampled_beta = np.empty(0, dtype=np.uint64)
    if args.samples:
        sampled_indices = np.random.default_rng(args.seed).choice(
            len(probabilities), size=args.samples, p=probabilities
        )
        counts = np.bincount(sampled_indices, minlength=len(probabilities))
        sampled_alpha = alpha[sampled_indices]
        sampled_beta = beta[sampled_indices]

    output = args.output.expanduser().resolve()
    atomic_npz(
        output,
        alpha_strings=alpha,
        beta_strings=beta,
        amplitudes=amplitudes,
        probabilities=probabilities,
        sampled_counts=counts,
        sampled_alpha_strings=sampled_alpha,
        sampled_beta_strings=sampled_beta,
        ordering_site_to_fcidump=ordering,
        site_occupations=occupations,
    )
    report = {
        "schema_version": 1,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "method": "coherent SU2-CSF to Sz-determinant Clebsch-Gordan expansion",
        "source_csf_distribution": str(csf_path),
        "source_csf_sha256": sha256_file(csf_path),
        "source_result_json": str(result_path),
        "source_result_sha256": sha256_file(result_path),
        "source_one_pdm": str(one_pdm_path),
        "source_one_pdm_sha256": sha256_file(one_pdm_path),
        "source_config_hash": metadata.get("config_hash"),
        "source_mps_tag": metadata.get("mps_tag"),
        "source_symmetry": metadata.get("symmetry"),
        "enumerated_csfs": int(len(configurations)),
        "unique_coupling_paths": int(len(path_cache)),
        "unique_sz_determinants": int(len(probabilities)),
        "captured_csf_weight": csf_weight,
        "captured_determinant_weight": captured_weight,
        "occupation_validation_max_abs_error": max_occupation_error,
        "sample_count": int(args.samples),
        "sampling_seed": int(args.seed),
        "output": str(output),
        "output_sha256": sha256_file(output),
    }
    atomic_json(output.with_suffix(".json"), report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
