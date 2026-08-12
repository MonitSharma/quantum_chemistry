"""Zero-HQC support and determinant-utility anatomy for H2 protocol v3.

This script reads only frozen local artifacts.  It never submits, polls, or
modifies a provider job.  V2 and emulator jobs remain independent rows and
are never pooled for confirmatory inference.
"""
from __future__ import annotations

import csv
import hashlib
import itertools
import json
import math
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "budget_sqd_2fe2s"
H2 = OUT / "physical_h2"
ANALYSIS = H2 / "v3" / "zero_hqc_analysis"
ANALYSIS.mkdir(parents=True, exist_ok=True)
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant  # noqa: E402
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace  # noqa: E402
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples  # noqa: E402

NELEC = (15, 15)
NORB = 20
HUGR = "82bac7c068d31a52332068d697351f93ca0d3b735944e48493cd9790dfe0df4b"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def determinant_key(d: Determinant) -> str:
    return f"{d.alpha}:{d.beta}"


def det_from_record(row: dict) -> Determinant:
    return Determinant(int(row["alpha"]), int(row["beta"]))


def transition_class(d: Determinant, hf: Determinant) -> dict:
    def channel(reference, target):
        removed = sorted(set(reference) - set(target))
        added = sorted(set(target) - set(reference))
        return tuple(zip(removed, added))

    ao, bo = d.to_occ_list(NORB)
    ah, bh = hf.to_occ_list(NORB)
    alpha = channel(ah, ao)
    beta = channel(bh, bo)
    return {
        "excitation_rank": d.excitation_rank(hf),
        "alpha_transition": alpha,
        "beta_transition": beta,
        "alpha_transition_class": repr(alpha),
        "beta_transition_class": repr(beta),
        "spin_sector_transition": (len(alpha), len(beta)),
        "spin_sector_transition_class": repr((len(alpha), len(beta))),
        "hamming_distance_from_hf": int((d.alpha ^ hf.alpha).bit_count() + (d.beta ^ hf.beta).bit_count()),
    }


def jsonable(value):
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, tuple):
        return [jsonable(x) for x in value]
    if isinstance(value, list):
        return [jsonable(x) for x in value]
    if isinstance(value, dict):
        return {str(k): jsonable(v) for k, v in value.items()}
    return value


def write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(jsonable(payload), indent=2, sort_keys=True) + "\n", encoding="utf-8")


def unique_prefix(items, count):
    out = []
    seen = set()
    for d in items:
        if d in seen:
            continue
        out.append(d)
        seen.add(d)
        if len(out) == count:
            break
    return out


def build_jobs():
    jobs = [
        {
            "stratum": "H2-1",
            "role": "smoke_engineering",
            "experiment_id": "h2_smoke_10",
            "job_id": "6c2ebece-c382-4539-806d-14ab8889056d",
            "shots": 10,
            "actual_hqc": 7.98,
            "sample_path": H2 / "smoke" / "decoded" / "samples.npz",
        },
        {
            "stratum": "H2-1",
            "role": "hf_control",
            "experiment_id": "h2_hf_control_100",
            "job_id": "5a3607ce-662d-4513-a087-f8659e0411e1",
            "shots": 100,
            "actual_hqc": 13.60,
            "sample_path": H2 / "controls" / "hf" / "samples.npz",
        },
        {
            "stratum": "H2-1",
            "role": "v2_discovery_25",
            "experiment_id": "h2_v2_discovery_25",
            "job_id": "63679458-16c1-47e8-a823-4860efad8b4a",
            "shots": 25,
            "actual_hqc": 12.47,
            "sample_path": H2 / "v2" / "discovery" / "primary_25" / "samples.npz",
        },
        {
            "stratum": "H2-1",
            "role": "v2_discovery_50",
            "experiment_id": "h2_v2_discovery_50",
            "job_id": "46df418b-1b3a-44af-9c82-3a00c32f63af",
            "shots": 50,
            "actual_hqc": 19.93,
            "sample_path": H2 / "v2" / "discovery" / "primary_50" / "samples.npz",
        },
    ]
    phase2 = load_json(OUT / "helios_1e_phase2_jobs.json")["jobs"]
    phase3 = load_json(OUT / "helios_1e_phase3_jobs.json")["jobs"]
    emulator = [
        *[j for j in phase2 if j.get("candidate_id") == "generation_2_hybrid_angle_3" and j.get("shots") == 100 and j.get("status") == "completed"],
        *[j for j in phase3 if j.get("candidate_id") == "generation_2_hybrid_angle_3" and j.get("shots") == 100 and j.get("status") == "completed"],
    ]
    for item in emulator:
        jobs.append({
            "stratum": "Helios-1E-emulator",
            "role": "emulator_generation_2_100",
            "experiment_id": item["independent_label"],
            "job_id": item.get("nexus_reference") or item["job_identity"],
            "shots": int(item["shots"]),
            "actual_hqc": float(item.get("actual_hqc") or 0.0),
            "sample_path": ROOT / item.get(
                "sample_path",
                "results/budget_sqd_2fe2s/helios_1e_phase3_raw_samples/"
                + item["job_identity"] + "_samples.npz",
            ),
        })
    if len(emulator) != 5:
        raise RuntimeError(f"expected five successful generation-2 100-shot emulator jobs, found {len(emulator)}")
    for job in jobs:
        if not job["sample_path"].is_file():
            raise FileNotFoundError(job["sample_path"])
    return jobs


def load_supports():
    records = load_json(OUT / "proposal_supports.json")["records"]
    asci_record = next(record for record in records if record["method"] == "asci")
    return [det_from_record(row) for row in asci_record["determinants"]]


def decode_job(job, anchor_r5, anchor_r10, hf):
    arr = np.asarray(np.load(job["sample_path"])["samples"], dtype=bool)
    ordering, meta = rank_quantum_samples(arr, nelec=NELEC)
    counts = Counter()
    first_seen = {}
    raw_dets = []
    for shot_index, row in enumerate(arr):
        determinant = Determinant.from_bool_array(row)
        raw_dets.append(determinant)
        if determinant.is_valid(*NELEC):
            counts[determinant] += 1
            first_seen.setdefault(determinant, shot_index + 1)
    valid = [d for d in raw_dets if d.is_valid(*NELEC)]
    valid_set = set(valid)
    novel_r5 = [d for d in ordering if d not in set(anchor_r5)]
    novel_r10 = [d for d in ordering if d not in set(anchor_r10)]
    info = dict(job)
    info.update({
        "sample_path": str(job["sample_path"].relative_to(ROOT)),
        "returned_shots": int(len(arr)),
        "particle_valid": int(len(valid)),
        "particle_valid_fraction": float(len(valid) / len(arr)) if len(arr) else None,
        "hf_count": int(counts.get(hf, 0)),
        "unique_valid": int(len(valid_set)),
        "unique_nonHF": int(len(valid_set - {hf})),
        "anchor_novel_r5": int(len(set(novel_r5))),
        "anchor_novel_r10": int(len(set(novel_r10))),
        "supports_r5": bool(len(novel_r5) >= 5),
        "supports_r10": bool(len(novel_r10) >= 10),
        "frequency_ordering": meta["frequency_ordering"],
        "sample_sha256": hashlib.sha256(np.asarray(arr, dtype=np.uint8).tobytes()).hexdigest(),
    })
    return info, arr, raw_dets, ordering, counts, first_seen


def solve_energy(basis, h1e, eri, ecore):
    return float(solve_exact_joint_subspace(basis, h1e, eri, ecore, NELEC).variational_energy)


def fixed_gain(ordering, asci, h1e, eri, ecore, K=100, r=5):
    anchor = unique_prefix(asci, K - r)
    additions = []
    anchor_set = set(anchor)
    for determinant in ordering:
        if determinant in anchor_set or determinant in additions:
            continue
        additions.append(determinant)
        if len(additions) == r:
            break
    if len(additions) != r:
        return {"status": "support_shortfall", "returned_r": len(additions), "K": K, "r": r}
    base = solve_energy(anchor, h1e, eri, ecore)
    final = solve_energy(anchor + additions, h1e, eri, ecore)
    return {
        "status": "ok",
        "K": K,
        "r": r,
        "anchor_size": len(anchor),
        "returned_r": len(additions),
        "final_cardinality": len(anchor) + len(additions),
        "GQ_Eh": base - final,
        "anchor_energy_Eh": base,
        "quantum_energy_Eh": final,
        "ordered_additions": [{"alpha": d.alpha, "beta": d.beta} for d in additions],
    }


def registered_gain(asci, h1e, eri, ecore, r):
    rows = load_json(OUT / "matched_classical_continuations_v3.json")["rows"]
    candidates = [
        row for row in rows
        if row.get("family") == "common_asci_anchor" and int(row.get("K", 0)) == 100
        and int(row.get("r", 0)) == r and row.get("status") == "ok"
    ]
    if not candidates:
        return None
    best = max(candidates, key=lambda row: float(row["gain_Eh"]))
    return {"method": best.get("method"), "gain_Eh": float(best["gain_Eh"]), "source": "matched_classical_continuations_v3.json"}


def write_rows(name, rows):
    if not rows:
        return
    fields = sorted({key for row in rows for key in row})
    with (ANALYSIS / name).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(jsonable(row) for row in rows)


def main():
    jobs = build_jobs()
    asci = load_supports()
    anchor_r5 = unique_prefix(asci, 95)
    anchor_r10 = unique_prefix(asci, 90)
    anchor_r5_set, anchor_r10_set = set(anchor_r5), set(anchor_r10)
    hf = get_hf_determinant(*NELEC)
    system = np.load(ROOT / "results" / "fe2s2_classical" / "fe2s2_40q_rhf_basis.npz")
    h1e, eri, ecore = system["h1e"], system["eri"], float(system["ecore"])

    decoded = []
    row_level = []
    for job in jobs:
        info, arr, raw_dets, ordering, counts, first_seen = decode_job(job, anchor_r5, anchor_r10, hf)
        decoded.append((info, arr, raw_dets, ordering, counts, first_seen))
        for shot_index, determinant in enumerate(raw_dets, start=1):
            if not determinant.is_valid(*NELEC):
                continue
            classes = transition_class(determinant, hf)
            row_level.append({
                "hardware_stratum": job["stratum"],
                "device": "H2-1" if job["stratum"] == "H2-1" else "Helios-1E-emulator",
                "role": job["role"],
                "experiment_id": job["experiment_id"],
                "job_id": job["job_id"],
                "shot_budget": job["shots"],
                "shot_index": shot_index,
                "alpha_integer": determinant.alpha,
                "beta_integer": determinant.beta,
                "frequency": counts[determinant],
                "first_seen": first_seen[determinant],
                "particle_valid": True,
                "is_hf": determinant == hf,
                "anchor_member_r5": determinant in anchor_r5_set,
                "anchor_member_r10": determinant in anchor_r10_set,
                "anchor_novel_r5": determinant not in anchor_r5_set,
                "anchor_novel_r10": determinant not in anchor_r10_set,
                **classes,
            })
    write_rows("unified_valid_sample_rows.csv", row_level)

    summaries = []
    for info, _arr, _raw, ordering, counts, _first in decoded:
        record = {key: value for key, value in info.items() if key != "sample_path"}
        record["sample_path"] = info["sample_path"]
        record["emulator_job_100_shot"] = info["stratum"] == "Helios-1E-emulator"
        record["emulator_role"] = "generation_2_100" if record["emulator_job_100_shot"] else None
        record["excitation_rank_distribution"] = dict(Counter(d.excitation_rank(hf) for d in ordering))
        record["novel_per_hqc"] = (info["anchor_novel_r5"] / info["actual_hqc"]) if info["actual_hqc"] else None
        record["novel_per_valid_shot"] = (info["anchor_novel_r5"] / info["particle_valid"]) if info["particle_valid"] else None
        record["novel_per_requested_shot"] = info["anchor_novel_r5"] / info["shots"]
        summaries.append(record)
    write_rows("job_support_summary.csv", summaries)
    write_json(ANALYSIS / "job_support_summary.json", {
        "schema_version": 1,
        "frozen_hugr": HUGR,
        "replication_unit": "independent_job",
        "shots_are_not_pooled": True,
        "rows": summaries,
    })

    overlap_rows = []
    for left_index, left in enumerate(decoded):
        li, _la, _lr, lo, lc, _lf = left
        left_set = set(lo)
        left_nonhf = left_set - {hf}
        left_novel = left_set - anchor_r5_set
        for right in decoded[left_index + 1:]:
            ri, _ra, _rr, ro, rc, _rf = right
            right_set = set(ro)
            right_nonhf = right_set - {hf}
            right_novel = right_set - anchor_r5_set
            union = left_set | right_set
            left_valid = max(int(li["particle_valid"]), 1)
            right_valid = max(int(ri["particle_valid"]), 1)
            frequencies = {d: (lc.get(d, 0) / left_valid, rc.get(d, 0) / right_valid) for d in union}
            numerator = sum(min(a, b) for a, b in frequencies.values())
            denominator = sum(max(a, b) for a, b in frequencies.values())

            def class_overlap(a, b, fn):
                return sorted({repr(fn(d)) for d in a} & {repr(fn(d)) for d in b})

            shared_novel = left_novel & right_novel
            overlap_rows.append({
                "job_a": li["experiment_id"],
                "job_b": ri["experiment_id"],
                "stratum_a": li["stratum"],
                "stratum_b": ri["stratum"],
                "set_jaccard_all_valid": len(left_set & right_set) / len(union) if union else 1.0,
                "set_jaccard_nonHF_valid": len(left_nonhf & right_nonhf) / len(left_nonhf | right_nonhf) if left_nonhf | right_nonhf else 1.0,
                "set_jaccard_anchor_novel_r5": len(left_novel & right_novel) / len(left_novel | right_novel) if left_novel | right_novel else 1.0,
                "weighted_jaccard_all_valid": numerator / denominator if denominator else 0.0,
                "weighted_numerator": numerator,
                "weighted_denominator": denominator,
                "shared_all_valid": len(left_set & right_set),
                "shared_nonHF_valid": len(left_nonhf & right_nonhf),
                "shared_anchor_novel_r5": len(shared_novel),
                "shared_excitation_ranks": class_overlap(left_novel, right_novel, lambda d: d.excitation_rank(hf)),
                "shared_alpha_transition_classes": class_overlap(left_novel, right_novel, lambda d: transition_class(d, hf)["alpha_transition_class"]),
                "shared_beta_transition_classes": class_overlap(left_novel, right_novel, lambda d: transition_class(d, hf)["beta_transition_class"]),
                "shared_spin_sector_transition_classes": class_overlap(left_novel, right_novel, lambda d: transition_class(d, hf)["spin_sector_transition_class"]),
            })
    write_rows("support_overlap.csv", overlap_rows)
    write_json(ANALYSIS / "support_overlap.json", {
        "schema_version": 1,
        "weighted_jaccard_definition": "sum_d min(count_a[d]/valid_a, count_b[d]/valid_b) / sum_d max(count_a[d]/valid_a, count_b[d]/valid_b)",
        "counts_in_csv_are_raw_counts": True,
        "rows": overlap_rows,
        "class_levels": ["excitation_rank", "alpha_transition", "beta_transition", "spin_sector_transition"],
    })

    recurrence = []
    physical_jobs = [x for x in decoded if x[0]["stratum"] == "H2-1" and x[0]["role"].startswith("v2_discovery")]
    emulator_jobs = [x for x in decoded if x[0]["stratum"] == "Helios-1E-emulator"]
    physical_novel = set().union(*(set(x[3]) - anchor_r5_set for x in physical_jobs))
    for determinant in sorted(physical_novel, key=lambda d: (d.alpha, d.beta)):
        pflags = [determinant in set(x[3]) - anchor_r5_set for x in physical_jobs]
        eflags = [determinant in set(x[3]) - anchor_r5_set for x in emulator_jobs]
        pfreq = sum(x[4].get(determinant, 0) for x in physical_jobs)
        efreq = sum(x[4].get(determinant, 0) for x in emulator_jobs)
        recurrence.append({
            "determinant": determinant_key(determinant),
            "alpha": determinant.alpha,
            "beta": determinant.beta,
            "H2_25_present": pflags[0] if len(pflags) > 0 else False,
            "H2_50_present": pflags[1] if len(pflags) > 1 else False,
            **{f"emulator_job_{i+1}_present": value for i, value in enumerate(eflags)},
            "emulator_recurrence_count": sum(eflags),
            "physical_recurrence_count": sum(pflags),
            "emulator_total_frequency": efreq,
            "physical_total_frequency": pfreq,
            **transition_class(determinant, hf),
        })
    write_rows("physical_emulator_recurrence.csv", recurrence)
    write_json(ANALYSIS / "physical_emulator_recurrence.json", {"schema_version": 1, "rows": recurrence})

    accumulation = []
    thresholds = (1, 3, 5, 6, 10)
    for info, arr, _raw, _ordering, _counts, _first in decoded:
        seen = set()
        first = {str(t): None for t in thresholds}
        curve = []
        for shot_index, row in enumerate(arr, start=1):
            determinant = Determinant.from_bool_array(row)
            if determinant.is_valid(*NELEC) and determinant not in anchor_r5_set:
                before = len(seen)
                seen.add(determinant)
                if len(seen) != before:
                    for threshold in thresholds:
                        if len(seen) >= threshold and first[str(threshold)] is None:
                            first[str(threshold)] = shot_index
            curve.append({"shot_index": shot_index, "unique_anchor_novel_r5": len(seen)})
        accumulation.append({"experiment_id": info["experiment_id"], "stratum": info["stratum"], "role": info["role"], "shots": info["shots"], "threshold_first_seen_shot": first, "curve": curve})
    write_json(ANALYSIS / "support_accumulation.json", {"schema_version": 1, "definition": "U(t)=unique anchor-novel particle-valid determinants observed by shot t", "independent_streams": True, "rows": accumulation})
    with (ANALYSIS / "support_accumulation.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["experiment_id", "stratum", "role", "shots", "shot_index", "unique_anchor_novel_r5"])
        writer.writeheader()
        for row in accumulation:
            for point in row["curve"]:
                writer.writerow({"experiment_id": row["experiment_id"], "stratum": row["stratum"], "role": row["role"], "shots": row["shots"], **point})

    prefix_rows = []
    physical_utility = []
    for info, _arr, _raw, ordering, _counts, _first in decoded:
        if info["stratum"] != "H2-1" or not info["role"].startswith("v2_discovery"):
            continue
        row = {"experiment_id": info["experiment_id"], "role": info["role"], "shots": info["shots"], "actual_hqc": info["actual_hqc"]}
        for r in range(1, 6):
            gain = fixed_gain(ordering, asci, h1e, eri, ecore, 100, r)
            registered = registered_gain(asci, h1e, eri, ecore, r)
            item = {"experiment_id": info["experiment_id"], "role": info["role"], "K": 100, "r": r, **gain, "registered_classical_method": registered["method"] if registered else None, "registered_classical_gain_Eh": registered["gain_Eh"] if registered else None, "deltaG_registered_Eh": (gain.get("GQ_Eh") - registered["gain_Eh"]) if gain.get("status") == "ok" and registered else None}
            prefix_rows.append(item)
            row[f"GQ_r{r}_Eh"] = item.get("GQ_Eh")
            row[f"deltaG_registered_r{r}_Eh"] = item.get("deltaG_registered_Eh")
        physical_utility.append(row)
    write_rows("physical_prefix_utility.csv", prefix_rows)
    write_json(ANALYSIS / "physical_prefix_utility.json", {"schema_version": 1, "ordering": "frozen measurement ordering; no energy reranking", "rows": prefix_rows})

    anatomy_rows = []
    subset_rows = []
    for info, _arr, _raw, ordering, _counts, _first in decoded:
        if info["stratum"] != "H2-1" or not info["role"].startswith("v2_discovery"):
            continue
        selected = []
        anchor = unique_prefix(asci, 95)
        anchor_set = set(anchor)
        for determinant in ordering:
            if determinant not in anchor_set and determinant not in selected:
                selected.append(determinant)
            if len(selected) == 5:
                break
        if len(selected) < 5:
            anatomy_rows.append({"experiment_id": info["experiment_id"], "status": "support_shortfall", "selected_count": len(selected)})
            continue
        base_energy = solve_energy(anchor, h1e, eri, ecore)
        values = {}
        for mask in range(1 << 5):
            subset = [selected[i] for i in range(5) if mask & (1 << i)]
            value = base_energy - solve_energy(anchor + subset, h1e, eri, ecore)
            values[mask] = value
            subset_rows.append({"experiment_id": info["experiment_id"], "subset_mask": mask, "subset_size": len(subset), "value_Eh": value})
        full_energy = solve_energy(anchor + selected, h1e, eri, ecore)
        loo = []
        for i, determinant in enumerate(selected):
            minus_energy = solve_energy(anchor + [d for j, d in enumerate(selected) if j != i], h1e, eri, ecore)
            loo.append({"index": i + 1, "determinant": determinant_key(determinant), "E_minus_i_Eh": minus_energy, "delta_LOO_Eh": minus_energy - full_energy, "final_cardinality": 99})
        shapley = []
        for i, determinant in enumerate(selected):
            phi = 0.0
            for mask in range(1 << 5):
                if mask & (1 << i):
                    continue
                s = mask.bit_count()
                weight = math.factorial(s) * math.factorial(4 - s) / math.factorial(5)
                phi += weight * (values[mask | (1 << i)] - values[mask])
            shapley.append({"index": i + 1, "determinant": determinant_key(determinant), "shapley_value_Eh": phi})
        interactions = []
        for i, j in itertools.combinations(range(5), 2):
            mask_i, mask_j = 1 << i, 1 << j
            interactions.append({"i": i + 1, "j": j + 1, "interaction_Eh": values[mask_i | mask_j] - values[mask_i] - values[mask_j] + values[0]})
        positive = sum(item["delta_LOO_Eh"] > 0 for item in loo)
        largest = max((abs(item["shapley_value_Eh"]) for item in shapley), default=0.0)
        total_shapley = sum(abs(item["shapley_value_Eh"]) for item in shapley)
        anatomy_rows.append({
            "experiment_id": info["experiment_id"],
            "status": "ok",
            "selected_count": 5,
            "GQ_r5_Eh": values[31],
            "largest_single_diagnostic_contribution_Eh": largest,
            "fraction_of_total_absolute_shapley": largest / total_shapley if total_shapley else None,
            "leave_one_out_sign_change": any(item["delta_LOO_Eh"] < 0 for item in loo),
            "number_of_determinants_with_positive_LOO_diagnostic": positive,
            "ordered_additions": [{"alpha": d.alpha, "beta": d.beta} for d in selected],
            "leave_one_out": loo,
            "shapley": shapley,
            "pairwise_interactions": interactions,
            "diagnostic_note": "LOO changes final cardinality to 99; Shapley subsets vary cardinality and are not the fixed-K primary metric.",
        })
    write_json(ANALYSIS / "determinant_utility_anatomy.json", {"schema_version": 1, "diagnostic_only": True, "rows": anatomy_rows, "subset_rows": subset_rows})

    efficiency = []
    for row in summaries:
        efficiency.append({
            "experiment_id": row["experiment_id"],
            "stratum": row["stratum"],
            "role": row["role"],
            "shots_requested": row["shots"],
            "shots_returned": row["returned_shots"],
            "particle_valid": row["particle_valid"],
            "anchor_novel_r5": row["anchor_novel_r5"],
            "actual_hqc": row["actual_hqc"],
            "novel_per_hqc": row["novel_per_hqc"],
            "novel_per_valid_shot": row["novel_per_valid_shot"],
            "novel_per_requested_shot": row["novel_per_requested_shot"],
        })
    for prefix in prefix_rows:
        match = next(row for row in efficiency if row["experiment_id"] == prefix["experiment_id"])
        if prefix["r"] == 5 and prefix.get("status") == "ok":
            match.update({"GQ_r5_Eh": prefix["GQ_Eh"], "deltaG_registered_r5_Eh": prefix["deltaG_registered_Eh"], "gain_per_hqc_Eh": prefix["GQ_Eh"] / match["actual_hqc"], "excess_per_hqc_Eh": prefix["deltaG_registered_Eh"] / match["actual_hqc"]})
    write_rows("hqc_and_shot_efficiency.csv", efficiency)
    write_json(ANALYSIS / "hqc_and_shot_efficiency.json", {"schema_version": 1, "units": {"gain_per_hqc_Eh": "Eh/HQC", "novel_per_hqc": "determinants/HQC"}, "rows": efficiency})

    write_json(ANALYSIS / "manifest.json", {
        "schema_version": 1,
        "analysis": "zero_hqc_h2_v3_support_and_utility_anatomy",
        "frozen_hugr": HUGR,
        "candidate": "generation_2_hybrid_angle_3",
        "source_jobs": [row["experiment_id"] for row in summaries],
        "emulator_generation2_100_job_count": sum(row["stratum"] == "Helios-1E-emulator" for row in summaries),
        "physical_jobs_included": [row["experiment_id"] for row in summaries if row["stratum"] == "H2-1"],
        "shots_pooled": False,
        "hardware_submissions": 0,
        "parquet_status": "not_written; CSV is canonical portable row format",
    })
    print(json.dumps({"jobs": len(jobs), "valid_rows": len(row_level), "overlap_pairs": len(overlap_rows), "physical_utility_rows": len(prefix_rows), "anatomy_jobs": len(anatomy_rows), "output": str(ANALYSIS)}))


if __name__ == "__main__":
    main()
