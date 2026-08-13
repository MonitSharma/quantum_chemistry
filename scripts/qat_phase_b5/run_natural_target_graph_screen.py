"""Screen a target-structure-derived natural-basis graph with held-out support.

The public natural top-512 table is split deterministically: rows 1--256 are
used only to construct orbital-pair weights, while rows 257--512 are held out
for reporting.  No public determinant is appended to the measured proposal or
to the variational recovery space.  This is a zero-HQC design diagnostic.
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
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.correlated_sampler import CorrelatedSamplerSpec, resource_metrics, sample_with_cudaq_direct_tensornet, sector_counts
from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace

NORB = 20
NELEC = (15, 15)
HF = (1 << 15) - 1
DEFAULT_FCIDUMP = ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_orbital.fcidump"
DEFAULT_SUPPORT = ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_top512_support_rediagonalized.csv"
DEFAULT_OUT = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/natural_target_graph_screen.json"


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
    if len(bits) != NORB or bits.count("1") != 15:
        raise ValueError(f"invalid occupation string: {bits!r}")
    return sum(1 << index for index, value in enumerate(bits) if value == "1")


def load_support(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) != 512:
        raise ValueError(f"expected 512 public natural support rows, found {len(rows)}")
    return [{"alpha": bits_to_int(str(row["alpha"])), "beta": bits_to_int(str(row["beta"])), "coefficient": float(row["coefficient"])} for row in rows]


def target_graph(training: list[dict], j_count: int) -> tuple[list[tuple[int, int]], list[tuple[int, int]], dict]:
    spatial = Counter()
    cross = Counter()
    for row in training:
        weight = float(row["coefficient"]) ** 2
        for bits in (int(row["alpha"]), int(row["beta"])):
            holes = [i for i in range(15) if bits & (1 << i) and not (HF & (1 << i))]
            particles = [i for i in range(15, NORB) if bits & (1 << i) and not (HF & (1 << i))]
            # The natural support is mostly higher-rank, so count every
            # occupied-to-virtual transition implied by the determinant.
            changed = [i for i in range(NORB) if (bits ^ HF) & (1 << i)]
            for p in changed:
                for q in changed:
                    if p < q and ((p < 15) != (q < 15)):
                        spatial[(min(p, q), max(p, q))] += weight
            _ = holes, particles
        alpha_changed = [i for i in range(NORB) if (int(row["alpha"]) ^ HF) & (1 << i)]
        beta_changed = [i for i in range(NORB) if (int(row["beta"]) ^ HF) & (1 << i)]
        if alpha_changed and beta_changed:
            alpha_particles = [i for i in alpha_changed if i >= 15]
            beta_particles = [i for i in beta_changed if i >= 15]
            for p in alpha_particles:
                for q in beta_particles:
                    cross[(p, q)] += weight
    # Only occupied-virtual Givens edges can create support from the HF seed.
    all_ov = [(p, q) for p in range(15) for q in range(15, NORB)]
    ordered_ov = sorted(all_ov, key=lambda edge: (-spatial[edge], edge))
    graph = ordered_ov[:19]
    if len(graph) < 19:
        raise RuntimeError("target graph did not provide enough occupied-virtual edges")
    j_pairs = [edge for edge, _ in sorted(cross.items(), key=lambda item: (-item[1], item[0]))[:j_count]]
    if len(j_pairs) < j_count:
        # Deterministic zero-weight completion is explicit and only affects
        # circuit connectivity; it is not a hidden determinant injection.
        fallback = [(p, q) for p in range(15, NORB) for q in range(15, NORB) if (p, q) not in j_pairs]
        j_pairs.extend(fallback[: j_count - len(j_pairs)])
    return graph, j_pairs, {"training_rows": len(training), "training_weight": float(sum(float(row["coefficient"]) ** 2 for row in training)), "top_spatial_pairs": [[list(edge), float(spatial[edge])] for edge in sorted(spatial, key=lambda edge: (-spatial[edge], edge))[:30]], "top_cross_virtual_pairs": [[list(edge), float(cross[edge])] for edge in sorted(cross, key=lambda edge: (-cross[edge], edge))[:30]]}


def specs(graph: list[tuple[int, int]], j_pairs: list[tuple[int, int]], graph_meta: dict, fcidump: Path, gscales: list[float], jscale: float, ordering: str, layers: int):
    graph_values = [graph_meta_value(graph_meta, edge) for edge in graph]
    lo, hi = min(graph_values), max(graph_values)
    normalized = [1.0 if hi == lo else (value - lo) / (hi - lo) for value in graph_values]
    g_edges = tuple([(p, q) for p, q in graph] + [(NORB + p, NORB + q) for p, q in graph])
    candidates = []
    for index, gscale in enumerate(gscales):
        g_angles = tuple(float(gscale * (0.25 + 0.75 * value)) for value in normalized for _ in (0, 1))
        j_edges = tuple((p, NORB + q) for p, q in j_pairs)
        j_angles = tuple(float(jscale * (0.5 + 0.5 * ((index + 1) / len(j_pairs)))) for index in range(len(j_pairs)))
        candidates.append(CorrelatedSamplerSpec(
            candidate_id=f"natural_target_graph_{ordering}_J{len(j_pairs)}_G{gscale:g}",
            g1_edges=g_edges, g1_angles=g_angles,
            jastrow_edges=j_edges, jastrow_angles=j_angles,
            g2_edges=g_edges, g2_angles=g_angles,
            seed=20260817, jastrow_layers=layers, ordering=ordering,
            source_artifacts=(str(fcidump.relative_to(ROOT)), str(DEFAULT_SUPPORT.relative_to(ROOT))),
            rationale="training-half public natural support graph; held-out half is validation only",
        ))
    return candidates


def graph_meta_value(meta: dict, edge: tuple[int, int]) -> float:
    for pair, value in meta["top_spatial_pairs"]:
        if tuple(pair) == edge:
            return float(value)
    return 0.0


def analyze(spec, rows, h1e, eri, ecore, heldout: list[dict]) -> dict:
    determinants = [Determinant.from_sqd_convention(row) for row in rows]
    valid = [det for det in determinants if det.is_valid(*NELEC)]
    canonical = np.asarray([det.to_bool_array(NORB) for det in valid], dtype=bool)
    ordering, ranking = rank_quantum_samples(canonical, nelec=NELEC) if valid else ([], {})
    heldout_keys = {(int(row["alpha"]), int(row["beta"])) for row in heldout}
    heldout_weights = {(int(row["alpha"]), int(row["beta"])): float(row["coefficient"]) ** 2 for row in heldout}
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
    return {"candidate": spec.manifest(), "resource_metrics": resource_metrics(spec), "sector_metrics": sector_counts(rows), "unique_valid_determinants": len(ordering), "mixed_spin_valid_shots": sum(int(det.alpha != hf.alpha and det.beta != hf.beta) for det in valid), "heldout_support_hits": len(target_hits), "heldout_support_hit_fraction": len(target_hits) / len(heldout_keys) if heldout_keys else 0.0, "heldout_support_weight_fraction": sum(heldout_weights[key] for key in target_hits) / sum(heldout_weights.values()) if heldout_weights else 0.0, "ranking": ranking, "fixed_budget_variational": fixed}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fcidump", type=Path, default=DEFAULT_FCIDUMP)
    parser.add_argument("--support", type=Path, default=DEFAULT_SUPPORT)
    parser.add_argument("--shots", type=int, default=1000)
    parser.add_argument("--gscales", nargs="+", type=float, default=[0.12, 0.24, 0.36, 0.48])
    parser.add_argument("--jscale", type=float, default=0.70)
    parser.add_argument("--ordering", choices=("g_j_g", "lucj_u_j_u_dagger"), default="g_j_g")
    parser.add_argument("--layers", type=int, default=2)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    fcidump = args.fcidump if args.fcidump.is_absolute() else ROOT / args.fcidump
    support = args.support if args.support.is_absolute() else ROOT / args.support
    output = args.output if args.output.is_absolute() else ROOT / args.output
    h1e, eri, ecore = load_fcidump(fcidump)
    rows = load_support(support)
    graph, j_pairs, meta = target_graph(rows[:256], 8)
    # Store exact weights for graph provenance; the sampler itself receives
    # only the resulting edge list and deterministic angle schedule.
    meta["graph_edges"] = [list(edge) for edge in graph]
    meta["jastrow_spatial_pairs"] = [list(edge) for edge in j_pairs]
    candidates = specs(graph, j_pairs, meta, fcidump, args.gscales, args.jscale, args.ordering, args.layers)
    results, arrays = [], {}
    started_all = time.perf_counter()
    for index, spec in enumerate(candidates):
        started = time.perf_counter()
        sample = sample_with_cudaq_direct_tensornet(spec, shots=args.shots, seed=20260817 + index)
        arrays[spec.candidate_id] = sample
        row = analyze(spec, sample, h1e, eri, ecore, rows[256:])
        row["wall_time_s"] = time.perf_counter() - started
        results.append(row)
    output.parent.mkdir(parents=True, exist_ok=True)
    npz_path = output.with_suffix(".npz")
    np.savez_compressed(npz_path, **{key: value.astype(np.uint8) for key, value in arrays.items()})
    payload = {"schema_version": 1, "status": "LOCAL_ZERO_HQC_NATURAL_TARGET_GRAPH_SCREEN", "system": "2fe_2s_30e_20o", "basis": "public Davidson natural-orbital representation", "fcidump_source": str(fcidump.relative_to(ROOT)), "fcidump_sha256": sha256(fcidump), "support_source": str(support.relative_to(ROOT)), "support_sha256": sha256(support), "split": {"training_rows": 256, "heldout_rows": 256, "split_policy": "published row order; first half graph construction, second half validation"}, "graph_metadata": meta, "shots_per_candidate": args.shots, "backend": "cudaq_tensornet_direct", "proposal_policy": "measured samples only; public support is not appended to ranking or recovery", "command": " ".join(sys.argv), "source_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(), "environment": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__}, "new_emulator_hqc": 0, "new_physical_hqc": 0, "provider_calls": 0, "sample_archive": str(npz_path.relative_to(ROOT)), "results": results, "wall_time_s": time.perf_counter() - started_all}
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": payload["status"], "summary": [{"candidate": row["candidate"]["candidate_id"], "unique": row["unique_valid_determinants"], "mixed": row["mixed_spin_valid_shots"], "heldout_hits": row["heldout_support_hits"], "heldout_weight": row["heldout_support_weight_fraction"], "K100": row["fixed_budget_variational"].get("100"), "K500": row["fixed_budget_variational"].get("500")} for row in results], "output": str(output.relative_to(ROOT))}, indent=2))


if __name__ == "__main__":
    raise SystemExit(main())
