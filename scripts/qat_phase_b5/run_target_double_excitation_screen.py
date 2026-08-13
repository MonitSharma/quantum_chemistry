"""Screen a compressed mixed-spin double-excitation sampler locally.

The layer is a Trotterized product of explicitly Jordan--Wigner-mapped
anti-Hermitian mixed-spin double generators.  Generator identities are
selected from the training half of the public natural top-512 support; no
public determinant is appended to measured samples or recovery.  This is a
zero-HQC feasibility and support diagnostic, not a hardware submission.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import subprocess
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.correlated_sampler import _rows_from_cudaq_counts, sector_counts
from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace

NORB = 20
NQ = 40
NELEC = (15, 15)
HF = (1 << 15) - 1
DEFAULT_FCIDUMP = ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_orbital.fcidump"
DEFAULT_SUPPORT = ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_top512_support_rediagonalized.csv"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/target_double_excitation_screen.json"

PAULI_MUL = {
    ("I", "I"): (1.0 + 0.0j, "I"), ("I", "X"): (1.0 + 0.0j, "X"), ("I", "Y"): (1.0 + 0.0j, "Y"), ("I", "Z"): (1.0 + 0.0j, "Z"),
    ("X", "I"): (1.0 + 0.0j, "X"), ("X", "X"): (1.0 + 0.0j, "I"), ("X", "Y"): (1.0j, "Z"), ("X", "Z"): (-1.0j, "Y"),
    ("Y", "I"): (1.0 + 0.0j, "Y"), ("Y", "X"): (-1.0j, "Z"), ("Y", "Y"): (1.0 + 0.0j, "I"), ("Y", "Z"): (1.0j, "X"),
    ("Z", "I"): (1.0 + 0.0j, "Z"), ("Z", "X"): (1.0j, "Y"), ("Z", "Y"): (-1.0j, "X"), ("Z", "Z"): (1.0 + 0.0j, "I"),
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_fcidump(path: Path):
    from pyscf import ao2mo
    from pyscf.tools import fcidump

    parsed = fcidump.read(str(path))
    h1e = np.asarray(parsed.get("H1", parsed.get("h1e")), dtype=float)
    eri_raw = np.asarray(parsed.get("H2", parsed.get("h2e")), dtype=float)
    eri = np.asarray(ao2mo.restore(1, eri_raw, NORB), dtype=float)
    return h1e, eri, float(parsed.get("ecore", parsed.get("ECORE", 0.0)))


def bits_to_int(bits: str) -> int:
    return sum(1 << index for index, value in enumerate(bits) if value == "1")


def load_support(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) != 512:
        raise ValueError("the public natural support must contain 512 rows")
    return [{"alpha": bits_to_int(str(row["alpha"])), "beta": bits_to_int(str(row["beta"])), "coefficient": float(row["coefficient"])} for row in rows]


def select_generators(training: list[dict], count: int) -> list[tuple[int, int, int, int]]:
    scores: Counter[tuple[int, int, int, int]] = Counter()
    for row in training:
        weight = float(row["coefficient"]) ** 2
        alpha = int(row["alpha"])
        beta = int(row["beta"])
        alpha_holes = [i for i in range(15) if (alpha & (1 << i)) == 0]
        alpha_particles = [a for a in range(15, NORB) if alpha & (1 << a)]
        beta_holes = [j for j in range(15) if (beta & (1 << j)) == 0]
        beta_particles = [b for b in range(15, NORB) if beta & (1 << b)]
        for i in alpha_holes:
            for a in alpha_particles:
                for j in beta_holes:
                    for b in beta_particles:
                        scores[(i, a, j, b)] += weight
    selected = [key for key, _ in sorted(scores.items(), key=lambda item: (-item[1], item[0]))[:count]]
    if len(selected) < count:
        fallback = [(i, a, j, b) for i in range(15) for a in range(15, NORB) for j in range(15) for b in range(15, NORB)]
        selected.extend([key for key in fallback if key not in selected][: count - len(selected)])
    return selected


def multiply(left: tuple[str, ...], right: tuple[str, ...]) -> tuple[complex, tuple[str, ...]]:
    phase = 1.0 + 0.0j
    output = []
    for a, b in zip(left, right):
        local_phase, local = PAULI_MUL[(a, b)]
        phase *= local_phase
        output.append(local)
    return phase, tuple(output)


def fermion_terms(mode: int, creation: bool) -> dict[tuple[str, ...], complex]:
    if not 0 <= mode < NQ:
        raise ValueError("mode outside Jordan-Wigner register")
    result = {}
    for local, coefficient in (("X", 0.5), ("Y", -0.5j if creation else 0.5j)):
        string = ["I"] * NQ
        for index in range(mode):
            string[index] = "Z"
        string[mode] = local
        result[tuple(string)] = coefficient
    return result


def operator_product(factors: list[dict[tuple[str, ...], complex]]) -> dict[tuple[str, ...], complex]:
    current = {tuple("I" for _ in range(NQ)): 1.0 + 0.0j}
    for factor in factors:
        next_terms: defaultdict[tuple[str, ...], complex] = defaultdict(complex)
        for left, left_coefficient in current.items():
            for right, right_coefficient in factor.items():
                phase, string = multiply(left, right)
                next_terms[string] += left_coefficient * right_coefficient * phase
        current = dict(next_terms)
    return {string: coefficient for string, coefficient in current.items() if abs(coefficient) > 1e-12}


def mixed_double_generator(i: int, a: int, j: int, b: int) -> list[tuple[str, float]]:
    # T = a†_{a,alpha} a†_{b,beta} a_{j,beta} a_{i,alpha}; generator T-T†.
    terms = operator_product([fermion_terms(a, True), fermion_terms(NORB + b, True), fermion_terms(NORB + j, False), fermion_terms(i, False)])
    output = []
    for string, coefficient in sorted(terms.items()):
        generator_coefficient = coefficient - coefficient.conjugate()
        if abs(generator_coefficient.real) > 1e-10:
            raise RuntimeError("anti-Hermitian generator has a real Pauli coefficient")
        imaginary = float(generator_coefficient.imag)
        if abs(imaginary) > 1e-12:
            # CUDA-Q exp_pauli(phi,P) implements exp(-i phi P).
            output.append(("".join(string), float(-imaginary)))
    return output


def sample(generators: list[tuple[int, int, int, int]], angle_scale: float, reps: int, shots: int, seed: int) -> np.ndarray:
    import cudaq

    kernel = cudaq.make_kernel()
    qubits = kernel.qalloc(NQ)
    for q in list(range(15)) + list(range(NORB, NORB + 15)):
        kernel.x(qubits[q])
    pauli_generators = [(mixed_double_generator(*generator), generator) for generator in generators]
    for _ in range(reps):
        for paulis, _ in pauli_generators:
            for pauli, coefficient in paulis:
                kernel.exp_pauli(float(angle_scale * coefficient), qubits, pauli)
    cudaq.set_target("tensornet")
    if hasattr(cudaq, "set_random_seed"):
        cudaq.set_random_seed(int(seed))
    counts = cudaq.sample(kernel, shots_count=int(shots))
    return _rows_from_cudaq_counts(counts, shots)


def analyze(rows, h1e, eri, ecore, heldout: list[dict]) -> dict:
    determinants = [Determinant.from_sqd_convention(row) for row in rows]
    valid = [det for det in determinants if det.is_valid(*NELEC)]
    canonical = np.asarray([det.to_bool_array(NORB) for det in valid], dtype=bool)
    ordering, ranking = rank_quantum_samples(canonical, nelec=NELEC) if valid else ([], {})
    heldout_keys = {(int(row["alpha"]), int(row["beta"])) for row in heldout}
    measured_keys = {(det.alpha, det.beta) for det in ordering}
    target_hits = measured_keys & heldout_keys
    fixed = {}
    for k in (100, 500):
        if len(ordering) < k:
            fixed[str(k)] = {"status": "support_shortfall"}
        else:
            result = solve_exact_joint_subspace(ordering[:k], h1e, eri, ecore, NELEC)
            fixed[str(k)] = {"energy_Eh": float(result.variational_energy), "residual_norm": float(result.residual_norm), "converged": bool(result.converged)}
    hf = get_hf_determinant(*NELEC)
    return {"sector_metrics": sector_counts(rows), "unique_valid_determinants": len(ordering), "mixed_spin_valid_shots": sum(int(det.alpha != hf.alpha and det.beta != hf.beta) for det in valid), "heldout_support_hits": len(target_hits), "heldout_support_hit_fraction": len(target_hits) / len(heldout_keys) if heldout_keys else 0.0, "ranking": ranking, "fixed_budget_variational": fixed}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fcidump", type=Path, default=DEFAULT_FCIDUMP)
    parser.add_argument("--support", type=Path, default=DEFAULT_SUPPORT)
    parser.add_argument("--shots", type=int, default=1000)
    parser.add_argument("--generator-count", type=int, default=8)
    parser.add_argument("--angle-scales", nargs="+", type=float, default=[0.15, 0.30, 0.45])
    parser.add_argument("--reps", type=int, default=1)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    fcidump = args.fcidump if args.fcidump.is_absolute() else ROOT / args.fcidump
    support = args.support if args.support.is_absolute() else ROOT / args.support
    output = args.output if args.output.is_absolute() else ROOT / args.output
    h1e, eri, ecore = load_fcidump(fcidump)
    support_rows = load_support(support)
    generators = select_generators(support_rows[:256], args.generator_count)
    generator_pauli_counts = {":".join(str(value) for value in generator): len(mixed_double_generator(*generator)) for generator in generators}
    results, arrays = [], {}
    started_all = time.perf_counter()
    for index, angle_scale in enumerate(args.angle_scales):
        started = time.perf_counter()
        rows = sample(generators, float(angle_scale), args.reps, args.shots, 20260818 + index)
        arrays[f"double_excitation_scale_{angle_scale:g}"] = rows
        row = analyze(rows, h1e, eri, ecore, support_rows[256:])
        row.update({"angle_scale": float(angle_scale), "repetitions": args.reps, "wall_time_s": time.perf_counter() - started})
        results.append(row)
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in arrays.items()})
    payload = {"schema_version": 1, "status": "LOCAL_ZERO_HQC_TARGET_DOUBLE_EXCITATION_SCREEN", "system": "2fe_2s_30e_20o", "basis": "public Davidson natural-orbital representation", "fcidump_source": str(fcidump.relative_to(ROOT)), "fcidump_sha256": sha256(fcidump), "support_source": str(support.relative_to(ROOT)), "support_sha256": sha256(support), "split": {"training_rows": 256, "heldout_rows": 256, "split_policy": "published row order; training only for generator selection"}, "generator_count": len(generators), "generators_alpha_hole_particle_beta_hole_particle": [list(generator) for generator in generators], "pauli_terms_per_generator": generator_pauli_counts, "shots_per_candidate": args.shots, "repetitions": args.reps, "backend": "cudaq_tensornet_direct", "proposal_policy": "mixed-spin double generators selected from training-half target transitions; public determinants are not appended to measured samples or recovery", "command": " ".join(sys.argv), "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(), "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__}, "new_emulator_hqc": 0, "new_physical_hqc": 0, "provider_calls": 0, "raw_sample_archive": str(archive.relative_to(ROOT)), "results": results, "wall_time_s": time.perf_counter() - started_all}
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "generators": generators, "summary": [{"scale": row["angle_scale"], "unique": row["unique_valid_determinants"], "mixed": row["mixed_spin_valid_shots"], "heldout_hits": row["heldout_support_hits"], "K100": row["fixed_budget_variational"].get("100"), "K500": row["fixed_budget_variational"].get("500")} for row in results], "output": str(output.relative_to(ROOT))}, indent=2))


if __name__ == "__main__":
    raise SystemExit(main())
