"""Matched local 16q pilot across the three N2 geometries.

The circuit architecture and recovery policy are frozen before evaluation:
two spanning-LUCJ repetitions, the exact 16q Helios-winner interaction graph,
HF-initialized one-iteration S-CORE, no determinant cap, and recovery seed 0.
CCSD amplitudes and Hamiltonians remain geometry/basis specific.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

WORKSPACE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(WORKSPACE / "chemistry" / "sqd"))
sys.path.insert(0, str(WORKSPACE / "chemistry" / "reduced"))

from lucj import build_lucj  # noqa: E402
from lucj_to_guppy import lucj_qiskit_circuit  # noqa: E402
from optimize_n2_scaling import (  # noqa: E402
    score_recovery_detailed,
    shot_diagnostics,
)
from run_n2_tournament import circuit_fingerprint, load_system  # noqa: E402
from run_reduced import inject_bitflip, postselect_energy, sample  # noqa: E402

SAME_SPIN_PAIRS = (
    (0, 7),
    (6, 7),
    (1, 7),
    (2, 7),
    (5, 7),
    (4, 7),
    (3, 7),
)
OPPOSITE_SPIN_PAIRS = tuple((i, i) for i in range(8)) + SAME_SPIN_PAIRS


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--systems-root", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--shots", type=int, nargs="+", default=[500, 2000])
    parser.add_argument("--sampling-seeds", type=int, nargs="+", default=[1, 2, 3])
    parser.add_argument("--noise", type=float, default=0.03)
    parser.add_argument("--factorization-maxiter", type=int, default=150)
    parser.add_argument(
        "--include-r3-natural",
        action="store_true",
        help="Include the R=3.0 DMRG-natural active-space diagnostic",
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
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def stable_id(value: dict) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()[:16]


def system_specs(root: Path, include_natural: bool) -> list[dict]:
    specs = [
        {"geometry": 1.1, "basis": "canonical_frontier"},
        {"geometry": 1.5, "basis": "canonical_frontier"},
        {"geometry": 3.0, "basis": "canonical_frontier"},
    ]
    if include_natural:
        specs.append({"geometry": 3.0, "basis": "dmrg_natural_frontier"})
    for spec in specs:
        directory = root / f"R{spec['geometry']:.1f}" / spec["basis"]
        spec["system_path"] = directory / "n2_16q.npz"
        spec["report_path"] = directory / "n2_16q.json"
        if not spec["system_path"].is_file() or not spec["report_path"].is_file():
            raise FileNotFoundError(directory)
    return specs


def summarize(payload: dict, path: Path) -> None:
    groups = defaultdict(list)
    for row in payload["rows"]:
        groups[
            (
                row["geometry_angstrom"],
                row["basis_variant"],
                row["noise_model"],
                row["shots"],
            )
        ].append(row)
    lines = [
        "# N2 matched 16q three-geometry local pilot",
        "",
        "Frozen architecture: exact 16q Helios-winner spanning graph, two LUCJ "
        "repetitions. Frozen recovery: HF initialization, one S-CORE iteration, "
        "no cap, recovery seed 0.",
        "",
        "| R (A) | Basis | Samples | Shots | S-CORE error (mHa) | "
        "Postselection error (mHa) | Valid % | Joint dets | 2q gates |",
        "|---:|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for key, members in sorted(groups.items()):
        score = np.asarray([row["score"]["error_mHa"] for row in members])
        post = np.asarray([row["postselection"]["error_mHa"] for row in members])
        valid = np.asarray([row["diagnostics"]["valid_shots_pct"] for row in members])
        joint = np.asarray(
            [row["score"]["recovered_joint_configurations"] for row in members]
        )
        lines.append(
            f"| {key[0]:.1f} | {key[1]} | {key[2]} | {key[3]} | "
            f"{score.mean():.3f} ± {score.std():.3f} | "
            f"{post.mean():.3f} ± {post.std():.3f} | "
            f"{valid.mean():.1f} | {joint.mean():.1f} | "
            f"{members[0]['circuit']['two_qubit_gates']} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    args = parse_args()
    if any(value < 1 for value in args.shots):
        raise ValueError("Shot counts must be positive")
    if not 0 <= args.noise < 1:
        raise ValueError("Noise must be in [0,1)")
    systems_root = args.systems_root.expanduser().resolve()
    out_dir = args.out_dir.expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    pairs = (SAME_SPIN_PAIRS, OPPOSITE_SPIN_PAIRS)
    rows = []
    manifest_systems = []
    for spec in system_specs(systems_root, args.include_r3_natural):
        system = load_system(spec["system_path"])
        if system["norb"] != 8 or tuple(system["nelec"]) != (4, 4):
            raise RuntimeError(f"Not a 16q CAS(8e,8o): {spec['system_path']}")
        report = json.loads(spec["report_path"].read_text(encoding="utf-8"))
        operator, _ = build_lucj(
            system["t1"],
            system["t2"],
            system["norb"],
            n_reps=2,
            interaction_pairs=pairs,
            optimize=True,
            optimize_options={"maxiter": args.factorization_maxiter},
        )
        circuit = lucj_qiskit_circuit(operator, system["norb"], system["nelec"])
        circuit_record = {
            "architecture": "frozen_16q_spanning_helios_winner_graph",
            "n_reps": 2,
            "same_spin_pairs": [list(pair) for pair in SAME_SPIN_PAIRS],
            "opposite_spin_pairs": [list(pair) for pair in OPPOSITE_SPIN_PAIRS],
            "two_qubit_gates": int(
                sum(item.operation.num_qubits == 2 for item in circuit.data)
            ),
            "sha256": circuit_fingerprint(circuit),
        }
        manifest_systems.append(
            {
                "geometry_angstrom": spec["geometry"],
                "basis_variant": spec["basis"],
                "system_path": str(spec["system_path"]),
                "system_sha256": sha256_file(spec["system_path"]),
                "reference_report_path": str(spec["report_path"]),
                "reference_report_sha256": sha256_file(spec["report_path"]),
                "reference": report,
                "circuit": circuit_record,
            }
        )
        for seed in sorted(set(args.sampling_seeds)):
            sample_key = {
                "system_sha256": sha256_file(spec["system_path"]),
                "circuit_sha256": circuit_record["sha256"],
                "sampling_seed": seed,
                "max_shots": max(args.shots),
                "noise": args.noise,
            }
            sample_path = out_dir / "samples" / f"{stable_id(sample_key)}.npz"
            sample_path.parent.mkdir(parents=True, exist_ok=True)
            if sample_path.is_file():
                with np.load(sample_path, allow_pickle=False) as archive:
                    raw, noisy = archive["raw"], archive["noisy"]
            else:
                raw = sample(circuit, max(args.shots), seed=seed)
                noisy = inject_bitflip(raw, args.noise, seed=1000003 + seed)
                np.savez_compressed(sample_path, raw=raw, noisy=noisy)
            for label, stream in (("ideal_local", raw), ("bitflip_proxy", noisy)):
                for shots_count in sorted(set(args.shots)):
                    subset = stream[:shots_count]
                    diagnostics = shot_diagnostics(subset, system)
                    post_energy, _ = postselect_energy(subset, system)
                    score = score_recovery_detailed(
                        subset,
                        system,
                        n_iter=1,
                        seed=0,
                        initialization="hf",
                        cap=0,
                    )
                    rows.append(
                        {
                            "geometry_angstrom": spec["geometry"],
                            "basis_variant": spec["basis"],
                            "sampling_seed": seed,
                            "noise_model": label,
                            "noise_probability": 0.0 if label == "ideal_local" else args.noise,
                            "shots": shots_count,
                            "sample_path": str(sample_path),
                            "diagnostics": diagnostics,
                            "postselection": {
                                "energy_Ha": float(post_energy),
                                "error_mHa": float(
                                    (post_energy - system["e_fci"]) * 1000
                                ),
                            },
                            "score": score,
                            "circuit": circuit_record,
                        }
                    )
            print(
                f"R={spec['geometry']:.1f} {spec['basis']} seed={seed} complete",
                flush=True,
            )
    payload = {
        "schema_version": 1,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "scientific_scope": (
            "Matched local pilot only; the bit-flip stream is a proxy and is not "
            "reported as Helios-1E emulator data."
        ),
        "frozen_policy": {
            "architecture": "exact 16q Helios-winner spanning graph",
            "n_reps": 2,
            "recovery_initialization": "hf",
            "recovery_iterations": 1,
            "recovery_cap": 0,
            "recovery_seed": 0,
        },
        "shot_counts": sorted(set(args.shots)),
        "sampling_seeds": sorted(set(args.sampling_seeds)),
        "systems": manifest_systems,
        "rows": rows,
    }
    atomic_json(out_dir / "THREE_GEOMETRY_PILOT_RESULTS.json", payload)
    summarize(payload, out_dir / "THREE_GEOMETRY_PILOT_SUMMARY.md")
    print(f"Results: {out_dir / 'THREE_GEOMETRY_PILOT_RESULTS.json'}")


if __name__ == "__main__":
    main()
