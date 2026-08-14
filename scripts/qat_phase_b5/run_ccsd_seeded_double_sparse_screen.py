"""Screen a CCSD-amplitude-seeded sparse paired-double sampler locally.

This is a zero-HQC alternative correlated-sampler diagnostic.  The CCSD seed
is retained only as a parameter-initialization heuristic because the archived
CCSD calculation is unconverged; it is never treated as a variational
reference and no CCSD determinants are inserted into the proposal or recovery
space.  The sparse simulator applies number-preserving mixed-spin double
rotations directly in the canonical (15,15) sector.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import Determinant
from scripts.qat_phase_b5.run_canonical_givens_double_sparse_screen import analyze
from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import (
    HF,
    NELEC,
    NORB,
    apply_rotation,
    load_fcidump,
)

FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
CCSD_SEED = ROOT / "results/fe2s2_classical/fe2s2_ccsd_seed.npz"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/ccsd_seeded_double_sparse_screen.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_ccsd_records() -> tuple[list[dict], bool, float]:
    with np.load(CCSD_SEED, allow_pickle=False) as archive:
        t2 = np.asarray(archive["t2"], dtype=float)
        converged = bool(np.asarray(archive["ccsd_converged"]).item())
        energy = float(np.asarray(archive["e_ccsd"]).item())
    if t2.shape != (15, 15, 5, 5):
        raise ValueError(f"unexpected CCSD t2 shape: {t2.shape}")
    records = []
    for i in range(15):
        for j in range(15):
            for a in range(5):
                for b in range(5):
                    amplitude = float(t2[i, j, a, b])
                    if abs(amplitude) <= 1e-12:
                        continue
                    records.append(
                        {
                            "generator": [i, 15 + a, j, 15 + b],
                            "ccsd_amplitude": amplitude,
                            "score": abs(amplitude),
                        }
                    )
    records.sort(key=lambda row: (-row["score"], row["generator"]))
    return records, converged, energy


def sample_candidate(records: list[dict], count: int, scale: float, shots: int, seed: int, max_states: int) -> tuple[np.ndarray, dict]:
    selected = records[: int(count)]
    max_score = float(records[0]["score"])
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    for record in selected:
        generator = tuple(int(value) for value in record["generator"])
        angle = float(scale * record["ccsd_amplitude"] / max_score)
        state = apply_rotation(state, generator, angle, max_states)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    if not np.isfinite(norm) or norm <= 0.0:
        raise RuntimeError("sparse state has no finite probability mass")
    probabilities /= norm
    rng = np.random.default_rng(int(seed))
    indices = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    rows = np.asarray(
        [
            Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB)
            for index in indices
        ],
        dtype=bool,
    )
    return rows, {
        "state_count": len(keys),
        "state_norm": norm,
        "max_probability": float(probabilities.max()),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shots", type=int, default=5000)
    parser.add_argument("--generator-counts", nargs="+", type=int, default=[8, 16, 32, 64])
    parser.add_argument("--angle-scales", nargs="+", type=float, default=[0.30, 0.60])
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.max_states <= 0 or any(value <= 0 for value in args.generator_counts + args.angle_scales):
        parser.error("shots, generator counts, angle scales, and max-states must be positive")
    h1e, eri, ecore = load_fcidump(FCIDUMP)
    records, ccsd_converged, ccsd_energy = load_ccsd_records()
    rows_by_candidate: dict[str, np.ndarray] = {}
    results = []
    started_all = time.perf_counter()
    for count in args.generator_counts:
        for scale in args.angle_scales:
            candidate_id = f"ccsd_double_sparse_J{count}_S{scale:g}"
            started = time.perf_counter()
            row = {
                "candidate_id": candidate_id,
                "generator_count": int(count),
                "angle_scale": float(scale),
                "status": "COMPLETED",
            }
            try:
                samples, state_metrics = sample_candidate(
                    records, int(count), float(scale), args.shots,
                    20260830 + len(results), args.max_states,
                )
                rows_by_candidate[candidate_id] = samples
                row["state_metrics"] = state_metrics
                row["analysis"] = analyze(samples, h1e, eri, ecore)
            except Exception as exc:
                row["status"] = "RUNTIME_OR_STATE_LIMIT"
                row["error"] = f"{type(exc).__name__}: {exc}"
            row["wall_time_s"] = time.perf_counter() - started
            results.append(row)
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in rows_by_candidate.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_CCSD_SEEDED_DOUBLE_SPARSE_SCREEN",
        "system": "2fe_2s_30e_20o",
        "fcidump_source": str(FCIDUMP.relative_to(ROOT)),
        "fcidump_sha256": sha256(FCIDUMP),
        "ccsd_seed_source": str(CCSD_SEED.relative_to(ROOT)),
        "ccsd_seed_sha256": sha256(CCSD_SEED),
        "ccsd_converged": ccsd_converged,
        "ccsd_energy_Eh_diagnostic_only": ccsd_energy,
        "selection_policy": "largest archived absolute CCSD t2 amplitudes; unconverged CCSD is initialization-only; no public or DMRG determinant support is used",
        "recovery_policy": "frequency-ranked measured support only; no CCSD or Hamiltonian-ranked determinant padding",
        "shots_per_candidate": int(args.shots),
        "generator_counts": [int(value) for value in args.generator_counts],
        "angle_scales": [float(value) for value in args.angle_scales],
        "max_states": int(args.max_states),
        "backend": "exact sparse fixed-sector fermionic double rotations",
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "results": results,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "wall_time_s": time.perf_counter() - started_all,
    }
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": payload["status"],
        "summary": [
            {
                "candidate": row["candidate_id"],
                "status": row["status"],
                "unique": row.get("analysis", {}).get("unique_valid_determinants"),
                "K100": row.get("analysis", {}).get("fixed_budget_variational", {}).get("100"),
                "K500": row.get("analysis", {}).get("fixed_budget_variational", {}).get("500"),
            }
            for row in results
        ],
        "output": str(output.relative_to(ROOT)),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
