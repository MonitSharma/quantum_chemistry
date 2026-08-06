"""Fixed AutoSQD replay evaluator for immutable CUDA-Q shot pools."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import os
import tempfile
from pathlib import Path
from typing import Any

import numpy as np


BASELINE_CHUNK = 64
BASELINE_RECOVERY = {"n_iter": 1, "determinant_cap": 128}


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def stable_seed(*parts: object) -> int:
    digest = hashlib.sha256("|".join(map(str, parts)).encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "little") % (2**32 - 1)


def atomic_json(path: Path, payload: dict[str, Any]) -> None:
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


def append_jsonl(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, allow_nan=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def load_policy(path: Path):
    spec = importlib.util.spec_from_file_location("_autosqd_policy", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot import policy module: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    required = (
        "choose_candidate",
        "choose_chunk_size",
        "recovery_configuration",
        "should_stop",
    )
    missing = [name for name in required if not hasattr(module, name)]
    if missing:
        raise RuntimeError(f"Policy is missing functions: {missing}")
    return module


def bitflip_proxy(shots: np.ndarray, probability: float, seed: int) -> np.ndarray:
    if probability <= 0.0:
        return np.asarray(shots, dtype=np.int8)
    rng = np.random.default_rng(seed)
    flips = rng.random(shots.shape) < probability
    return np.where(flips, 1 - shots, shots).astype(np.int8)


def particle_valid_mask(shots: np.ndarray, norb: int, nelec: tuple[int, int]) -> np.ndarray:
    shots = np.asarray(shots, dtype=np.int8)
    return (
        (shots[:, :norb].sum(axis=1) == nelec[0])
        & (shots[:, norb : 2 * norb].sum(axis=1) == nelec[1])
    )


def rows_as_keys(rows: np.ndarray) -> set[bytes]:
    array = np.ascontiguousarray(rows, dtype=np.uint8)
    return {row.tobytes() for row in array}


def public_candidate_view(stats: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "candidate_id": candidate_id,
            "pulls": row["pulls"],
            "shots": row["shots"],
            "available_shots": row["available_shots"],
            "exhausted": row["available_shots"] <= 0,
            "mean_novelty": row["novelty_sum"] / max(1, row["pulls"]),
            "mean_valid_fraction": row["valid_sum"] / max(1, row["pulls"]),
            "energy_gain_mha_per_1000_shots": 1000.0 * row["energy_gain_mha"] / max(1, row["shots"]),
            "two_qubit_gates": row["two_qubit_gates"],
        }
        for candidate_id, row in sorted(stats.items())
    ]


def equal_choice(state: dict[str, Any], candidates: list[dict[str, Any]]) -> str:
    index = state["round_index"] % len(candidates)
    return sorted(candidates, key=lambda row: row["candidate_id"])[index]["candidate_id"]


def novelty_choice(state: dict[str, Any], candidates: list[dict[str, Any]]) -> str:
    untried = [candidate for candidate in candidates if candidate["pulls"] == 0]
    if untried:
        return min(untried, key=lambda row: (row["two_qubit_gates"], row["candidate_id"]))["candidate_id"]
    return max(
        candidates,
        key=lambda row: (row["mean_novelty"], row["mean_valid_fraction"], -row["two_qubit_gates"]),
    )["candidate_id"]


def baseline_should_stop(state: dict[str, Any]) -> bool:
    """Fixed stopping rule for baselines; editable policy cannot alter it."""
    return state["total_shots"] >= state["shot_budget"]


def run_replay(*, system: dict[str, Any], pools: dict[str, np.ndarray], candidate_metadata: dict[str, dict[str, Any]], policy_module, policy_kind: str, shot_budget: int, default_chunk: int, noise_probability: float, recovery_seed: int, output_dir: Path) -> dict[str, Any]:
    from sqd_recovery import score_recovery

    output_dir.mkdir(parents=True, exist_ok=True)
    run_config = {
        "policy_kind": policy_kind,
        "shot_budget": shot_budget,
        "default_chunk": default_chunk,
        "noise_probability": noise_probability,
        "recovery_seed": recovery_seed,
        "system_sha256": system.get("_system_sha256"),
        "pool_hashes": {key: file_sha256(Path(value)) if isinstance(value, (str, Path)) else hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest() for key, value in sorted(pools.items())},
    }
    config_hash = hashlib.sha256(json.dumps(run_config, sort_keys=True).encode()).hexdigest()
    events_path = output_dir / "events.jsonl"
    summary_path = output_dir / "summary.json"
    if summary_path.is_file() and events_path.is_file():
        existing = json.loads(summary_path.read_text(encoding="utf-8"))
        if existing.get("completed") and existing.get("config_hash") == config_hash and existing.get("events_sha256") == file_sha256(events_path):
            return existing
    if events_path.exists():
        events_path.unlink()

    noisy_pools = {
        candidate_id: bitflip_proxy(shots, noise_probability, stable_seed(candidate_id, recovery_seed, noise_probability))
        for candidate_id, shots in pools.items()
    }
    cursor = {candidate_id: 0 for candidate_id in pools}
    stats = {
        candidate_id: {
            "pulls": 0, "shots": 0, "novelty_sum": 0.0, "valid_sum": 0.0,
            "energy_gain_mha": 0.0,
            "two_qubit_gates": int(candidate_metadata[candidate_id].get("two_qubit_gates", 0)),
            "available_shots": len(pools[candidate_id]),
        }
        for candidate_id in pools
    }
    accumulated: list[np.ndarray] = []
    global_seen: set[bytes] = set()
    energy_history: list[float] = []
    best_energy = float("inf")
    stagnant_rounds = 0
    round_index = 0
    last_global_novelty = 1.0

    while True:
        candidates = public_candidate_view(stats)
        available_candidates = [candidate for candidate in candidates if not candidate["exhausted"]]
        if not available_candidates:
            break
        state = {
            "round_index": round_index,
            "total_shots": sum(row["shots"] for row in stats.values()),
            "shot_budget": shot_budget,
            "default_chunk": default_chunk,
            "energy_ha": energy_history[-1] if energy_history else None,
            "best_energy_ha": best_energy if math.isfinite(best_energy) else None,
            "stagnant_rounds": stagnant_rounds,
            "global_recent_novelty": last_global_novelty,
            "candidates": available_candidates,
        }
        should_stop = policy_module.should_stop if policy_kind == "experiment" else baseline_should_stop
        if round_index > 0 and should_stop(state):
            break
        if policy_kind == "equal":
            candidate_id = equal_choice(state, available_candidates)
        elif policy_kind == "novelty":
            candidate_id = novelty_choice(state, available_candidates)
        elif policy_kind == "experiment":
            candidate_id = policy_module.choose_candidate(state, available_candidates)
        else:
            raise ValueError(f"Unknown policy kind: {policy_kind}")
        if candidate_id not in pools:
            raise ValueError(f"Policy selected unknown candidate: {candidate_id}")

        chunk_size = int(policy_module.choose_chunk_size(state) if policy_kind == "experiment" else BASELINE_CHUNK)
        chunk_size = min(chunk_size, shot_budget - int(state["total_shots"]))
        if chunk_size <= 0:
            break
        available = len(noisy_pools[candidate_id]) - cursor[candidate_id]
        chunk_size = min(chunk_size, available)
        if chunk_size <= 0:
            stats[candidate_id]["pulls"] += 1
            round_index += 1
            if all(cursor[key] >= len(noisy_pools[key]) for key in pools):
                break
            continue

        start = cursor[candidate_id]
        stop = start + chunk_size
        chunk = noisy_pools[candidate_id][start:stop]
        cursor[candidate_id] = stop
        accumulated.append(chunk)
        valid_mask = particle_valid_mask(chunk, system["norb"], system["nelec"])
        valid_chunk = chunk[valid_mask]
        valid_fraction = float(valid_mask.mean()) if len(chunk) else 0.0
        keys = rows_as_keys(valid_chunk)
        new_keys = keys.difference(global_seen)
        global_seen.update(keys)
        novelty = len(new_keys) / max(1, len(valid_chunk))
        last_global_novelty = novelty

        all_shots = np.concatenate(accumulated, axis=0)
        recovery_state = dict(state)
        recovery_state["total_shots"] = len(all_shots)
        recovery = policy_module.recovery_configuration(recovery_state) if policy_kind == "experiment" else BASELINE_RECOVERY
        n_iter = int(recovery.get("n_iter", 1))
        determinant_cap = recovery.get("determinant_cap")
        determinant_cap = None if determinant_cap is None else int(determinant_cap)
        previous_energy = energy_history[-1] if energy_history else None
        energy, recovery_history, subspace_size = score_recovery(
            all_shots, system["h1e"], system["eri"], system["norb"], system["nelec"],
            ecore=system["ecore"], spin_sq=0.0, n_iter=n_iter,
            seed=recovery_seed + round_index, determinant_cap=determinant_cap,
        )
        energy = float(energy)
        energy_history.append(energy)
        gain_mha = max(0.0, (previous_energy - energy) * 1000.0) if previous_energy is not None else 0.0
        if energy < best_energy - 1.0e-6:
            best_energy = energy
            stagnant_rounds = 0
        else:
            stagnant_rounds += 1
        arm = stats[candidate_id]
        arm["pulls"] += 1
        arm["shots"] += chunk_size
        arm["novelty_sum"] += novelty
        arm["valid_sum"] += valid_fraction
        arm["energy_gain_mha"] += gain_mha
        append_jsonl(events_path, {
            "round": round_index, "candidate_id": candidate_id, "chunk_shots": chunk_size,
            "total_shots": len(all_shots), "valid_fraction": valid_fraction,
            "new_valid_determinants": len(new_keys), "global_valid_support": len(global_seen),
            "novelty": novelty, "energy_ha": energy, "best_energy_ha": best_energy,
            "energy_gain_mha": gain_mha,
            "recovery_history_ha": [float(value) for value in recovery_history],
            "subspace_size": int(subspace_size),
            "recovery": {"n_iter": n_iter, "determinant_cap": determinant_cap, "seed": recovery_seed + round_index},
        })
        round_index += 1
        if len(all_shots) >= shot_budget:
            break

    reference = system.get("e_fci")
    endpoint = []
    if accumulated:
        final_shots = np.concatenate(accumulated, axis=0)
        final_config = {"n_iter": 2, "determinant_cap": 256}
        for final_seed in range(5):
            final_energy, _, _ = score_recovery(
                final_shots, system["h1e"], system["eri"], system["norb"], system["nelec"],
                ecore=system["ecore"], spin_sq=0.0, n_iter=final_config["n_iter"],
                seed=final_seed, determinant_cap=final_config["determinant_cap"],
            )
            endpoint.append(float(final_energy))
    endpoint_abs_errors = [abs(value - float(reference)) * 1000.0 for value in endpoint] if reference is not None else []
    endpoint_signed_errors = [(value - float(reference)) * 1000.0 for value in endpoint] if reference is not None else []
    summary = {
        "completed": True,
        "config_hash": config_hash,
        "policy_kind": policy_kind,
        "policy_name": getattr(policy_module, "POLICY_NAME", policy_kind),
        "shot_budget": shot_budget,
        "shots_consumed": sum(row["shots"] for row in stats.values()),
        "rounds": round_index,
        "noise_probability": noise_probability,
        "final_energy_ha": energy_history[-1] if energy_history else None,
        "best_energy_ha": best_energy if math.isfinite(best_energy) else None,
        "reference_energy_ha": float(reference) if reference is not None else None,
        "best_error_mha": ((best_energy - float(reference)) * 1000.0 if reference is not None and math.isfinite(best_energy) else None),
        "endpoint_energies_ha": endpoint,
        "endpoint_signed_error_mha": endpoint_signed_errors,
        "endpoint_absolute_error_mha": endpoint_abs_errors,
        "endpoint_variational_violation_mha": [max(0.0, -value) for value in endpoint_signed_errors],
        "endpoint_median_absolute_error_mha": float(np.median(endpoint_abs_errors)) if endpoint_abs_errors else None,
        "global_valid_support": len(global_seen),
        "candidate_statistics": public_candidate_view(stats),
        "events_path": str(events_path),
    }
    atomic_json(summary_path, summary)
    summary["events_sha256"] = file_sha256(events_path)
    atomic_json(summary_path, summary)
    return summary
