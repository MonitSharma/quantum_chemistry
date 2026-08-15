"""Screen a held-out Dice-guided conditional-hopping sampler.

The correlated layer contains number-preserving operators of the form

    exp[-i theta n_{k,bar(sigma)} (a^dagger_{a,sigma} a_{i,sigma} - h.c.)].

Unlike the MP2-ranked conditional-hopping screen, the controlled hops are
ranked from same-spin single-excitation transitions in the training half of
the Dice export.  The held-out half is used only for prospective validation;
its determinants are never inserted into the circuit, samples, or recovery.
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
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from scripts.qat_phase_b5.dice_bitstrings import bits_to_int
from scripts.qat_phase_b5.run_density_assisted_hopping_screen import (
    apply_controlled_hop,
    load_base,
)
from scripts.qat_phase_b5.run_hamiltonian_correlated_sparse_screen import apply_givens, load_fcidump
from scripts.qat_phase_b5.run_hamiltonian_double_sparse_screen import HF, NELEC, NORB

FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
SUPPORT = ROOT / "results/qat_phase_b5_2fe2s/dice/dice_top_10000.csv"
BASE = ROOT / "results/budget_sqd_2fe2s/circuit_generations.json"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/dice_guided_conditional_hopping_screen.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_support(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        rows = []
        for row in csv.DictReader(handle):
            alpha_key = "alpha_bits" if "alpha_bits" in row else "alpha"
            beta_key = "beta_bits" if "beta_bits" in row else "beta"
            rows.append({
                "alpha": bits_to_int(row[alpha_key]),
                "beta": bits_to_int(row[beta_key]),
                "coefficient": float(row["coefficient"]),
            })
    if len(rows) < 4 or len(rows) % 2:
        raise ValueError("Dice support must contain an even number of rows")
    return rows


def select_balanced(records: list[dict], count: int) -> list[dict]:
    """Cover controls and distinct hops before filling by training score."""
    selected: list[dict] = []
    used_controls: set[int] = set()
    used_hops: set[tuple[int, int]] = set()
    for row in records:
        hop = (int(row["left"]), int(row["right"]))
        if int(row["control"]) not in used_controls and hop not in used_hops:
            selected.append(row)
            used_controls.add(int(row["control"]))
            used_hops.add(hop)
            if len(selected) >= count:
                return selected
    for row in records:
        if row not in selected:
            selected.append(row)
            if len(selected) >= count:
                break
    return selected


def build_records(training: list[dict], eri: np.ndarray) -> dict[int, list[dict]]:
    """Aggregate same-spin single transitions sharing an opposite-spin mask."""
    aggregated: dict[tuple[int, int, int, int], dict] = {}
    for spin in (0, 1):
        groups: defaultdict[int, list[dict]] = defaultdict(list)
        for row in training:
            same = int(row["alpha"] if spin == 0 else row["beta"])
            opposite = int(row["beta"] if spin == 0 else row["alpha"])
            groups[opposite].append({"same": same, "coefficient": float(row["coefficient"])})
        for opposite, group in groups.items():
            # Keep the controlled layer reachable from the frozen HF-centered
            # scaffold: a control must be occupied in the reference HF sector
            # as well as in the training determinant string.
            controls = [index for index in range(NELEC[spin]) if opposite & (1 << index)]
            for left_index, left in enumerate(group):
                for right in group[left_index + 1 :]:
                    holes = int(left["same"] & ~right["same"])
                    particles = int(right["same"] & ~left["same"])
                    if holes.bit_count() != 1 or particles.bit_count() != 1:
                        continue
                    hole = holes.bit_length() - 1
                    particle = particles.bit_length() - 1
                    coupling = float(eri[hole, particle, controls[0], controls[0]]) if controls else 0.0
                    product = float(left["coefficient"] * right["coefficient"])
                    for control in controls:
                        coupling = float(eri[hole, particle, control, control])
                        key = (spin, control, hole, particle)
                        record = aggregated.setdefault(key, {"score": 0.0, "signed": 0.0, "pairs": 0})
                        record["score"] += abs(product) * max(abs(coupling), 1.0e-14)
                        record["signed"] += product * coupling
                        record["pairs"] += 1
    records: dict[int, list[dict]] = {0: [], 1: []}
    for (spin, control, hole, particle), value in aggregated.items():
        records[spin].append({
            "spin": spin,
            "control": control,
            "left": hole,
            "right": particle,
            "score": float(value["score"]),
            "signed_score": float(value["signed"]),
            "training_transition_count": int(value["pairs"]),
        })
    for spin in (0, 1):
        records[spin].sort(key=lambda row: (-row["score"], -abs(row["signed_score"]), row["control"], row["left"], row["right"]))
    return records


def sample_candidate(
    g_edges: list[list[int]],
    g_angles: list[float],
    records: dict[int, list[dict]],
    operator_count: int,
    angle_scale: float,
    givens_pairs: int,
    shots: int,
    seed: int,
    max_states: int,
) -> tuple[np.ndarray, dict]:
    edge_count = min(2 * int(givens_pairs), len(g_edges))
    state: dict[tuple[int, int], complex] = {(HF, HF): 1.0 + 0.0j}
    for edge, theta in zip(g_edges[:edge_count], g_angles[:edge_count]):
        state = apply_givens(state, int(edge[0]), int(edge[1]), -float(theta), max_states)
    chosen = {spin: select_balanced(records[spin], operator_count) for spin in (0, 1)}
    weights = [abs(float(row["signed_score"])) for spin in (0, 1) for row in chosen[spin]]
    maximum = max(weights, default=1.0)
    schedule = []
    for index in range(max(len(chosen[0]), len(chosen[1]))):
        for spin in (0, 1):
            if index >= len(chosen[spin]):
                continue
            row = chosen[spin][index]
            theta = float(angle_scale * row["signed_score"] / maximum)
            state = apply_controlled_hop(state, row, theta, max_states)
            schedule.append({"spin": spin, "control": row["control"], "left": row["left"], "right": row["right"], "theta": theta})
    for edge, theta in reversed(list(zip(g_edges[:edge_count], g_angles[:edge_count]))):
        state = apply_givens(state, int(edge[0]), int(edge[1]), float(theta), max_states)
    keys = list(state)
    probabilities = np.asarray([abs(state[key]) ** 2 for key in keys], dtype=float)
    norm = float(probabilities.sum())
    if not np.isfinite(norm) or norm <= 0.0:
        raise RuntimeError("sparse state has no finite probability mass")
    probabilities /= norm
    rng = np.random.default_rng(int(seed))
    indices = rng.choice(len(keys), size=int(shots), replace=True, p=probabilities)
    rows = np.asarray([Determinant(alpha=keys[index][0], beta=keys[index][1]).to_sqd_convention(NORB) for index in indices], dtype=bool)
    return rows, {
        "state_count": len(keys),
        "state_norm": norm,
        "max_probability": float(probabilities.max()),
        "givens_interactions": 2 * edge_count,
        "controlled_hop_count": len(schedule),
        "schedule": schedule,
    }


def analyze(rows: np.ndarray, h1e: np.ndarray, eri: np.ndarray, ecore: float, heldout: dict[tuple[int, int], float], heldout_mass: float) -> dict:
    determinants = [Determinant.from_sqd_convention(row) for row in rows]
    valid = [det for det in determinants if det.is_valid(*NELEC)]
    canonical = np.asarray([det.to_bool_array(NORB) for det in valid], dtype=bool)
    ordering, ranking = rank_quantum_samples(canonical, nelec=NELEC) if valid else ([], {})
    observed = {(det.alpha, det.beta) for det in valid}
    hits = observed & set(heldout)
    fixed = {}
    for k in (100, 500):
        if len(ordering) < k:
            fixed[str(k)] = {"status": "support_shortfall"}
        else:
            result = solve_exact_joint_subspace(ordering[:k], h1e, eri, ecore, NELEC)
            fixed[str(k)] = {"energy_Eh": float(result.variational_energy), "residual_norm": float(result.residual_norm), "converged": bool(result.converged)}
    hf = get_hf_determinant(*NELEC)
    return {
        "valid_shots": len(valid),
        "unique_valid_determinants": len(ordering),
        "mixed_spin_valid_shots": sum(int(det.alpha != hf.alpha and det.beta != hf.beta) for det in valid),
        "heldout_unique_hits": len(hits),
        "heldout_coefficient_mass_fraction": float(sum(heldout[key] ** 2 for key in hits) / heldout_mass) if heldout_mass else 0.0,
        "ranking": ranking,
        "fixed_budget_variational": fixed,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shots", type=int, default=1000)
    parser.add_argument("--givens-pairs", type=int, default=8)
    parser.add_argument("--operator-count", type=int, default=8)
    parser.add_argument("--angle-scales", nargs="+", type=float, default=[0.15, 0.30, 0.45])
    parser.add_argument("--max-states", type=int, default=2_000_000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    if args.shots <= 0 or args.givens_pairs < 0 or args.operator_count <= 0 or args.max_states <= 0 or any(value <= 0 for value in args.angle_scales):
        parser.error("shots, counts, angles, and max-states must be positive")
    support = load_support(SUPPORT)
    training, heldout = support[0::2], support[1::2]
    heldout_map = {(row["alpha"], row["beta"]): row["coefficient"] for row in heldout}
    heldout_mass = sum(float(row["coefficient"]) ** 2 for row in heldout)
    h1e, eri, ecore = load_fcidump(FCIDUMP)
    records = build_records(training, eri)
    g_edges, g_angles = load_base()
    results, arrays = [], {}
    started_all = time.perf_counter()
    for index, angle_scale in enumerate(args.angle_scales):
        candidate_id = f"dice_conditional_g{args.givens_pairs}_c{args.operator_count}_s{angle_scale:g}"
        started = time.perf_counter()
        row = {"candidate_id": candidate_id, "givens_pairs": int(args.givens_pairs), "operator_count_per_spin": int(args.operator_count), "angle_scale": float(angle_scale), "status": "COMPLETED"}
        try:
            samples, metrics = sample_candidate(g_edges, g_angles, records, args.operator_count, float(angle_scale), args.givens_pairs, args.shots, 20261020 + index, args.max_states)
            arrays[candidate_id] = samples
            row["state_metrics"] = metrics
            row["analysis"] = analyze(samples, h1e, eri, ecore, heldout_map, heldout_mass)
        except Exception as exc:
            row["status"] = "RUNTIME_OR_STATE_LIMIT"
            row["error"] = f"{type(exc).__name__}: {exc}"
        row["wall_time_s"] = time.perf_counter() - started
        results.append(row)
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    archive = output.with_suffix(".npz")
    np.savez_compressed(archive, **{key: value.astype(np.uint8) for key, value in arrays.items()})
    payload = {
        "schema_version": 1,
        "status": "LOCAL_ZERO_HQC_DICE_GUIDED_CONDITIONAL_HOPPING_SCREEN",
        "system": "2fe_2s_30e_20o",
        "fcidump_source": str(FCIDUMP.relative_to(ROOT)),
        "fcidump_sha256": sha256(FCIDUMP),
        "support_source": str(SUPPORT.relative_to(ROOT)),
        "support_sha256": sha256(SUPPORT),
        "givens_source": str(BASE.relative_to(ROOT)),
        "givens_source_sha256": sha256(BASE),
        "split": {"training_rows": len(training), "heldout_rows": len(heldout), "policy": "alternating ranked Dice rows; training ranks controlled hops and heldout validates transfer"},
        "selection_policy": "training-half Dice same-spin single-excitation transitions weighted by coefficient products and canonical FCIDUMP coupling; no held-out or target determinant is inserted",
        "operator_definition": "n_control_opposite_spin times same-spin one-body anti-Hermitian hop",
        "control_policy": "controls are restricted to orbitals occupied in both the training opposite-spin string and the frozen HF sector",
        "ordering": "U_dagger_training_controlled_hops_U",
        "recovery_policy": "frequency-ranked measured support only; no Dice determinant appended",
        "shots_per_candidate": int(args.shots),
        "givens_pairs": int(args.givens_pairs),
        "operator_count_per_spin": int(args.operator_count),
        "angle_scales": [float(value) for value in args.angle_scales],
        "training_record_counts": {"alpha_controlled_beta": len(records[0]), "beta_controlled_alpha": len(records[1])},
        "ranked_training_records": {"alpha_controlled_beta": records[0][: max(1, args.operator_count)], "beta_controlled_alpha": records[1][: max(1, args.operator_count)]},
        "max_states": int(args.max_states),
        "backend": "exact sparse fixed-sector conditional hopping rotations",
        "raw_sample_archive": str(archive.relative_to(ROOT)),
        "raw_sample_archive_sha256": sha256(archive),
        "new_emulator_hqc": 0,
        "new_physical_hqc": 0,
        "provider_calls": 0,
        "resource_policy": {"logical_qubits": 40, "givens_interactions": 4 * int(args.givens_pairs), "controlled_hops": 2 * int(args.operator_count), "native_decomposition_status": "NOT_MEASURED_PROVIDER_NATIVE"},
        "results": results,
        "command": " ".join(sys.argv),
        "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__},
        "wall_time_s": time.perf_counter() - started_all,
    }
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "summary": [{"candidate": row["candidate_id"], "status": row["status"], "states": row.get("state_metrics", {}).get("state_count"), "unique": row.get("analysis", {}).get("unique_valid_determinants"), "heldout_hits": row.get("analysis", {}).get("heldout_unique_hits"), "K100": row.get("analysis", {}).get("fixed_budget_variational", {}).get("100"), "K500": row.get("analysis", {}).get("fixed_budget_variational", {}).get("500")} for row in results], "output": str(output.relative_to(ROOT))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
