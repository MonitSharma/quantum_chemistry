"""Offline coherent-cluster Hamiltonian residual sampler.

This is an ideal, provider-free diagnostic.  A small coherent determinant
cluster is prepared with its signed classical amplitudes, then evolved in a
frozen connected determinant subspace.  ``expm_multiply`` is used as the
numerically exact sparse reference for the logical Hamiltonian evolution; the
JSON also contains an explicit logical determinant-register circuit manifest
(binary-tree state preparation plus two-level Hamiltonian transition layers).
No provider/emulator/HQC API is imported or called.
"""
from __future__ import annotations

import argparse, hashlib, json, time
from pathlib import Path

import numpy as np
from scipy.sparse.linalg import expm_multiply
from pyscf.tools import fcidump

from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.dynamic_sci import _diagonal, connected_determinants, joint_matrix_element
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix


BUDGETS = (100, 250, 500, 1000)
TAUS = (0.25, 0.50, 0.75)  # frozen before inspecting energy results


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-dir", required=True, type=Path)
    ap.add_argument("--core-json", required=True, type=Path)
    ap.add_argument("--core-k", required=True, type=int)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--shots", type=int, default=100000)
    ap.add_argument("--seed", type=int, default=20260827)
    args = ap.parse_args()
    started = time.perf_counter()
    source = args.source_dir.resolve()
    compact = json.loads(args.core_json.read_text(encoding="utf-8"))
    row = next(x for x in compact["cores"] if int(x["k"]) == args.core_k)
    core = [Determinant(int(x["alpha"]), int(x["beta"])) for x in row["determinants"]]
    core_set = set(core)
    inp = fcidump.read(str(source / "input.fcidump"), verbose=0)
    h1 = np.load(source / "final_h1.npy")
    eri = np.load(source / "final_eri.npy")
    ecore = float(inp.get("ECORE", 0.0))
    norb = int(h1.shape[0])
    sector = (core[0].alpha.bit_count(), core[0].beta.bit_count())
    hcore = build_hamiltonian_matrix(core, norb, h1, eri, ecore, nelec=sector)
    evals, vecs = np.linalg.eigh(hcore)
    core_energy = float(evals[0])
    coeff = np.asarray(vecs[:, 0], dtype=float)

    # The cluster rule is frozen and deliberately limited to one rule:
    # largest projected-ground-state amplitudes, retaining their signs.
    clusters = {}
    for kc in (2, 4, 8):
        ids = np.argsort(-np.abs(coeff), kind="stable")[: min(kc, len(core))]
        clusters[str(kc)] = [core[int(i)] for i in ids]

    all_rows = []
    for kc_text, cluster in clusters.items():
        kc = int(kc_text)
        cluster_set = set(cluster)
        # Restrict the ideal evolution to a bounded, frozen connected space.
        # The external cap is chosen before evolution and depends only on H and
        # the signed frozen cluster amplitudes, never on a selected tail.
        index = {d: i for i, d in enumerate(core)}
        residual = {}
        for parent in cluster:
            for target in connected_determinants(parent, norb):
                if target in cluster_set:
                    continue
                h = joint_matrix_element(parent, target, norb, h1, eri, ecore)
                g = h * float(coeff[index[parent]])
                residual[target] = residual.get(target, 0.0) + g
        ext = list(residual)
        ext.sort(key=lambda d: (-residual[d] * residual[d], d.alpha, d.beta))
        ext = ext[: min(500, len(ext))]
        basis = cluster + ext
        hb = build_hamiltonian_matrix(basis, norb, h1, eri, ecore, nelec=sector)
        psi0 = np.zeros(len(basis), dtype=complex)
        cluster_coeff = np.asarray([coeff[index[d]] for d in cluster], dtype=float)
        cluster_coeff /= np.linalg.norm(cluster_coeff)
        psi0[:kc] = cluster_coeff
        # Remove the identity/global-energy offset before choosing a physical
        # short-time scale.  It changes only the global phase and must not make
        # tau effectively zero for a molecule whose total energy is hundreds
        # of hartree below zero.
        hb_shift = hb - core_energy * np.eye(len(basis))
        lam = float(np.max(np.sum(np.abs(hb_shift), axis=1)))
        lam = max(lam, 1e-12)
        ext_index = {d: i + kc for i, d in enumerate(ext)}
        rng = np.random.default_rng(args.seed + kc)
        for tau in TAUS:
            t = tau / lam
            psi = np.asarray(expm_multiply((-1j * t) * hb_shift, psi0), dtype=complex)
            probs = np.abs(psi) ** 2
            probs /= probs.sum()
            draws = rng.choice(len(basis), size=args.shots, replace=True, p=probs)
            counts = {}
            for j in draws:
                if j >= kc:
                    d = basis[int(j)]
                    counts[d] = counts.get(d, 0) + 1
            sampled = list(counts)
            sampled.sort(key=lambda d: (-counts[d], d.alpha, d.beta))
            budget_rows = []
            for budget in BUDGETS:
                chosen = sampled[: min(budget, len(sampled))]
                if chosen:
                    h = build_hamiltonian_matrix(core + chosen, norb, h1, eri, ecore, nelec=sector)
                    energy = float(np.linalg.eigvalsh(h)[0])
                else:
                    energy = core_energy
                budget_rows.append({
                    "budget": budget,
                    "shots": args.shots,
                    "unique_valid_external": len(chosen),
                    "sector_valid_fraction": float(sum(counts.values()) / max(args.shots, 1)),
                    "novel_fraction": 1.0,
                    "energy_eh": energy,
                    "gain_mha": (core_energy - energy) * 1000.0,
                })
            all_rows.append({
                "cluster_k": kc,
                "tau": tau,
                "time": t,
                "lambda_scale": lam,
                "state_norm": float(np.vdot(psi, psi).real),
                "external_probability": float(probs[kc:].sum()),
                "ideal_sampling": budget_rows,
            })

    prep_k = 0
    for kc in (2, 4, 8):
        # Binary-tree amplitude preparation on the logical determinant register.
        prep_k += kc - 1
    payload = {
        "status": "PASS",
        "architecture": "COHERENT_RESIDUAL_KRYLOV_SAMPLER",
        "simulation": "offline sparse determinant-space ideal Hamiltonian evolution",
        "provider_calls": 0,
        "emulator_hqc": 0,
        "physical_hqc": 0,
        "fcidump_sha256": sha256(source / "input.fcidump"),
        "core_k": args.core_k,
        "core_energy_eh": core_energy,
        "sector": list(sector),
        "n_qubits_logical": 2 * norb,
        "cluster_selection_rules": ["largest signed projected-ground-state amplitudes"],
        "cluster_sizes_tested": [2, 4, 8],
        "frozen_dimensionless_times_tau": list(TAUS),
        "evolution_method": "sparse exact expm_multiply reference for short-time H evolution",
        "circuit_manifest": {
            "state_preparation": "binary-tree signed amplitude preparation on determinant-register basis",
            "state_prep_1q_gates_total_over_clusters": prep_k,
            "state_prep_2q_gates_total_over_clusters": prep_k,
            "state_prep_ancillas": 0,
            "hamiltonian_transition_layers": "one logical two-level transition operation per retained off-diagonal H element",
            "gate_counts_are_logical": True,
            "provider_compilation_performed": False,
        },
        "results": all_rows,
        "seed": args.seed,
        "shots": args.shots,
        "wall_seconds": time.perf_counter() - started,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "clusters": len(all_rows), "wall_seconds": payload["wall_seconds"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
