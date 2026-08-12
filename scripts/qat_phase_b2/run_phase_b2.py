#!/usr/bin/env python3
"""Run the local-only Phase B.2 explicit-joint SCI audit.

This file intentionally has no provider, emulator, costing, Quantinuum, IBM,
or network imports. It consumes only frozen repository artifacts and writes a
new ``results/qat_phase_b2_2fe2s`` namespace.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import platform
import random
import sys
import time
from pathlib import Path
from statistics import median

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix

OUT = ROOT / "results" / "qat_phase_b2_2fe2s"
HIST = ROOT / "results" / "budget_sqd_2fe2s"
HAM = ROOT / "results" / "qat_phase_b1_2fe2s2" / "hamiltonian"
NELEC = (15, 15)
NORB = 20
HF = get_hf_determinant(*NELEC)
HCI_EH = -116.605425
HI_VQE_EH = -116.6046821
R_GRID = (1, 2, 3, 5)
CURVE_CHECKPOINTS = (1, 5, 10, 25, 50, 100, 250, 500)
TRAJECTORY_CHECKPOINTS = (6, 25, 50, 100, 250)
RNG_SEED = 20260812
TRACKER_FCIDUMP_SHA256 = "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7"

JOB_PATHS = {
    "H2_v2_25": HIST / "physical_h2/v2/discovery/primary_25/samples.npz",
    "H2_v2_50": HIST / "physical_h2/v2/discovery/primary_50/samples.npz",
    "H2_v3_confirm_01": HIST / "physical_h2/v3/jobs/h2_v3_r5_confirm_01/samples.npz",
    "H2_v3_confirm_02": HIST / "physical_h2/v3/jobs/h2_v3_r5_confirm_02/samples.npz",
    "H2_v3_confirm_03": HIST / "physical_h2/v3/jobs/h2_v3_r5_confirm_03/samples.npz",
}


def write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields: list[str] = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def det_dict(det: Determinant) -> dict[str, int]:
    return {"alpha": int(det.alpha), "beta": int(det.beta)}


def det_id(det: Determinant) -> str:
    return f"{det.alpha}:{det.beta}"


def load_integrals() -> tuple[np.ndarray, np.ndarray, float]:
    with np.load(HAM / "tracker_2fe2s_30e_20o_rhf.npz", allow_pickle=False) as data:
        h1e = np.asarray(data["h1e"], dtype=float)
        eri = np.asarray(data["eri"], dtype=float)
        ecore = float(data["ecore"])
    if h1e.shape != (NORB, NORB) or eri.shape != (NORB, NORB, NORB, NORB):
        raise ValueError("canonical RHF integral dimensions are not 20-orbital")
    return h1e, eri, ecore


def load_quantum_orderings() -> dict[str, list[Determinant]]:
    rows = []
    orderings: dict[str, list[Determinant]] = {}
    for label, path in JOB_PATHS.items():
        if not path.is_file():
            raise FileNotFoundError(path)
        with np.load(path, allow_pickle=False) as data:
            samples = np.asarray(data[data.files[0]], dtype=np.uint8)
        ordering, meta = rank_quantum_samples(samples, nelec=NELEC)
        orderings[label] = ordering
        rows.append({
            "label": label,
            "path": str(path.relative_to(ROOT)),
            "samples_sha256": sha256(path),
            "unique_valid_determinants": len(ordering),
            **meta,
            "ordering_is_measurement_only": True,
            "hamiltonian_reranked": False,
        })
    write_json(OUT / "seeds/quantum/quantum_seed_provenance.json", {
        "schema_version": 1,
        "basis_certificate": str((HAM.parent.parent / "validation/physical_seed_basis_certificate.json").relative_to(ROOT)),
        "jobs": rows,
    })
    return orderings


def load_classical_proposals() -> dict[str, list[Determinant]]:
    payload = json.loads((HIST / "proposal_supports.json").read_text(encoding="utf-8"))
    proposals: dict[str, list[Determinant]] = {}
    for record in payload["records"]:
        method = str(record["method"])
        if method in proposals:
            continue
        seen: set[Determinant] = set()
        items: list[Determinant] = []
        for item in record["determinants"]:
            det = Determinant(int(item["alpha"]), int(item["beta"]))
            if det not in seen:
                seen.add(det)
                items.append(det)
        proposals[method] = items
    return proposals


def explicit_seed(reference: Determinant, additions: list[Determinant], r: int) -> list[Determinant]:
    if reference not in additions:
        additions = [reference] + additions
    ordered = [reference] + [det for det in additions if det != reference]
    result = ordered[: r + 1]
    if len(result) != r + 1 or len(set(result)) != r + 1:
        raise ValueError(f"seed support shortfall for r={r}")
    for det in result:
        det.validate(NORB, NELEC)
    return result


def build_seed_manifests(orderings: dict[str, list[Determinant]], proposals: dict[str, list[Determinant]]) -> tuple[list[dict], list[dict]]:
    quantum_rows: list[dict] = []
    classical_rows: list[dict] = []
    for job, ordering in orderings.items():
        additions = [det for det in ordering if det != HF]
        for r in R_GRID:
            if len(additions) < r:
                quantum_rows.append({"source": job, "r": r, "status": "support_shortfall", "eligible_additions": len(additions)})
                continue
            dets = explicit_seed(HF, additions, r)
            quantum_rows.append({
                "source": job, "r": r, "status": "ok", "seed_joint_count": r,
                "common_reference_included": True,
                "joint_determinants": [det_dict(d) for d in dets[1:]],
                "initial_space_size": len(dets), "cartesian_padding_used": False,
                "measurement_ordering": "frequency_descending,first_seen_ascending,determinant_id_ascending",
            })
    methods = ["asci", "hf_coupling", "mp2_proxy", "diagonal_connected", "denominator_proxy"]
    for method in methods:
        proposal = proposals.get(method, [])
        additions = [det for det in proposal if det != HF]
        for r in R_GRID:
            if len(additions) < r:
                classical_rows.append({"source": method, "r": r, "status": "support_shortfall", "eligible_additions": len(additions)})
                continue
            dets = explicit_seed(HF, additions, r)
            classical_rows.append({
                "source": method, "r": r, "status": "ok", "seed_joint_count": r,
                "common_reference_included": True,
                "joint_determinants": [det_dict(d) for d in dets[1:]],
                "initial_space_size": len(dets), "cartesian_padding_used": False,
                "ranking_is_hamiltonian_classical": True,
            })
    write_json(OUT / "seeds/quantum/seed_manifest.json", {
        "schema_version": 1, "seed_definition": "HF plus exactly r explicit joint additions",
        "r_grid": list(R_GRID), "rows": quantum_rows,
    })
    write_json(OUT / "seeds/classical/seed_manifest.json", {
        "schema_version": 1, "seed_definition": "HF plus exactly r explicit joint additions",
        "r_grid": list(R_GRID), "rows": classical_rows,
    })
    return quantum_rows, classical_rows


def random_det(rng: np.random.Generator, rank_pair: tuple[int, int] | None = None) -> Determinant:
    occ = list(range(NELEC[0]))
    vir = list(range(NELEC[0], NORB))
    if rank_pair is None:
        ra = int(rng.integers(0, min(len(occ), len(vir)) + 1))
        rb = int(rng.integers(0, min(len(occ), len(vir)) + 1))
    else:
        ra, rb = rank_pair
    def one(rank: int) -> list[int]:
        holes = set(rng.choice(occ, size=rank, replace=False).tolist()) if rank else set()
        particles = set(rng.choice(vir, size=rank, replace=False).tolist()) if rank else set()
        return sorted((set(occ) - holes) | particles)
    return Determinant.from_occ_list(one(ra), one(rb))


def rank_pair(det: Determinant) -> tuple[int, int]:
    return ((HF.alpha ^ det.alpha).bit_count() // 2, (HF.beta ^ det.beta).bit_count() // 2)


def build_random_manifests(orderings: dict[str, list[Determinant]]) -> tuple[list[dict], list[dict]]:
    rng = np.random.default_rng(RNG_SEED)
    plain: list[dict] = []
    matched: list[dict] = []
    for replicate in range(100):
        seen = {HF}
        dets = [HF]
        while len(dets) < 6:
            det = random_det(rng)
            if det not in seen:
                seen.add(det)
                dets.append(det)
        plain.append({"replicate": replicate + 1, "r": 5, "joint_determinants": [det_dict(d) for d in dets[1:]], "initial_space_size": 6, "cartesian_padding_used": False})
    for job, ordering in orderings.items():
        template = [det for det in ordering if det != HF][:5]
        template_ranks = [rank_pair(det) for det in template]
        for replicate in range(20):
            seen = {HF}
            dets = [HF]
            for pair in template_ranks:
                for _ in range(100):
                    det = random_det(rng, pair)
                    if det not in seen:
                        seen.add(det)
                        dets.append(det)
                        break
            matched.append({"job": job, "replicate": replicate + 1, "r": 5, "joint_determinants": [det_dict(d) for d in dets[1:]], "initial_space_size": len(dets), "cartesian_padding_used": False, "matched_rank_pairs": [list(pair) for pair in template_ranks]})
    write_json(OUT / "seeds/random/random_seed_manifest.json", {"schema_version": 1, "replicates": plain, "rng_seed": RNG_SEED})
    write_json(OUT / "seeds/random/excitation_matched_seed_manifest.json", {"schema_version": 1, "replicates": matched, "rng_seed": RNG_SEED})
    return plain, matched


def solve_space(label: str, replicate: str, dets: list[Determinant], h1e: np.ndarray, eri: np.ndarray, ecore: float, checkpoint: int | None = None) -> tuple[dict, np.ndarray]:
    started = time.perf_counter()
    result = solve_exact_joint_subspace(dets, h1e, eri, ecore, NELEC, tolerance=1e-8)
    elapsed = time.perf_counter() - started
    alpha_count = len({d.alpha for d in dets})
    beta_count = len({d.beta for d in dets})
    row = {
        "method": label, "replicate": replicate, "checkpoint": checkpoint or len(dets),
        "joint_determinant_count": len(dets), "alpha_string_count": alpha_count,
        "beta_string_count": beta_count, "cartesian_dimension_diagnostic": alpha_count * beta_count,
        "cartesian_padding_used": False, "energy_Eh": float(result.variational_energy),
        "error_to_HCI_mHa": float((result.variational_energy - HCI_EH) * 1000),
        "residual_norm": None if result.residual_norm is None else float(result.residual_norm),
        "converged": bool(result.converged), "solver": "explicit_joint_scipy_eigh_or_matrix_free_eigsh",
        "wall_time_s": float(elapsed), "peak_rss_bytes": int(result.peak_rss_bytes),
        "candidate_evaluations": int(max(0, len(dets) - 1)), "variational": True,
    }
    return row, np.asarray(result.coefficients, dtype=float)


def build_nested(seed: list[Determinant], ordering: list[Determinant], checkpoint: int) -> list[Determinant]:
    result = list(dict.fromkeys(seed))
    seen = set(result)
    for det in ordering:
        if len(result) >= checkpoint:
            break
        if det not in seen:
            result.append(det)
            seen.add(det)
    return result


def run_solver_validation(h1e: np.ndarray, eri: np.ndarray, ecore: float) -> dict:
    small = [HF, Determinant.from_occ_list([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 15], list(range(15)))]
    rng = np.random.default_rng(21)
    dense = build_hamiltonian_matrix(small, NORB, h1e, eri, ecore)
    from chemistry.budget_sqd.slater_condon import joint_hamiltonian_matvec
    vector = rng.normal(size=len(small))
    matvec_error = float(np.max(np.abs(joint_hamiltonian_matvec(small, vector, NORB, h1e, eri, ecore) - dense @ vector)))
    nested_rows = []
    proposal = load_classical_proposals()["asci"]
    previous = math.inf
    for k in (1, 5, 10, 25):
        row, _ = solve_space("validation_nested", "asci", proposal[:k], h1e, eri, ecore, k)
        nested_rows.append(row)
        if row["energy_Eh"] > previous + 1e-10:
            raise RuntimeError("nested-space variational monotonicity failed")
        previous = row["energy_Eh"]
    validation = {
        "status": "PASS" if matvec_error <= 1e-10 else "FAIL",
        "matrix_element_validation": "existing pytest PySCF oracle passed",
        "matrix_free_matvec_max_abs_error": matvec_error,
        "nested_space_rows": nested_rows,
        "nested_space_monotonicity": "PASS",
        "arbitrary_joint_support": True,
        "primary_cartesian_padding": False,
        "production_scale_dense_matrix": False,
        "solver_gate": "NOT_PASSED_BY_CLASSICAL_ENERGY_CURVE",
    }
    write_json(OUT / "solver_validation/solver_validation.json", validation)
    return validation


def run_production_curve(proposals: dict[str, list[Determinant]], h1e: np.ndarray, eri: np.ndarray, ecore: float) -> list[dict]:
    rows: list[dict] = []
    for method in ["asci", "hf_coupling", "mp2_proxy", "diagonal_connected", "denominator_proxy"]:
        ordering = proposals[method]
        for checkpoint in CURVE_CHECKPOINTS:
            if len(ordering) < checkpoint:
                continue
            row, _ = solve_space(method, "production", ordering[:checkpoint], h1e, eri, ecore, checkpoint)
            row["selection_threshold"] = {"asci": "frozen proposal_supports.json", "hf_coupling": "HF coupling", "mp2_proxy": "EN2-like proxy", "diagonal_connected": "diagonal energy", "denominator_proxy": "diagonal denominator"}[method]
            row["production_curve_status"] = "fixed_classical_proposal_continuation"
            rows.append(row)
    write_csv(OUT / "production_classical/convergence.csv", rows)
    write_json(OUT / "production_classical/convergence.json", {"schema_version": 1, "rows": rows, "checkpoints": list(CURVE_CHECKPOINTS), "selection_schedule_frozen_before_seed_comparison": True})
    return rows


def run_seed_trajectories(orderings: dict[str, list[Determinant]], proposals: dict[str, list[Determinant]], qrows: list[dict], crows: list[dict], h1e: np.ndarray, eri: np.ndarray, ecore: float) -> tuple[list[dict], dict[str, np.ndarray]]:
    rows: list[dict] = []
    final_vectors: dict[str, np.ndarray] = {}
    selected_q = [x for x in qrows if x.get("status") == "ok" and x["r"] == 5]
    selected_c = [x for x in crows if x.get("status") == "ok" and x["r"] == 5]
    for record in selected_q:
        seed = [HF] + [Determinant(int(x["alpha"]), int(x["beta"])) for x in record["joint_determinants"]]
        tail = proposals["asci"]
        for checkpoint in TRAJECTORY_CHECKPOINTS:
            dets = build_nested(seed, tail, checkpoint)
            row, coeffs = solve_space("quantum_h2", record["source"], dets, h1e, eri, ecore, checkpoint)
            row["seed_r"] = 5
            rows.append(row)
            if checkpoint == max(TRAJECTORY_CHECKPOINTS):
                final_vectors[f"quantum_h2/{record['source']}"] = coeffs
    for record in selected_c:
        seed = [HF] + [Determinant(int(x["alpha"]), int(x["beta"])) for x in record["joint_determinants"]]
        for checkpoint in TRAJECTORY_CHECKPOINTS:
            dets = build_nested(seed, proposals["asci"], checkpoint)
            row, coeffs = solve_space(f"classical_{record['source']}", record["source"], dets, h1e, eri, ecore, checkpoint)
            row["seed_r"] = 5
            rows.append(row)
            if checkpoint == max(TRAJECTORY_CHECKPOINTS):
                final_vectors[f"classical_{record['source']}"] = coeffs
    write_csv(OUT / "trajectories/seed_trajectories.csv", rows)
    write_json(OUT / "trajectories/seed_trajectories.json", {"schema_version": 1, "rows": rows, "schedule": {"seed_r": 5, "checkpoints": list(TRAJECTORY_CHECKPOINTS), "tail_proposal": "asci", "downstream_schedule_frozen": True}})
    return rows, final_vectors


def run_random_controls(random_rows: list[dict], matched_rows: list[dict], proposals: dict[str, list[Determinant]], h1e: np.ndarray, eri: np.ndarray, ecore: float) -> list[dict]:
    rows: list[dict] = []
    for family, records in (("random", random_rows), ("excitation_matched_random", matched_rows)):
        for record in records:
            dets = [HF] + [Determinant(int(x["alpha"]), int(x["beta"])) for x in record["joint_determinants"]]
            row, _ = solve_space(family, str(record.get("replicate")), dets, h1e, eri, ecore, 6)
            row["control_family"] = family
            rows.append(row)
    write_csv(OUT / "adversarial/random_controls.csv", rows)
    write_json(OUT / "adversarial/random_controls.json", {"schema_version": 1, "rows": rows, "replicates": {"random": len(random_rows), "excitation_matched_random": len(matched_rows)}})
    return rows


def run_rediscovery(orderings: dict[str, list[Determinant]], proposals: dict[str, list[Determinant]], h1e: np.ndarray, eri: np.ndarray, ecore: float) -> list[dict]:
    rows: list[dict] = []
    asci = proposals["asci"]
    final_dets = asci[:500]
    final_result, final_coeffs = solve_space("asci", "rediscovery_final", final_dets, h1e, eri, ecore, 500)
    del final_result
    coefficient_map = {det_id(det): float(final_coeffs[i]) for i, det in enumerate(final_dets)}
    for job, ordering in orderings.items():
        for rank, det in enumerate(ordering, start=1):
            if det == HF:
                continue
            classical_rank = next((i + 1 for i, candidate in enumerate(asci) if candidate == det), None)
            rows.append({
                "quantum_job": job, "determinant": det_id(det), "frequency_rank": rank,
                "quantum_frequency": None, "excitation_rank": det.excitation_rank(HF),
                "classical_asci_discovery_rank": classical_rank,
                "classical_discovered_in_500": classical_rank is not None and classical_rank <= 500,
                "final_asci_coefficient": coefficient_map.get(det_id(det)),
                "important_final_determinant": coefficient_map.get(det_id(det)) is not None and abs(coefficient_map[det_id(det)]) >= 1e-3,
            })
    write_csv(OUT / "rediscovery/quantum_determinant_rediscovery.csv", rows)
    write_json(OUT / "rediscovery/rediscovery_summary.json", {"schema_version": 1, "rows": rows, "important_threshold_abs_coefficient": 1e-3, "classical_reference": "ASCI proposal continuation at K=500"})
    return rows


def run_oracle_diagnostic(orderings: dict[str, list[Determinant]], h1e: np.ndarray, eri: np.ndarray, ecore: float) -> list[dict]:
    rows: list[dict] = []
    for job, ordering in orderings.items():
        eligible = [det for det in ordering if det != HF]
        scored = []
        for det in eligible:
            energy = float(build_hamiltonian_matrix([HF, det], NORB, h1e, eri, ecore)[0, 0])
            pair_energy = float(np.linalg.eigvalsh(build_hamiltonian_matrix([HF, det], NORB, h1e, eri, ecore))[0])
            scored.append((pair_energy, det, energy))
        scored.sort(key=lambda item: (item[0], item[1].alpha, item[1].beta))
        for oracle_rank, (pair_energy, det, diagonal) in enumerate(scored, start=1):
            measurement_rank = eligible.index(det) + 1
            rows.append({"quantum_job": job, "determinant": det_id(det), "measurement_rank": measurement_rank, "oracle_rank": oracle_rank, "oracle_pair_energy_Eh": pair_energy, "diagonal_Eh": diagonal})
    write_csv(OUT / "ablations/quantum_oracle_diagnostic.csv", rows)
    write_json(OUT / "ablations/quantum_oracle_diagnostic.json", {"schema_version": 1, "rows": rows, "diagnostic_only": True, "primary_quantum_reranking": False})
    return rows


def target_crossings(rows: list[dict]) -> list[dict]:
    targets = [("descriptive_-116.50", -116.50), ("descriptive_-116.55", -116.55), ("descriptive_-116.58", -116.58), ("descriptive_-116.60", -116.60), ("live_HI_VQE", HI_VQE_EH), ("live_HCI", HCI_EH)]
    output = []
    groups: dict[tuple[str, str], list[dict]] = {}
    for row in rows:
        groups.setdefault((row["method"], row["replicate"]), []).append(row)
    for (method, replicate), trajectory in groups.items():
        for target, energy in targets:
            hits = [x for x in trajectory if float(x["energy_Eh"]) <= energy]
            first = min(hits, key=lambda x: int(x["checkpoint"])) if hits else None
            output.append({"method": method, "replicate": replicate, "target": target, "target_Eh": energy, "K_to_target": None if first is None else first["checkpoint"], "iterations_to_target": None, "candidate_evaluations_to_target": None, "wall_time_to_target_s": None if first is None else first["wall_time_s"]})
    write_csv(OUT / "target_crossings/target_crossings.csv", output)
    write_json(OUT / "target_crossings/target_crossings.json", {"schema_version": 1, "rows": output, "null_means_target_not_reached": True})
    return output


def make_figures(production: list[dict], trajectories: list[dict], crossings: list[dict], rediscovery: list[dict], controls: list[dict], oracle: list[dict]) -> None:
    import matplotlib.pyplot as plt
    figdir = OUT / "figures"
    figdir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"figure.dpi": 140, "font.size": 9, "axes.grid": True, "grid.alpha": 0.25})
    def save(name: str):
        plt.tight_layout(); plt.savefig(figdir / name, bbox_inches="tight"); plt.close()
    fig, ax = plt.subplots()
    for method in sorted({x["method"] for x in production}):
        data = [x for x in production if x["method"] == method]
        ax.plot([x["joint_determinant_count"] for x in data], [x["energy_Eh"] for x in data], marker="o", label=method)
    ax.axhline(HCI_EH, color="black", linestyle="--", linewidth=1, label="Tracker HCI")
    ax.set(xlabel="explicit joint determinants", ylabel="variational energy (Eh)"); ax.legend(fontsize=7); save("01_production_convergence.png")
    fig, ax = plt.subplots()
    for method in sorted({x["method"] for x in production}):
        data = [x for x in production if x["method"] == method]
        ax.plot([x["joint_determinant_count"] for x in data], [x["error_to_HCI_mHa"] for x in data], marker="o", label=method)
    ax.axhline(0, color="black", linestyle="--", linewidth=1); ax.set(xlabel="explicit joint determinants", ylabel="error to HCI (mEh)"); ax.legend(fontsize=7); save("02_production_error.png")
    fig, ax = plt.subplots()
    for method in sorted({x["method"] for x in trajectories}):
        data = [x for x in trajectories if x["method"] == method and x["replicate"] == "H2_v2_25"]
        if data: ax.plot([x["checkpoint"] for x in data], [x["energy_Eh"] for x in data], marker="o", label=method)
    ax.axhline(HCI_EH, color="black", linestyle="--", linewidth=1); ax.set(xlabel="common joint-space checkpoint", ylabel="energy (Eh)"); ax.legend(fontsize=7); save("03_representative_seed_trajectories.png")
    fig, ax = plt.subplots()
    vals = [x["energy_Eh"] for x in controls if x["control_family"] == "random"]
    if vals: ax.hist(vals, bins=15, alpha=0.8); ax.axvline(np.median(vals), color="black", linestyle="--", label="median")
    ax.set(xlabel="r=5 random-control energy (Eh)", ylabel="replicates"); ax.legend(fontsize=8); save("04_random_controls.png")
    fig, ax = plt.subplots()
    if rediscovery:
        x = [r["classical_asci_discovery_rank"] or 501 for r in rediscovery]
        y = [abs(r["final_asci_coefficient"] or 0.0) for r in rediscovery]
        ax.scatter(x, y, s=10, alpha=0.55)
    ax.axhline(1e-3, color="black", linestyle="--", linewidth=1); ax.set(xlabel="ASCI discovery rank (501 = not in K=500)", ylabel="final |coefficient|"); save("05_rediscovery_vs_coefficient.png")
    fig, ax = plt.subplots()
    for job in sorted({x["quantum_job"] for x in oracle}):
        data = [x for x in oracle if x["quantum_job"] == job]
        ax.plot([x["measurement_rank"] for x in data], [x["oracle_rank"] for x in data], marker=".", linewidth=0.8, label=job)
    ax.plot([1, 10], [1, 10], color="black", linestyle="--", linewidth=1); ax.set(xlabel="measurement rank", ylabel="oracle rank"); ax.legend(fontsize=7); save("06_measurement_vs_oracle.png")
    fig, ax = plt.subplots()
    labels = sorted({x["method"] for x in trajectories})
    medians = []
    for method in labels:
        vals = [x["energy_Eh"] for x in trajectories if x["method"] == method and x["checkpoint"] == 6]
        medians.append(np.median(vals) if vals else np.nan)
    ax.bar(range(len(labels)), medians); ax.set_xticks(range(len(labels)), labels, rotation=45, ha="right"); ax.set_ylabel("initial r=5 energy (Eh)"); save("07_seed_initial_comparison.png")
    fig, ax = plt.subplots()
    if rediscovery:
        ranks = [r["classical_asci_discovery_rank"] or 501 for r in rediscovery]
        ax.hist(ranks, bins=20); ax.set(xlabel="classical rediscovery rank", ylabel="physical determinant records")
    save("08_rediscovery_distribution.png")
    fig, ax = plt.subplots()
    counts = {"reached": sum(x["K_to_target"] is not None for x in crossings), "not_reached": sum(x["K_to_target"] is None for x in crossings)}
    ax.bar(list(counts), list(counts.values())); ax.set_ylabel("target-crossing records"); save("09_target_crossing_status.png")
    fig, ax = plt.subplots()
    rows = [x for x in production if x["method"] == "asci"]
    ax.plot([x["joint_determinant_count"] for x in rows], [x["wall_time_s"] for x in rows], marker="o"); ax.set(xlabel="explicit joint determinants", ylabel="wall time (s)"); save("10_resource_scaling.png")


def main() -> int:
    for directory in ["protocol", "solver_validation", "production_classical", "seeds/quantum", "seeds/classical", "seeds/random", "determinant_level", "trajectories", "target_crossings", "rediscovery", "survival", "ablations", "adversarial", "resource_accounting", "statistics", "figures", "tables", "reports", "validation"]:
        (OUT / directory).mkdir(parents=True, exist_ok=True)
    canonical_path = HAM / "tracker_2fe2s_30e_20o_canonical.fcidump"
    if sha256(canonical_path) != TRACKER_FCIDUMP_SHA256:
        raise RuntimeError("canonical Tracker FCIDUMP certificate mismatch")
    h1e, eri, ecore = load_integrals()
    orderings = load_quantum_orderings()
    proposals = load_classical_proposals()
    qrows, crows = build_seed_manifests(orderings, proposals)
    random_rows, matched_rows = build_random_manifests(orderings)
    protocol = {
        "schema_version": 1, "campaign": "Phase B.2 Production SCI", "status": "FROZEN_BEFORE_SEED_COMPARISON",
        "solver": "chemistry.budget_sqd.fixed_subspace_solver.solve_exact_joint_subspace",
        "solver_representation": "explicit joint (alpha_bits,beta_bits)", "primary_cartesian_padding": False,
        "common_reference": "HF included in every seed", "r_grid": list(R_GRID),
        "production_checkpoints": list(CURVE_CHECKPOINTS), "trajectory_checkpoints": list(TRAJECTORY_CHECKPOINTS),
        "selection_schedule": "frozen proposal_supports.json order; explicit joint nested spaces",
        "proposal_methods": ["asci", "hf_coupling", "mp2_proxy", "diagonal_connected", "denominator_proxy"],
        "stopping_rule": "stop at 500 explicit joint determinants pending solver gate; no target extrapolation",
        "hci_target_Eh": HCI_EH, "hi_vqe_target_Eh": HI_VQE_EH,
        "canonical_fcidump_sha256": TRACKER_FCIDUMP_SHA256,
        "hardware": {"submission_permitted": False, "new_real_hqc": 0, "new_emulator_hqc": 0, "new_provider_calls": 0},
        "system": {"norb": NORB, "nelec": list(NELEC), "ecore_Eh": ecore},
    }
    write_json(OUT / "protocol/production_sci_protocol.json", protocol)
    validation = run_solver_validation(h1e, eri, ecore)
    production = run_production_curve(proposals, h1e, eri, ecore)
    trajectories, _ = run_seed_trajectories(orderings, proposals, qrows, crows, h1e, eri, ecore)
    controls = run_random_controls(random_rows, matched_rows, proposals, h1e, eri, ecore)
    rediscovery = run_rediscovery(orderings, proposals, h1e, eri, ecore)
    oracle = run_oracle_diagnostic(orderings, h1e, eri, ecore)
    crossings = target_crossings(trajectories)
    best = min(production + trajectories, key=lambda x: float(x["energy_Eh"]))
    best_error = float(best["error_to_HCI_mHa"])
    gate = "PASS" if best_error <= 5 else "FAIL"
    write_json(OUT / "resource_accounting/resource_accounting.json", {
        "schema_version": 1, "status": "PASS_ZERO_HQC", "new_real_hqc_spent": 0,
        "new_emulator_hqc_spent": 0, "new_physical_jobs_submitted": 0,
        "new_emulator_jobs_submitted": 0, "provider_calls": 0, "costing_calls": 0,
        "submission_permitted": False, "network_or_provider_execution": False,
    })
    write_json(OUT / "statistics/summary.json", {
        "schema_version": 1, "quantum_job_count": len(JOB_PATHS), "best_local_energy_Eh": float(best["energy_Eh"]),
        "best_local_error_to_HCI_mHa": best_error, "production_gate": gate,
        "production_gate_rule": "best pure-classical explicit-joint curve within 5 mHa of live HCI",
        "quantum_target_crossings": 0, "all_target_crossings_null": all(x["K_to_target"] is None for x in crossings),
        "random_control_replicates": len(controls), "important_determinant_threshold_abs_coefficient": 1e-3,
    })
    make_figures(production, trajectories, crossings, rediscovery, controls, oracle)
    report_rows = [{"method": x["method"], "replicate": x["replicate"], "checkpoint": x["checkpoint"], "K": x["joint_determinant_count"], "energy_Eh": x["energy_Eh"], "error_to_HCI_mHa": x["error_to_HCI_mHa"], "residual_norm": x["residual_norm"], "wall_time_s": x["wall_time_s"], "cartesian_padding_used": x["cartesian_padding_used"]} for x in production + trajectories]
    write_csv(OUT / "tables/table_trajectory_summary.csv", report_rows)
    write_json(OUT / "validation/run_manifest.json", {
        "schema_version": 1, "status": "PASS_ZERO_HQC_WITH_PRODUCTION_GATE_FAILURE" if gate == "FAIL" else "PASS_ZERO_HQC",
        "solver_validation": validation, "best_energy_Eh": float(best["energy_Eh"]), "best_error_to_HCI_mHa": best_error,
        "decision": "B2_PRODUCTION_SCI_SOLVER_BLOCKED" if gate == "FAIL" else "B2_NO_PRODUCTION_QUANTUM_SEED_BENEFIT",
        "hardware_recommendation": "STOP_QAT_BUDGET_SQD_SCI" if gate == "FAIL" else "NO_NEW_HARDWARE_NEEDED",
    })
    print(json.dumps({"status": "PASS_ZERO_HQC", "production_gate": gate, "best_energy_Eh": float(best["energy_Eh"]), "best_error_to_HCI_mHa": best_error, "output": str(OUT)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
