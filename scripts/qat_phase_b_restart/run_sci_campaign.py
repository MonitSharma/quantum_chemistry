"""Run the zero-HQC SCI restart from the canonical Tracker Hamiltonian.

This driver is intentionally local-only.  It consumes frozen H2 samples and
proposal lists, solves every seed with the same PySCF selected-CI settings,
and writes a new Phase-B-R namespace.  No provider SDK, costing endpoint, or
submission path is imported here.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import platform
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples

from pyscf import ao2mo
from pyscf.fci import direct_spin1, selected_ci


OUT = ROOT / "results" / "qat_phase_b_restart_2fe2s"
HAM = ROOT / "results" / "qat_phase_b1_2fe2s2" / "hamiltonian"
HIST = ROOT / "results" / "budget_sqd_2fe2s"
H2 = HIST / "physical_h2"
NELEC = (15, 15)
NORB = 20
SEED_SIZE = 5
SCI_CUTOFF = 0.005
CI_COEFF_CUTOFF = 1e-4
MAX_CYCLES = 2
RNG_SEED = 20260812


@dataclass(frozen=True)
class Seed:
    method: str
    replicate: str
    determinants: tuple[Determinant, ...]
    source: str
    target_nalpha: int
    target_nbeta: int


def write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def det_key(d: Determinant) -> str:
    return f"{d.alpha}:{d.beta}"


def det_dict(d: Determinant) -> dict[str, int]:
    return {"alpha": int(d.alpha), "beta": int(d.beta)}


def read_samples(path: Path) -> np.ndarray:
    with np.load(path, allow_pickle=False) as data:
        return np.asarray(data[data.files[0]], dtype=np.uint8)


def unique_spin_sets(dets: Iterable[Determinant]) -> tuple[list[int], list[int]]:
    alpha = list(dict.fromkeys(int(d.alpha) for d in dets))
    beta = list(dict.fromkeys(int(d.beta) for d in dets))
    return sorted(alpha), sorted(beta)


def select_matched_spin_sets(candidates: list[Determinant], nalpha: int, nbeta: int) -> tuple[list[int], list[int]]:
    """Select deterministic spin-string sets with the requested cardinalities."""
    alpha: list[int] = []
    beta: list[int] = []
    for d in candidates:
        if d.alpha not in alpha and len(alpha) < nalpha:
            alpha.append(d.alpha)
        if d.beta not in beta and len(beta) < nbeta:
            beta.append(d.beta)
        if len(alpha) == nalpha and len(beta) == nbeta:
            break
    if len(alpha) != nalpha or len(beta) != nbeta:
        raise ValueError(f"proposal shortfall for matched spin space ({nalpha}, {nbeta})")
    return sorted(alpha), sorted(beta)


def make_seed(method: str, replicate: str, candidates: list[Determinant], source: str, target: tuple[int, int] | None = None) -> Seed:
    if target is None:
        dets = tuple(candidates[:SEED_SIZE])
        alpha, beta = unique_spin_sets(dets)
    else:
        alpha, beta = select_matched_spin_sets(candidates, *target)
        selected = list(d for d in candidates if d.alpha in alpha and d.beta in beta)[:SEED_SIZE]
        # Preserve enough observed joint determinants to reconstruct the
        # common matched spin-string space during the solver call.
        for candidate in candidates:
            if len(set(d.alpha for d in selected)) >= target[0] and len(set(d.beta for d in selected)) >= target[1]:
                break
            if candidate not in selected:
                selected.append(candidate)
        dets = tuple(selected)
    if not dets or not alpha or not beta:
        raise ValueError(f"empty seed {method}/{replicate}")
    return Seed(method, replicate, dets, source, len(alpha), len(beta))


def dets_from_spin_sets(alpha: list[int], beta: list[int], ordered: list[Determinant]) -> list[Determinant]:
    wanted = {(a, b) for a in alpha for b in beta}
    result = [d for d in ordered if (d.alpha, d.beta) in wanted]
    # Ensure each matched Cartesian space has a stable provenance even when a
    # proposal did not contain all Cartesian products.
    present = {(d.alpha, d.beta) for d in result}
    for a in alpha:
        for b in beta:
            if (a, b) not in present:
                result.append(Determinant(a, b))
    return result


def load_proposals() -> dict[str, list[Determinant]]:
    payload = json.loads((HIST / "proposal_supports.json").read_text(encoding="utf-8"))
    out: dict[str, list[Determinant]] = {}
    for record in payload["records"]:
        method = str(record["method"])
        out[method] = [Determinant(int(x["alpha"]), int(x["beta"])) for x in record["determinants"]]
    return out


def load_quantum_orderings() -> dict[str, list[Determinant]]:
    entries = {
        "H2_v2_25": H2 / "v2/discovery/primary_25/samples.npz",
        "H2_v2_50": H2 / "v2/discovery/primary_50/samples.npz",
        **{f"H2_v3_confirm_{i:02d}": H2 / f"v3/jobs/h2_v3_r5_confirm_{i:02d}/samples.npz" for i in range(1, 4)},
    }
    orderings: dict[str, list[Determinant]] = {}
    rows = []
    for label, path in entries.items():
        samples = read_samples(path)
        ordering, meta = rank_quantum_samples(samples, nelec=NELEC)
        orderings[label] = ordering
        rows.append({"label": label, "path": str(path.relative_to(ROOT)), "sha256": sha256(path), **meta, "unique_valid": len(ordering)})
    write_json(OUT / "physical_seed_provenance" / "quantum_seed_orderings.json", {"schema_version": 1, "jobs": rows})
    return orderings


def make_seeds() -> list[Seed]:
    quantum = load_quantum_orderings()
    proposals = load_proposals()
    seeds: list[Seed] = []
    # Every historical primary job remains an independent quantum replicate.
    matched_target = (3, 3)
    for label, ordering in quantum.items():
        seeds.append(make_seed("quantum_h2", label, ordering, f"frozen physical H2 sample {label}", matched_target))
    union = list(dict.fromkeys(d for ordering in quantum.values() for d in ordering))
    seeds.append(make_seed("quantum_h2_union", "all_five_jobs", union, "union of five frozen H2 jobs", matched_target))

    classical_names = ["asci", "hf_coupling", "mp2_proxy", "diagonal_connected", "uniform"]
    target = matched_target
    for name in classical_names:
        candidates = proposals.get(name)
        if not candidates:
            raise ValueError(f"missing classical proposal {name}")
        seeds.append(make_seed(f"classical_{name}", "matched_to_H2_v2_25", candidates, f"frozen proposal_supports.json:{name}", target))

    rng = np.random.default_rng(RNG_SEED)
    alpha_sector = sector_spin_strings(NORB, NELEC[0])
    beta_sector = sector_spin_strings(NORB, NELEC[1])
    for i in range(10):
        chosen = [Determinant(int(a), int(b)) for a, b in zip(rng.choice(alpha_sector, size=SEED_SIZE, replace=False), rng.choice(beta_sector, size=SEED_SIZE, replace=False))]
        seeds.append(make_seed("random_matched", f"replicate_{i+1:02d}", chosen, f"deterministic local RNG seed {RNG_SEED}"))
    seed_rows = []
    for seed in seeds:
        seed_rows.append({"method": seed.method, "replicate": seed.replicate, "source": seed.source, "joint_seed_determinants": [det_dict(d) for d in seed.determinants], "n_alpha_strings": seed.target_nalpha, "n_beta_strings": seed.target_nbeta, "cartesian_dimension": seed.target_nalpha * seed.target_nbeta})
    write_json(OUT / "seeds" / "seed_manifest.json", {"schema_version": 1, "seed_size": SEED_SIZE, "seeds": seed_rows})
    return seeds


def _combinations(values: Iterable[int], r: int):
    values = tuple(values)
    if r == 0:
        yield ()
    elif r == 1:
        for x in values:
            yield (x,)
    else:
        for i in range(len(values) - r + 1):
            for tail in _combinations(values[i + 1 :], r - 1):
                yield (values[i],) + tail


def sector_spin_strings(norb: int, nocc: int) -> list[int]:
    return [sum(1 << i for i in combination) for combination in _combinations(range(norb), nocc)]


def solver() -> selected_ci.SelectedCI:
    myci = selected_ci.SelectedCI()
    myci.conv_tol = 1e-8
    myci.max_cycle = 100
    myci.max_space = 50
    myci.nroots = 1
    myci.select_cutoff = SCI_CUTOFF
    myci.ci_coeff_cutoff = CI_COEFF_CUTOFF
    myci.verbose = 0
    return myci


def solve_seed(seed: Seed, h1e: np.ndarray, eri: np.ndarray, ecore: float) -> tuple[list[dict], dict]:
    alpha, beta = select_matched_spin_sets(list(seed.determinants), seed.target_nalpha, seed.target_nbeta) if len(seed.determinants) < seed.target_nalpha * seed.target_nbeta else unique_spin_sets(seed.determinants)
    # The seed manifest's spin-string space is the actual fixed-space input.
    # For a matched classical seed we materialize the complete Cartesian space.
    alpha = sorted(set(alpha))
    beta = sorted(set(beta))
    myci = solver()
    h2e = direct_spin1.absorb_h1e(h1e, eri, NORB, NELEC, .5)
    h2e = ao2mo.restore(1, h2e, NORB)
    trajectories: list[dict] = []
    civec = None
    for cycle in range(MAX_CYCLES + 1):
        started = time.perf_counter()
        energy, civec = selected_ci.kernel_fixed_space(myci, h1e, eri, NORB, NELEC, (np.asarray(alpha, dtype=np.int64), np.asarray(beta, dtype=np.int64)), ci0=civec)
        elapsed = time.perf_counter() - started
        current_alpha = [int(x) for x in civec._strs[0]]
        current_beta = [int(x) for x in civec._strs[1]]
        coeff = np.asarray(civec).reshape(len(current_alpha), len(current_beta))
        norm = float(np.linalg.norm(coeff))
        trajectories.append({"method": seed.method, "replicate": seed.replicate, "cycle": cycle, "energy_Eh": float(energy), "energy_mHa": float(energy * 1000.0), "error_to_HCI_mHa": None, "n_alpha_strings": len(current_alpha), "n_beta_strings": len(current_beta), "cartesian_dimension": len(current_alpha) * len(current_beta), "wall_time_s": float(elapsed), "peak_memory_mb": None, "candidate_evaluations": int(2 * NORB * NORB * (len(current_alpha) + len(current_beta))), "coefficient_norm": norm, "solver": "pyscf.selected_ci.kernel_fixed_space", "select_cutoff": SCI_CUTOFF, "ci_coeff_cutoff": CI_COEFF_CUTOFF})
        if cycle == MAX_CYCLES:
            break
        expanded = selected_ci.enlarge_space(myci, civec, eri, NORB, NELEC)
        civec = expanded
        alpha = [int(x) for x in civec._strs[0]]
        beta = [int(x) for x in civec._strs[1]]
    final = trajectories[-1]
    final_alpha = [int(x) for x in civec._strs[0]]
    final_beta = [int(x) for x in civec._strs[1]]
    coeff = np.asarray(civec).reshape(len(final_alpha), len(final_beta))
    coeff_map = {(a, b): float(coeff[i, j]) for i, a in enumerate(final_alpha) for j, b in enumerate(final_beta)}
    seed_keys = {det_key(d) for d in seed.determinants}
    survival = [{"determinant": det_key(d), "alpha": d.alpha, "beta": d.beta, "survived": (d.alpha in final_alpha and d.beta in final_beta), "coefficient": coeff_map.get((d.alpha, d.beta))} for d in seed.determinants]
    summary = {"method": seed.method, "replicate": seed.replicate, "source": seed.source, "seed_joint_count": len(seed.determinants), "seed_n_alpha_strings": seed.target_nalpha, "seed_n_beta_strings": seed.target_nbeta, "initial_cartesian_dimension": seed.target_nalpha * seed.target_nbeta, "final": final, "seed_survival_count": sum(int(x["survived"]) for x in survival), "seed_survival_fraction": sum(int(x["survived"]) for x in survival) / len(survival), "seed_survival": survival, "final_support_hash": hashlib.sha256(json.dumps({"alpha": final_alpha, "beta": final_beta}, sort_keys=True).encode()).hexdigest()}
    return trajectories, summary


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("\n", encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def random_robustness(orderings: dict[str, list[Determinant]]) -> dict:
    rng = np.random.default_rng(RNG_SEED)
    alpha_sector = sector_spin_strings(NORB, NELEC[0])
    beta_sector = sector_spin_strings(NORB, NELEC[1])
    rows = []
    for i in range(1000):
        ds = [Determinant(int(a), int(b)) for a, b in zip(rng.choice(alpha_sector, size=SEED_SIZE, replace=False), rng.choice(beta_sector, size=SEED_SIZE, replace=False))]
        a, b = unique_spin_sets(ds)
        rows.append({"replicate": i + 1, "seed_size": SEED_SIZE, "n_alpha_strings": len(a), "n_beta_strings": len(b), "cartesian_dimension": len(a) * len(b), "unique_joint_determinants": len(set(ds))})
    q = list(dict.fromkeys(d for x in orderings.values() for d in x))
    q_a, q_b = unique_spin_sets(q[:SEED_SIZE])
    return {"schema_version": 1, "random_seed": RNG_SEED, "replicates": 1000, "downstream_sci_replicates": 10, "matched_reference": {"n_alpha_strings": len(q_a), "n_beta_strings": len(q_b), "cartesian_dimension": len(q_a) * len(q_b)}, "summary": {"mean_cartesian_dimension": float(np.mean([x["cartesian_dimension"] for x in rows])), "max_cartesian_dimension": max(x["cartesian_dimension"] for x in rows), "min_cartesian_dimension": min(x["cartesian_dimension"] for x in rows)}, "rows": rows}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    npz = HAM / "tracker_2fe2s_30e_20o_rhf.npz"
    with np.load(npz, allow_pickle=False) as data:
        h1e = np.asarray(data["h1e"], dtype=float)
        eri = np.asarray(data["eri"], dtype=float)
        ecore = float(data["ecore"])
    orderings = load_quantum_orderings()
    seeds = make_seeds()
    all_trajectories: list[dict] = []
    summaries: list[dict] = []
    for index, seed in enumerate(seeds, start=1):
        trajectories, summary = solve_seed(seed, h1e, eri, ecore)
        all_trajectories.extend(trajectories)
        summaries.append(summary)
        print(f"[{index}/{len(seeds)}] {seed.method}/{seed.replicate}: {summary['final']['energy_mHa']:.6f} mHa, D={summary['final']['cartesian_dimension']}", flush=True)
    write_csv(OUT / "trajectories" / "sci_trajectories.csv", all_trajectories)
    write_json(OUT / "trajectories" / "sci_trajectories.json", {"schema_version": 1, "settings": {"seed_size": SEED_SIZE, "max_cycles": MAX_CYCLES, "select_cutoff": SCI_CUTOFF, "ci_coeff_cutoff": CI_COEFF_CUTOFF, "canonical_basis": "Tracker Hamiltonian represented in the proven RHF basis"}, "rows": all_trajectories})
    write_json(OUT / "solver" / "solver_summary.json", {"schema_version": 1, "status": "COMPLETED", "solver": "PySCF selected_ci.kernel_fixed_space + enlarge_space", "settings": {"norb": NORB, "nelec": list(NELEC), "seed_size": SEED_SIZE, "max_cycles": MAX_CYCLES, "select_cutoff": SCI_CUTOFF, "ci_coeff_cutoff": CI_COEFF_CUTOFF, "ecore_Eh": ecore}, "hamiltonian": {"path": str(npz.relative_to(ROOT)), "sha256": sha256(npz)}, "runs": summaries})
    write_json(OUT / "survival" / "seed_survival.json", {"schema_version": 1, "runs": summaries})
    write_json(OUT / "ablations" / "random_seed_robustness.json", random_robustness(orderings))
    write_json(OUT / "matched_classical" / "matched_classical_runs.json", {"schema_version": 1, "runs": [x for x in summaries if x["method"].startswith("classical_")]})
    write_json(OUT / "physical_seed_provenance" / "physical_seed_basis_reference.json", {"schema_version": 1, "certificate": "results/qat_phase_b1_2fe2s2/validation/physical_seed_basis_certificate.json", "basis": "RHF canonical active-space basis", "decoder": "first 20 bits alpha, next 20 bits beta", "hardware_execution_in_this_restart": False})
    write_json(OUT / "resource_accounting.json", {"schema_version": 1, "new_real_hqc_spent": 0, "new_emulator_hqc_spent": 0, "new_physical_jobs_submitted": 0, "provider_calls": 0, "costing_calls": 0, "local_sci_runs": len(summaries), "random_seed_replicates": 1000, "status": "PASS_ZERO_HQC"})
    write_json(OUT / "campaign_manifest.json", {"schema_version": 1, "campaign": "BUDGET-SQD SCI QAT Phase B restart", "canonical_tracker_source": "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump", "working_basis": "RHF representation proven unitarily equivalent in B1", "frozen_physical_inputs": ["results/budget_sqd_2fe2s/physical_h2/v2", "results/budget_sqd_2fe2s/physical_h2/v3"], "new_real_hqc_spent": 0, "new_emulator_hqc_spent": 0, "submission_permitted": False, "provider_execution": False, "runs": len(summaries)})
    print(json.dumps({"status": "PASS_ZERO_HQC", "runs": len(summaries), "out": str(OUT)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
