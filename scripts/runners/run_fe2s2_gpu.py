"""Sample the checked-in 40-qubit Fe2S2 circuit with CUDA-Q MPS."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
from qiskit import qpy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "chemistry" / "sqd"))
sys.path.insert(0, str(ROOT / "chemistry" / "reduced"))

from cudaq_bridge import qiskit_to_cudaq


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shots", type=int, default=200)
    parser.add_argument("--chunk", type=int, default=50)
    parser.add_argument("--bond-dimension", type=int, default=256)
    parser.add_argument("--abs-cutoff", default="1e-8")
    parser.add_argument("--relative-cutoff", default="1e-8")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "analysis_fe2s2" / "gpu_mps_results")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--circuit", type=Path, default=ROOT / "analysis_fe2s2" / "fe2s2_spanning_r1.qpy")
    return parser.parse_args()


def counts_to_array(result) -> np.ndarray:
    rows: list[list[int]] = []
    for bitstring, count in result.items():
        bits = [int(bit) for bit in reversed(bitstring)]
        rows.extend([bits] * int(count))
    return np.asarray(rows, dtype=np.int8)


def main() -> None:
    args = parse_args()
    if args.shots <= 0 or args.chunk <= 0:
        raise ValueError("--shots and --chunk must be positive")
    if args.bond_dimension <= 0:
        raise ValueError("--bond-dimension must be positive")

    args.circuit = args.circuit.expanduser().resolve()
    args.output_dir = args.output_dir.expanduser().resolve()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    shots_path = args.output_dir / "raw_shots.npy"
    metadata_path = args.output_dir / "metadata.json"

    if args.resume and shots_path.is_file():
        shots_arr = np.load(shots_path, allow_pickle=False).astype(np.int8, copy=False)
        if len(shots_arr) >= args.shots:
            print(f"Resume complete: {len(shots_arr)} shots already available at {shots_path}")
            return
    else:
        shots_arr = np.empty((0, 0), dtype=np.int8)

    os.environ["CUDAQ_MPS_MAX_BOND"] = str(args.bond_dimension)
    os.environ["CUDAQ_MPS_ABS_CUTOFF"] = str(args.abs_cutoff)
    os.environ["CUDAQ_MPS_RELATIVE_CUTOFF"] = str(args.relative_cutoff)

    import cudaq

    print(f"Loading Fe2S2 circuit from {args.circuit}")
    with args.circuit.open("rb") as handle:
        qc = qpy.load(handle)[0]
    print(f"Loaded circuit with {qc.num_qubits} qubits.")
    measured = qc.copy()
    measured.measure_all()
    kernel = qiskit_to_cudaq(measured)
    cudaq.set_target("tensornet-mps")

    while len(shots_arr) < args.shots:
        request = min(args.chunk, args.shots - len(shots_arr))
        print(f"Sampling chunk of {request} shots ({len(shots_arr)}/{args.shots} complete)...", flush=True)
        chunk = counts_to_array(cudaq.sample(kernel, shots_count=request))
        if shots_arr.size == 0:
            shots_arr = chunk
        else:
            shots_arr = np.concatenate([shots_arr, chunk], axis=0)
        np.save(shots_path, shots_arr)
        with metadata_path.open("w", encoding="utf-8") as handle:
            json.dump({
                "circuit": str(args.circuit), "n_qubits": int(qc.num_qubits),
                "shots": int(len(shots_arr)), "target": "tensornet-mps",
                "chunk": args.chunk, "bond_dimension": args.bond_dimension,
                "abs_cutoff": str(args.abs_cutoff), "relative_cutoff": str(args.relative_cutoff),
                "posthoc_permutation_seed": None,
            }, handle, indent=2)
            handle.write("\n")
    print(f"Successfully sampled {len(shots_arr)} shots on Fe2S2 using tensornet-mps.")
    print(f"Saved shots to {shots_path}")


if __name__ == "__main__":
    main()
