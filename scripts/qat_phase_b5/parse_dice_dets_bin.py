"""Parse the ranked determinant export written by Dice/SHCI.

The Dice export format is documented by the pinned source used for the B5
run: little-endian/native ``int num``, ``int nspatial_orbitals``, followed by
``(double coefficient, nspatial_orbitals bytes)`` records.  Each occupancy
byte is one of ``0``, ``a``, ``b``, or ``2`` and the spin orbitals are
interleaved as alpha=2*i, beta=2*i+1.

This parser does not alter the scientific ordering or coefficients.  It
stores the complete ranked export in a compact NPZ plus a small top-K CSV and
machine-readable manifest for downstream prospective sampler design.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import struct
from pathlib import Path

import numpy as np


OCCUPANCIES = {ord("0"): (0, 0), ord("a"): (1, 0), ord("b"): (0, 1), ord("2"): (1, 1)}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def parse(path: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray, int]:
    raw_size = path.stat().st_size
    with path.open("rb") as handle:
        header = handle.read(8)
        if len(header) != 8:
            raise ValueError("Dice export is shorter than its 8-byte header")
        count, nspatial = struct.unpack("<ii", header)
        if count <= 0 or nspatial <= 0:
            raise ValueError(f"invalid Dice header: count={count}, nspatial={nspatial}")
        record_size = 8 + nspatial
        expected = 8 + count * record_size
        if raw_size != expected:
            raise ValueError(
                f"Dice export size mismatch: header expects {expected} bytes, file has {raw_size}"
            )
        coefficients = np.empty(count, dtype=np.float64)
        alpha = np.zeros(count, dtype=np.uint32)
        beta = np.zeros(count, dtype=np.uint32)
        for row in range(count):
            coeff_raw = handle.read(8)
            occ = handle.read(nspatial)
            if len(coeff_raw) != 8 or len(occ) != nspatial:
                raise ValueError(f"truncated Dice record {row}")
            coefficients[row] = struct.unpack("<d", coeff_raw)[0]
            a_mask = 0
            b_mask = 0
            for orbital, code in enumerate(occ):
                try:
                    a_occ, b_occ = OCCUPANCIES[code]
                except KeyError as exc:
                    raise ValueError(f"invalid occupancy byte {code!r} at row {row}") from exc
                if a_occ:
                    a_mask |= 1 << orbital
                if b_occ:
                    b_mask |= 1 << orbital
            alpha[row] = a_mask
            beta[row] = b_mask
    return alpha, beta, coefficients, nspatial


def excitation_rank(mask: np.ndarray, hf_mask: int) -> np.ndarray:
    result = np.empty(mask.size, dtype=np.int16)
    for i, value in enumerate(mask.tolist()):
        holes = (value ^ hf_mask) & hf_mask
        particles = (value ^ hf_mask) & ~hf_mask
        if holes.bit_count() != particles.bit_count():
            raise ValueError(f"non-number-preserving determinant at row {i}")
        result[i] = holes.bit_count()
    return result


def popcount(mask: np.ndarray) -> np.ndarray:
    return np.fromiter((int(value).bit_count() for value in mask.tolist()), dtype=np.int16, count=mask.size)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--npz", type=Path, required=True)
    parser.add_argument("--top-csv", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--top-k", type=int, default=10000)
    args = parser.parse_args()
    if args.top_k <= 0:
        parser.error("--top-k must be positive")

    alpha, beta, coefficients, nspatial = parse(args.input)
    hf_mask = (1 << 15) - 1
    alpha_rank = excitation_rank(alpha, hf_mask)
    beta_rank = excitation_rank(beta, hf_mask)
    total_rank = alpha_rank + beta_rank
    mixed_spin = (alpha_rank > 0) & (beta_rank > 0)
    alpha_counts = popcount(alpha)
    beta_counts = popcount(beta)
    if not np.all(alpha_counts == 15):
        raise ValueError("Dice export contains an invalid alpha-particle sector")
    if not np.all(beta_counts == 15):
        raise ValueError("Dice export contains an invalid beta-particle sector")
    if np.any(np.diff(np.abs(coefficients)) > 1e-12):
        raise ValueError("Dice coefficients are not in nonincreasing absolute-value order")

    args.npz.parent.mkdir(parents=True, exist_ok=True)
    args.top_csv.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        args.npz,
        alpha=alpha,
        beta=beta,
        coefficient=coefficients,
        absolute_coefficient=np.abs(coefficients),
        alpha_excitation_rank=alpha_rank,
        beta_excitation_rank=beta_rank,
        excitation_rank=total_rank,
        mixed_spin=mixed_spin,
    )

    limit = min(args.top_k, len(coefficients))
    with args.top_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=(
                "rank",
                "alpha_bits",
                "beta_bits",
                "coefficient",
                "absolute_coefficient",
                "alpha_excitation_rank",
                "beta_excitation_rank",
                "excitation_rank",
                "mixed_spin",
            ),
        )
        writer.writeheader()
        for i in range(limit):
            writer.writerow(
                {
                    "rank": i + 1,
                    "alpha_bits": format(int(alpha[i]), f"0{nspatial}b"),
                    "beta_bits": format(int(beta[i]), f"0{nspatial}b"),
                    "coefficient": format(float(coefficients[i]), ".17g"),
                    "absolute_coefficient": format(float(abs(coefficients[i])), ".17g"),
                    "alpha_excitation_rank": int(alpha_rank[i]),
                    "beta_excitation_rank": int(beta_rank[i]),
                    "excitation_rank": int(total_rank[i]),
                    "mixed_spin": bool(mixed_spin[i]),
                }
            )

    payload = {
        "schema_version": 1,
        "source": str(args.input),
        "source_sha256": sha256(args.input),
        "format": {
            "header": ["int32_le_count", "int32_le_spatial_orbitals"],
            "record": ["float64_le_coefficient", "one_occupancy_byte_per_spatial_orbital"],
            "occupancy_codes": {"0": "empty", "a": "alpha", "b": "beta", "2": "doubly occupied"},
            "spin_order": "alpha=2*i, beta=2*i+1",
            "top_csv_binary_string_convention": "format(mask, '020b'); parse with int(bits, 2) to recover repository orbital-0 least-significant-bit masks",
        },
        "count": int(len(coefficients)),
        "spatial_orbitals": int(nspatial),
        "alpha_electrons": int(alpha_counts[0]),
        "beta_electrons": int(beta_counts[0]),
        "coefficient_norm_squared": float(np.dot(coefficients, coefficients)),
        "top_k_csv_rows": int(limit),
        "excitation_rank_counts": {
            str(rank): int(np.count_nonzero(total_rank == rank))
            for rank in sorted(set(total_rank.tolist()))
        },
        "excitation_rank_coefficient_mass": {
            str(rank): float(np.sum(coefficients[total_rank == rank] ** 2))
            for rank in sorted(set(total_rank.tolist()))
        },
        "mixed_spin_count": int(np.count_nonzero(mixed_spin)),
        "mixed_spin_coefficient_mass": float(np.sum(coefficients[mixed_spin] ** 2)),
        "outputs": {
            "npz": str(args.npz),
            "top_csv": str(args.top_csv),
        },
        "policy": "Dice coefficients and determinant ordering are preserved; this is an export/parser artifact, not a sampler or recovery result.",
    }
    args.manifest.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
