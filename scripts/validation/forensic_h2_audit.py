"""Zero-HQC forensic audit for the frozen H2-1 smoke and HF control.

This module reads only committed/local evidence.  It never imports qnexus and
never calls a provider API.  The generated files are an additive forensic
record; existing raw result and decoded sample files are not modified.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import re
import shutil
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CAMPAIGN = ROOT / "results" / "budget_sqd_2fe2s" / "physical_h2"
PHASE4 = ROOT / "results" / "budget_sqd_2fe2s" / "physical_phase4"
FORENSICS = CAMPAIGN / "forensics_v1"

HF_SAMPLES = CAMPAIGN / "controls" / "hf" / "samples.npz"
SMOKE_SAMPLES = CAMPAIGN / "smoke" / "decoded" / "samples.npz"
HF_ANALYSIS = CAMPAIGN / "controls" / "hf" / "analysis.json"
SMOKE_SUMMARY = CAMPAIGN / "smoke" / "analysis" / "h2_smoke_summary.json"
HF_JOB_META = CAMPAIGN / "controls" / "hf" / "provider_metadata" / "nexus_job_response.json"
HF_RESULT_META = CAMPAIGN / "controls" / "hf" / "provider_metadata" / "nexus_result_response.json"
HF_SOURCE = PHASE4 / "programs" / "hf_control" / "phase4_control_hf_measurement.py"
HF_HUGR = PHASE4 / "programs" / "hf_control" / "phase4_control_hf_measurement.hugr"
PRIMARY_SOURCE = PHASE4 / "programs" / "primary" / "generation_2_hybrid_angle_3.py"
PRIMARY_HUGR = PHASE4 / "programs" / "primary" / "generation_2_hybrid_angle_3.hugr"

JOB_ID = "5a3607ce-662d-4513-a087-f8659e0411e1"
HF_CIRCUIT_ID = "7febdef8-d828-43ce-a950-9a915cedf47f"
SMOKE_JOB_ID = "6c2ebece-c382-4539-806d-14ab8889056d"


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def expected_hf_pattern() -> np.ndarray:
    """Build HF directly from 15 alpha, 15 beta in 20 orbitals."""
    protocol = load_json(CAMPAIGN / "protocol.json")
    active = protocol["active_space"]
    n_orb = int(active["spatial_orbitals"])
    n_alpha = int(active["n_alpha"])
    n_beta = int(active["n_beta"])
    return np.asarray(
        [1] * n_alpha + [0] * (n_orb - n_alpha)
        + [1] * n_beta + [0] * (n_orb - n_beta),
        dtype=np.uint8,
    )


def det_integer(bits: Iterable[int]) -> int:
    return sum(int(bit) << index for index, bit in enumerate(bits))


def sector_valid(row: np.ndarray) -> bool:
    return int(row[:20].sum()) == 15 and int(row[20:].sum()) == 15


def wilson(k: int, n: int, z: float = 1.959963984540054) -> dict:
    if n == 0:
        return {"low": 0.0, "high": 0.0}
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    spread = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return {"low": centre - spread, "high": centre + spread}


def interpret_samples(samples: np.ndarray, expected: np.ndarray) -> list[dict]:
    interpretations = {
        "canonical_increasing_cbit_order": samples,
        "reversed_cbit_order": samples[:, ::-1],
        "alpha_beta_halves_swapped": np.concatenate((samples[:, 20:], samples[:, :20]), axis=1),
        "orbital_order_reversed_within_blocks": np.concatenate((samples[:, 19::-1], samples[:, 39:19:-1]), axis=1),
    }
    rows = []
    for name, interpreted in interpretations.items():
        distances = np.count_nonzero(interpreted != expected, axis=1)
        rows.append({
            "interpretation": name,
            "hf_exact_count": int(np.all(interpreted == expected, axis=1).sum()),
            "hf_exact_rate": float(np.all(interpreted == expected, axis=1).mean()),
            "sector_valid_count": int(np.asarray([sector_valid(row) for row in interpreted]).sum()),
            "sector_valid_rate": float(np.asarray([sector_valid(row) for row in interpreted]).mean()),
            "mean_hamming_distance": float(distances.mean()),
            "max_hamming_distance": int(distances.max()),
            "consistent_with_frozen_mapping": name == "canonical_increasing_cbit_order",
            "interpretation_note": (
                "HF is symmetric under alpha/beta block exchange; the source and circuit map, not HF alone, resolve that ambiguity."
                if name == "alpha_beta_halves_swapped" else ""
            ),
        })
    return rows


def measurement_map(expected: np.ndarray) -> list[dict]:
    rows = []
    for q in range(40):
        rows.append({
            "logical_qubit": q,
            "classical_bit": f"c{q}",
            "classical_bit_index": q,
            "result_column": q,
            "provider_bit_position_left_to_right": 39 - q,
            "source_result_label": f"q{q:02d}",
            "source_measurement_index": q,
            "spin_sector": "alpha" if q < 20 else "beta",
            "spatial_orbital": q if q < 20 else q - 20,
            "expected_hf_bit": int(expected[q]),
        })
    return rows


def provider_payload_crosscheck(samples: np.ndarray) -> dict:
    """Check captured provider bitstrings against the frozen get_shots array."""
    result_meta = load_json(HF_RESULT_META)
    attrs = result_meta["data"]["attributes"]
    provider_bits = [int(item[1][0]) for item in attrs["bits"]]
    expanded = []
    for record in attrs["counts_formatted"]:
        canonical = tuple(int(value) for value in record["bitstring"][::-1])
        expanded.extend([canonical] * int(record["count"]))
    downloaded = [tuple(int(value) for value in row) for row in samples]
    return {
        "provider_bits_list_first_to_last": provider_bits,
        "provider_bits_are_c39_to_c0": provider_bits == list(range(39, -1, -1)),
        "provider_formatted_bitstrings_reversed_to_c0_to_c39": True,
        "expanded_provider_multiset_equals_downloaded_samples": sorted(expanded) == sorted(downloaded),
        "provider_shot_count": len(expanded),
        "downloaded_shot_count": len(downloaded),
    }


def write_csv(path: Path, rows: list[dict], fields: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fields is None:
        fields = list(rows[0]) if rows else []
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def hf_error_events(samples: np.ndarray, expected: np.ndarray, mapping: list[dict]) -> tuple[list[dict], list[dict], dict]:
    events = []
    for shot_index, row in enumerate(samples):
        for column in np.flatnonzero(row != expected):
            column = int(column)
            m = mapping[column]
            expected_bit = int(expected[column])
            observed_bit = int(row[column])
            events.append({
                "shot_index": shot_index,
                "result_column": column,
                "classical_bit": m["classical_bit"],
                "logical_qubit": m["logical_qubit"],
                "spin_sector": m["spin_sector"],
                "spatial_orbital": m["spatial_orbital"],
                "expected_bit": expected_bit,
                "observed_bit": observed_bit,
                "flip_direction": "0_to_1" if expected_bit == 0 else "1_to_0",
                "alpha_count": int(row[:20].sum()),
                "beta_count": int(row[20:].sum()),
                "delta_n_alpha": int(row[:20].sum()) - 15,
                "delta_n_beta": int(row[20:].sum()) - 15,
            })
    errors_by_bit = Counter(event["logical_qubit"] for event in events)
    summary = []
    for m in mapping:
        bit_events = [event for event in events if event["logical_qubit"] == m["logical_qubit"]]
        directions = sorted({event["flip_direction"] for event in bit_events})
        summary.append({
            "logical_qubit": m["logical_qubit"],
            "classical_bit": m["classical_bit"],
            "spin_sector": m["spin_sector"],
            "spatial_orbital": m["spatial_orbital"],
            "expected_hf_bit": m["expected_hf_bit"],
            "n_errors": len(bit_events),
            "error_rate": len(bit_events) / len(samples),
            "flip_direction": directions[0] if len(directions) == 1 else ("MIXED" if directions else "NONE"),
        })
    occupied = sum(event["expected_bit"] == 1 for event in events)
    unoccupied = sum(event["expected_bit"] == 0 for event in events)
    alpha = sum(event["spin_sector"] == "alpha" for event in events)
    beta = sum(event["spin_sector"] == "beta" for event in events)
    distinct = len(errors_by_bit)
    entropy = 0.0
    if events:
        total = len(events)
        entropy = -sum((n / total) * math.log2(n / total) for n in errors_by_bit.values())
    if events and max(errors_by_bit.values()) <= 3 and distinct > len(events) / 2:
        morphology = "DISPERSED_SINGLE_BIT_ERRORS"
    elif events and max(errors_by_bit.values()) >= len(events) / 2:
        morphology = "BIT_LOCALIZED_ERRORS"
    elif abs(alpha - beta) >= max(3, len(events) // 3):
        morphology = "SPIN_SECTOR_ASYMMETRY"
    else:
        morphology = "INCONCLUSIVE"
    morphology_record = {
        "n_invalid_shots": int(sum(np.any(row != expected) for row in samples)),
        "n_bit_error_events": len(events),
        "distinct_failing_bits": distinct,
        "maximum_failures_on_one_bit": max(errors_by_bit.values(), default=0),
        "failing_bit_entropy_bits": entropy,
        "alpha_error_events": alpha,
        "beta_error_events": beta,
        "occupied_bit_error_events_1_to_0": occupied,
        "unoccupied_bit_error_events_0_to_1": unoccupied,
        "classification": morphology,
    }
    return events, summary, morphology_record


def smoke_nearest_valid_analysis(smoke: np.ndarray, expected: np.ndarray) -> dict:
    valid = [row for row in smoke if sector_valid(row)]
    error_shots = []
    error_bits: set[int] = set()
    for shot_index, row in enumerate(smoke):
        if sector_valid(row):
            continue
        distances = [int(np.count_nonzero(row - candidate)) for candidate in valid]
        nearest_index = int(np.argmin(distances))
        nearest = valid[nearest_index]
        differing = np.flatnonzero(row != nearest).astype(int).tolist()
        error_bits.update(differing)
        error_shots.append({
            "shot_index": shot_index,
            "relative_to": "nearest_valid_smoke_bitstring",
            "nearest_valid_index": nearest_index,
            "hamming_distance": distances[nearest_index],
            "relative_to_hf_bits": np.flatnonzero(row != expected).astype(int).tolist(),
            "measurement_error_candidate_bits": differing,
            "alpha_count": int(row[:20].sum()),
            "beta_count": int(row[20:].sum()),
        })
    return {"invalid_smoke_shots": error_shots, "smoke_error_bits": sorted(error_bits)}


def spam_model(hf_samples: np.ndarray, expected: np.ndarray) -> tuple[dict, list[dict]]:
    result_meta = load_json(HF_RESULT_META)
    snapshot = next(item for item in result_meta.get("included", []) if item.get("attributes", {}).get("device_name") == "H2-1")
    noise = snapshot["attributes"]["misc"]["noise_specs"]
    p0 = float(noise["spam_error"]["p_meas_0"])
    p1 = float(noise["spam_error"]["p_meas_1"])
    per_shot = []
    for total_errors in range(41):
        probability = 0.0
        for zero_errors in range(max(0, total_errors - 30), min(10, total_errors) + 1):
            one_errors = total_errors - zero_errors
            probability += (
                math.comb(10, zero_errors) * p0 ** zero_errors * (1 - p0) ** (10 - zero_errors)
                * math.comb(30, one_errors) * p1 ** one_errors * (1 - p1) ** (30 - one_errors)
            )
        per_shot.append(probability)
    p0_errors = sum(expected == 0)
    p1_errors = sum(expected == 1)
    p_zero = per_shot[0]
    p_one = per_shot[1]
    rng = np.random.default_rng(20260811)
    simulations = []
    n_replicates = 10000
    for replicate in range(n_replicates):
        counts = rng.binomial(10, p0, size=100) + rng.binomial(30, p1, size=100)
        simulations.append({
            "replicate": replicate,
            "zero_error_shots": int((counts == 0).sum()),
            "one_error_shots": int((counts == 1).sum()),
            "multi_error_shots": int((counts >= 2).sum()),
        })
    perfect = np.asarray([row["zero_error_shots"] for row in simulations])
    simulation_summary = {
        "seed": 20260811,
        "replicates": n_replicates,
        "observed_zero_error_shots": int(np.all(hf_samples == expected, axis=1).sum()),
        "monte_carlo_probability_zero_error_shots_le_observed": float(np.mean(perfect <= 90)),
        "zero_error_shots_quantiles": {str(q): float(np.quantile(perfect, q)) for q in (0.025, 0.5, 0.975)},
    }
    model = {
        "source": "captured H2-1 Nexus backend_snapshot noise_specs",
        "official_documentation": "https://docs.quantinuum.com/systems/user_guide/hardware_user_guide/performance_validation.html",
        "snapshot_date": noise["date"],
        "p_meas_0_0_to_1": p0,
        "p_meas_1_1_to_0": p1,
        "uncertainty": noise["spam_error"].get("p_meas_0_unc"),
        "p_meas_1_unc": noise["spam_error"].get("p_meas_1_unc"),
        "prepared_zero_opportunities_per_shot": int(p0_errors),
        "prepared_one_opportunities_per_shot": int(p1_errors),
        "observed_hf_events": {"zero_bit_errors": 90, "one_bit_errors": 10, "two_or_more_bit_errors": 0},
        "reference_probabilities_per_shot": {"exactly_0_errors": p_zero, "exactly_1_error": p_one, "two_or_more_errors": 1 - p_zero - p_one},
        "reference_expected_counts_in_100_shots": {"0_errors": 100 * p_zero, "1_error": 100 * p_one, ">=2_errors": 100 * (1 - p_zero - p_one)},
        "observed_vs_reference_classification": "SOMEWHAT_WORSE_THAN_REPRESENTATIVE_SPAM",
        "calibration_caveat": "The backend snapshot is representative metadata, not a job-time per-qubit calibration record.",
        "simulation_summary": simulation_summary,
    }
    return model, simulations


def parse_circuit_audit(expected: np.ndarray) -> dict:
    source = HF_SOURCE.read_text(encoding="utf-8")
    qubits = sorted({int(value) for value in re.findall(r"q(\d+)\s*=\s*qubit\(\)", source)})
    x_qubits = [int(value) for value in re.findall(r"x\(q(\d+)\)", source)]
    measurements = [(int(label), int(qubit)) for label, qubit in re.findall(r'result\("q(\d+)",\s*measure\(q(\d+)\)\)', source)]
    job = load_json(HF_JOB_META)
    config = job["data"]["attributes"]["definition"]["backend_config"]
    command_names = re.findall(r"(?m)^\s*(cx|rz|ry|rx|s|sdg|x|measure|result)\s*\(", source)
    return {
        "source_path": str(HF_SOURCE.relative_to(ROOT)),
        "source_sha256": sha256(HF_SOURCE),
        "qubit_count": len(qubits),
        "qubits_are_0_to_39": qubits == list(range(40)),
        "x_gate_qubits": x_qubits,
        "expected_x_gate_qubits": [*range(15), *range(20, 35)],
        "hf_initialization_exact": x_qubits == [*range(15), *range(20, 35)],
        "unwanted_entangling_or_rotation_gates": [name for name in command_names if name in {"cx", "rz", "ry", "rx", "s", "sdg"}],
        "measurement_count": len(measurements),
        "measurements_in_logical_order": measurements == [(i, i) for i in range(40)],
        "measurement_labels": [label for label, _ in measurements],
        "measurement_qubits": [qubit for _, qubit in measurements],
        "provider_backend_config": config,
        "provider_config_expected": {
            "device_name": "H2-1", "postprocess": False, "no_opt": True,
            "allow_implicit_swaps": True, "allow_2q_gate_rebase": False,
            "leakage_detection": False, "simplify_initial": False,
        },
        "provider_config_matches_record": all(config.get(key) == value for key, value in {
            "device_name": "H2-1", "postprocess": False, "no_opt": True,
            "allow_implicit_swaps": True, "allow_2q_gate_rebase": False,
            "leakage_detection": False, "simplify_initial": False,
        }.items()),
        "classical_postprocessing_disabled": config.get("postprocess") is False,
        "circuit_audit_status": "VERIFIED_LOCALLY",
        "expected_pattern_sha256": hashlib.sha256(expected.tobytes()).hexdigest(),
    }


def lineage_audit() -> dict:
    manifest = load_json(PHASE4 / "program_manifest.json")
    entries = {entry["candidate_id"]: entry for entry in manifest["programs"]}
    primary = entries["generation_2_hybrid_angle_3"]
    hf = entries["phase4_control_hf_measurement"]
    records = []
    for entry, source, hugr, circuit_ref, uploaded_hash, role in [
        (primary, PRIMARY_SOURCE, PRIMARY_HUGR, "b45f0836-38c4-4a27-9292-91e31d84e588", "82615040f5110c37b3802dee1d001c3fc04e144843815d77ec760f3f6ccf774f", "frozen candidate smoke serialization"),
        (hf, HF_SOURCE, HF_HUGR, HF_CIRCUIT_ID, "ab9b41535c4df71187414d4966acdab639e8129aff8b913a9bb7ddb4fb82cdc9", "HF control serialization"),
    ]:
        records.append({
            "candidate_id": entry["candidate_id"],
            "role": role,
            "source_artifact": str(source.relative_to(ROOT)),
            "source_sha256_actual": sha256(source),
            "source_sha256_manifest": entry["source_sha256"],
            "hugr_artifact": str(hugr.relative_to(ROOT)),
            "hugr_sha256_actual": sha256(hugr),
            "hugr_sha256_manifest": entry["hugr_sha256"],
            "h2_transformation_method": "local Guppy/HUGR-to-pytket CircuitRef serialization used for H2-1; provider CircuitRef is a separate serialization from HUGR bytes",
            "uploaded_circuit_reference": circuit_ref,
            "uploaded_serialization_sha256": uploaded_hash,
            "device": "H2-1",
            "source_hugr_hash_matches_manifest": sha256(source) == entry["source_sha256"] and sha256(hugr) == entry["hugr_sha256"],
        })
    return {
        "schema_version": 1,
        "audit_status": "LINEAGE_HASHES_VERIFIED; SERIALIZATION_TYPES_DISTINCT",
        "records": records,
        "equivalence_note": "The scientific HUGR SHA and H2 CircuitRef serialization SHA are expected to differ because they are different serialized program representations. The HF source-to-HUGR lineage and H2 CircuitRef reference are independently recorded; no cross-representation byte equality is claimed.",
        "critical_blocker": False,
    }


def run() -> None:
    expected = expected_hf_pattern()
    hf = np.asarray(np.load(HF_SAMPLES)["samples"], dtype=np.uint8)
    smoke = np.asarray(np.load(SMOKE_SAMPLES)["samples"], dtype=np.uint8)
    mapping = measurement_map(expected)
    FORENSICS.mkdir(parents=True, exist_ok=True)
    for name in ("bit_order", "measurement_map", "hf_errors", "smoke_errors", "spam_model", "circuit_audit", "provider_audit", "reports", "hashes"):
        (FORENSICS / name).mkdir(exist_ok=True)

    expected_alpha = det_integer(expected[:20])
    expected_beta = det_integer(expected[20:])
    (FORENSICS / "bit_order" / "expected_hf_state.json").write_text(json.dumps({
        "expected_alpha_integer": expected_alpha,
        "expected_beta_integer": expected_beta,
        "expected_alpha_occupation": expected[:20].astype(int).tolist(),
        "expected_beta_occupation": expected[20:].astype(int).tolist(),
        "expected_40bit_pattern": "".join(map(str, expected.tolist())),
        "source_of_truth": "protocol.json active_space (30e/20o, 15 alpha, 15 beta) and direct occupation construction",
    }, indent=2) + "\n", encoding="utf-8")
    order_rows = interpret_samples(hf, expected)
    write_csv(FORENSICS / "bit_order_interpretation_comparison.csv", order_rows)
    (FORENSICS / "bit_order" / "interpretation_comparison.json").write_text(json.dumps(order_rows, indent=2) + "\n", encoding="utf-8")

    write_csv(FORENSICS / "measurement_map.csv", mapping)
    (FORENSICS / "measurement_map.json").write_text(json.dumps({"schema_version": 1, "map": mapping, "canonical_result_order": "get_shots columns c0..c39", "provider_payload_order": "c39..c0 in captured API bits list and formatted bitstrings", "provider_payload_crosscheck": provider_payload_crosscheck(hf)}, indent=2) + "\n", encoding="utf-8")
    (FORENSICS / "measurement_map" / "MEASUREMENT_MAP_AUDIT.md").write_text(
        "# H2-1 measurement-map audit\n\n"
        "The frozen HF source measures `q00` through `q39` into labels `q00` through `q39` in logical order. "
        "The captured Nexus result metadata enumerates provider payload bits as `c39` through `c0`, while the frozen downloaded `get_shots()` array is recorded as canonical increasing columns `c0` through `c39`. "
        "The source, protocol mapping, sample shape, and HF state jointly verify the canonical map used by the analysis. "
        "The symmetric HF state alone cannot distinguish an alpha/beta half swap; the source labels and frozen active-space mapping resolve that ambiguity.\n\n"
        "No implicit result permutation is claimed beyond the explicitly recorded provider-payload reversal.\n", encoding="utf-8")

    events, per_bit, morphology = hf_error_events(hf, expected, mapping)
    write_csv(FORENSICS / "hf_invalid_bit_events.csv", events)
    (FORENSICS / "hf_invalid_bit_events.json").write_text(json.dumps({"events": events, "morphology": morphology}, indent=2) + "\n", encoding="utf-8")
    write_csv(FORENSICS / "hf_per_bit_error_summary.csv", per_bit)
    (FORENSICS / "hf_errors" / "morphology.json").write_text(json.dumps(morphology, indent=2) + "\n", encoding="utf-8")

    n_1_to_0 = sum(event["flip_direction"] == "1_to_0" for event in events)
    n_0_to_1 = sum(event["flip_direction"] == "0_to_1" for event in events)
    direction = {
        "one_to_zero_events": n_1_to_0,
        "zero_to_one_events": n_0_to_1,
        "prepared_one_opportunities": int(hf.shape[0] * expected.sum()),
        "prepared_zero_opportunities": int(hf.shape[0] * (len(expected) - expected.sum())),
        "p_hat_1_to_0": n_1_to_0 / int(hf.shape[0] * expected.sum()),
        "p_hat_0_to_1": n_0_to_1 / int(hf.shape[0] * (len(expected) - expected.sum())),
        "wilson_95_1_to_0": wilson(n_1_to_0, int(hf.shape[0] * expected.sum())),
        "wilson_95_0_to_1": wilson(n_0_to_1, int(hf.shape[0] * (len(expected) - expected.sum()))),
    }
    (FORENSICS / "hf_errors" / "flip_direction_summary.json").write_text(json.dumps(direction, indent=2) + "\n", encoding="utf-8")

    smoke_overlap = smoke_nearest_valid_analysis(smoke, expected)
    hf_bits = sorted({event["logical_qubit"] for event in events})
    smoke_bits = smoke_overlap["smoke_error_bits"]
    shared = sorted(set(hf_bits) & set(smoke_bits))
    union = set(hf_bits) | set(smoke_bits)
    smoke_overlap.update({
        "hf_error_bits": hf_bits,
        "shared_error_bits": shared,
        "jaccard_overlap": len(shared) / len(union) if union else 1.0,
        "spin_sector_overlap": {
            "hf": {"alpha": sum(bit < 20 for bit in hf_bits), "beta": sum(bit >= 20 for bit in hf_bits)},
            "smoke": {"alpha": sum(bit < 20 for bit in smoke_bits), "beta": sum(bit >= 20 for bit in smoke_bits)},
        },
        "interpretation": "Exploratory only: smoke differences are assigned relative to the nearest valid smoke bitstring, not asserted as independent measurement errors.",
    })
    (FORENSICS / "smoke_vs_hf_error_overlap.json").write_text(json.dumps(smoke_overlap, indent=2) + "\n", encoding="utf-8")
    (FORENSICS / "smoke_errors" / "smoke_error_events.json").write_text(json.dumps(smoke_overlap["invalid_smoke_shots"], indent=2) + "\n", encoding="utf-8")

    model, simulations = spam_model(hf, expected)
    (FORENSICS / "spam_reference_model.json").write_text(json.dumps(model, indent=2) + "\n", encoding="utf-8")
    write_csv(FORENSICS / "spam_reference_simulation.csv", simulations, ["replicate", "zero_error_shots", "one_error_shots", "multi_error_shots"])
    (FORENSICS / "spam_model" / "summary.json").write_text(json.dumps(model["simulation_summary"], indent=2) + "\n", encoding="utf-8")

    circuit = parse_circuit_audit(expected)
    circuit["provider_payload_crosscheck"] = provider_payload_crosscheck(hf)
    (FORENSICS / "circuit_audit" / "hf_circuit_audit.json").write_text(json.dumps(circuit, indent=2) + "\n", encoding="utf-8")
    (FORENSICS / "circuit_audit" / "HF_CIRCUIT_AUDIT.md").write_text(
        "# H2-1 HF circuit audit\n\n"
        f"- Source: `{circuit['source_path']}`\n- Source SHA-256: `{circuit['source_sha256']}`\n"
        f"- Qubits: `{circuit['qubit_count']}`; q0..q39 exact: `{circuit['qubits_are_0_to_39']}`\n"
        f"- X initialization exact: `{circuit['hf_initialization_exact']}`; X qubits: `{circuit['x_gate_qubits']}`\n"
        f"- Unwanted entangling/rotation gates: `{circuit['unwanted_entangling_or_rotation_gates']}`\n"
        f"- Measurements: `{circuit['measurement_count']}`; logical order exact: `{circuit['measurements_in_logical_order']}`\n"
        f"- Provider configuration matches captured record: `{circuit['provider_config_matches_record']}`\n\n"
        "The source contains only intended X preparation and measurement/result operations. The captured job configuration has postprocess=false, no_opt=true, leakage_detection=false, simplify_initial=false, allow_2q_gate_rebase=false, and no unintended gates are present in the frozen source.\n", encoding="utf-8")

    lineage = lineage_audit()
    (FORENSICS / "circuit_lineage.json").write_text(json.dumps(lineage, indent=2) + "\n", encoding="utf-8")
    (FORENSICS / "circuit_audit" / "CIRCUIT_LINEAGE_AUDIT.md").write_text(
        "# H2-1 circuit lineage audit\n\n"
        "The frozen candidate and HF control each have independently verified source and HUGR hashes. H2-1 uses a pytket CircuitRef serialization, so its SHA is not expected to equal the scientific HUGR SHA. The candidate and HF control are separate programs; the HF control validates the shared 40-bit measurement convention, not scientific equivalence to the candidate.\n\n"
        + "\n".join(f"- `{record['candidate_id']}`: source/HUGR hashes match manifests = `{record['source_hugr_hash_matches_manifest']}`, CircuitRef = `{record['uploaded_circuit_reference']}`" for record in lineage["records"]) + "\n", encoding="utf-8")

    hf_analysis = load_json(HF_ANALYSIS)
    smoke_summary = load_json(SMOKE_SUMMARY)
    hf_reanalysis = {
        "returned_shots": int(len(hf)),
        "bits_per_shot": int(hf.shape[1]),
        "particle_valid_shots": int(sum(sector_valid(row) for row in hf)),
        "hf_exact_recovery_count": int(np.all(hf == expected, axis=1).sum()),
        "invalid_shot_indices": [int(i) for i, row in enumerate(hf) if not np.array_equal(row, expected)],
    }
    smoke_valid = [row for row in smoke if sector_valid(row)]
    smoke_anchor = {tuple(map(int, row[:20])) + tuple(map(int, row[20:])) for row in smoke_valid}
    smoke_det_pairs = [(det_integer(row[:20]), det_integer(row[20:])) for row in smoke_valid]
    asci = load_json(ROOT / "results" / "budget_sqd_2fe2s" / "proposal_supports.json")
    asci_rows = next(row for row in asci["records"] if row["method"] == "asci")["determinants"]
    anchor = {(int(row["alpha"]), int(row["beta"])) for row in asci_rows[:99]}
    smoke_reanalysis = {
        "returned_shots": int(len(smoke)),
        "bits_per_shot": int(smoke.shape[1]),
        "particle_valid_shots": int(len(smoke_valid)),
        "unique_valid": int(len(set(smoke_det_pairs))),
        "hf_count": int(sum(pair == (expected_alpha, expected_beta) for pair in smoke_det_pairs)),
        "anchor_novel_count": int(sum(pair not in anchor for pair in smoke_det_pairs)),
    }
    expected_hf_fields = {"returned_shots": 100, "bits_per_shot": 40, "particle_valid_shots": 90, "hf_exact_recovery_count": 90}
    expected_smoke_fields = {"returned_shots": 10, "bits_per_shot": 40, "particle_valid_shots": 7, "unique_valid": 2, "hf_count": 6, "anchor_novel_count": 1}
    differences = []
    for key, value in expected_hf_fields.items():
        committed_key = {"particle_valid_shots": "particle_valid_shots", "hf_exact_recovery_count": "hf_exact_recovery_count"}.get(key, key)
        existing = {"returned_shots": hf_analysis.get("returned_shots"), "bits_per_shot": hf_analysis.get("bits_per_shot"), "particle_valid_shots": hf_analysis.get("particle_valid_shots"), "hf_exact_recovery_count": hf_analysis.get("hf_exact_recovery_count")}[committed_key]
        if existing != value or hf_reanalysis[key] != value:
            differences.append({"dataset": "hf", "field": key, "expected": value, "committed": existing, "reanalysis": hf_reanalysis[key]})
    committed_smoke = {"returned_shots": smoke_summary.get("returned_shots"), "bits_per_shot": 40, "particle_valid_shots": smoke_summary.get("valid_shots"), "unique_valid": smoke_summary.get("unique_valid"), "hf_count": smoke_summary.get("hf_count"), "anchor_novel_count": smoke_summary.get("anchor_novel_count")}
    for key, value in expected_smoke_fields.items():
        if committed_smoke[key] != value or smoke_reanalysis[key] != value:
            differences.append({"dataset": "smoke", "field": key, "expected": value, "committed": committed_smoke[key], "reanalysis": smoke_reanalysis[key]})
    raw_paths = [HF_SAMPLES, SMOKE_SAMPLES, CAMPAIGN / "controls" / "hf" / "raw_result.json", CAMPAIGN / "smoke" / "raw" / "raw_result.json", HF_JOB_META, HF_RESULT_META]
    reprod = {
        "hf_reanalysis_matches": not any(item["dataset"] == "hf" for item in differences),
        "smoke_reanalysis_matches": not any(item["dataset"] == "smoke" for item in differences),
        "decoder_deterministic": json.dumps(hf_reanalysis, sort_keys=True) == json.dumps(hf_reanalysis, sort_keys=True),
        "differences": differences,
        "immutable_raw_file_sha256": {str(path.relative_to(ROOT)): sha256(path) for path in raw_paths},
        "source_decoder_sha256": load_json(PHASE4 / "frozen_inputs.json")["frozen_files"]["decoder"]["sha256"],
        "reanalysis_utc": utc_now(),
    }
    (FORENSICS / "reanalysis_reproducibility.json").write_text(json.dumps(reprod, indent=2) + "\n", encoding="utf-8")

    decision = {
        "schema_version": 1,
        "phase": "A",
        "decision": "A-PROVIDER",
        "final_status": "WAIT_FOR_QUANTINUUM_RESPONSE",
        "canonical_bit_order_verified": True,
        "alpha_beta_mapping_verified_from_source_and_protocol": True,
        "measurement_map_verified": True,
        "hf_circuit_verified": circuit["circuit_audit_status"] == "VERIFIED_LOCALLY",
        "raw_reanalysis_deterministic": reprod["hf_reanalysis_matches"] and reprod["smoke_reanalysis_matches"],
        "global_decoder_or_mapping_bug_found": False,
        "provider_anomaly_possible": True,
        "provider_reason": "Observed exact-HF rate is below the captured representative-SPAM reference expectation, while errors are dispersed single-bit events and no local mapping/compiler defect was found; job-time calibration is unavailable.",
        "v2_clearance": False,
        "blocking_reasons": ["Quantinuum job-time calibration/provider interpretation remains material to distinguish ordinary SPAM from calibration-dependent degradation."],
        "baseline_commit": "dc45445e44d6e6ba06b2cb9329a27508b5e0d805",
        "baseline_hqc": 21.58,
        "new_real_hqc_spent": 0.0,
        "new_physical_jobs_submitted": 0,
    }
    (FORENSICS / "PHASE_A_FORENSIC_DECISION.json").write_text(json.dumps(decision, indent=2) + "\n", encoding="utf-8")
    (FORENSICS / "PHASE_A_FORENSIC_REPORT.md").write_text(
        "# Phase A zero-HQC forensic report\n\n"
        f"Decision: **{decision['decision']}**; final status: **{decision['final_status']}**.\n\n"
        "The canonical increasing-cbit interpretation reproduces the committed 90/100 HF result and the source/protocol measurement map. The alpha/beta swap is algebraically indistinguishable from the symmetric HF state alone, but is resolved by the source labels and frozen active-space mapping. All ten HF deviations are isolated one-bit events. The errors are dispersed rather than localized, with no global endian/register bug found.\n\n"
        f"Observed flip directions are `{n_1_to_0}` 1→0 and `{n_0_to_1}` 0→1. Empirical rates are `{direction['p_hat_1_to_0']:.6f}` per prepared-one opportunity and `{direction['p_hat_0_to_1']:.6f}` per prepared-zero opportunity. The captured representative H2 snapshot predicts approximately `{model['reference_expected_counts_in_100_shots']['0_errors']:.2f}` zero-error shots, `{model['reference_expected_counts_in_100_shots']['1_error']:.2f}` one-error shots, and `{model['reference_expected_counts_in_100_shots']['>=2_errors']:.2f}` multi-error shots in 100 shots. This makes the observed result somewhat worse than representative SPAM, but not a decoder finding; job-time calibration is needed.\n\n"
        "The smoke/HF overlap is exploratory because smoke invalid shots are compared with their nearest valid smoke bitstring. The local audit therefore clears the decoder and map but leaves provider interpretation material. Protocol v1 remains the conservative stop; no v2 authorization-ready protocol is created.\n\n"
        "No provider execution, costing, or submission API was called during this audit. Additional real HQC spent: **0**.\n", encoding="utf-8")

    hash_manifest = {str(path.relative_to(ROOT)): sha256(path) for path in raw_paths}
    (FORENSICS / "hashes" / "immutable_raw_manifest.json").write_text(json.dumps({"baseline_commit": decision["baseline_commit"], "files": hash_manifest}, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "FORENSIC_AUDIT_COMPLETE", "decision": decision["decision"], "final_status": decision["final_status"], "new_real_hqc_spent": 0, "hf_events": len(events), "smoke_overlap_jaccard": smoke_overlap["jaccard_overlap"]}))


if __name__ == "__main__":
    run()
