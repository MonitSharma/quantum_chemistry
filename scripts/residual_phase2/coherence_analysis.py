"""Compare coherent and incoherent residual numerators on a frozen core."""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np
from pyscf.tools import fcidump
from scipy.stats import spearmanr

from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.dynamic_sci import _diagonal, connected_determinants, joint_matrix_element
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-dir", required=True, type=Path)
    ap.add_argument("--core-json", required=True, type=Path)
    ap.add_argument("--core-k", required=True, type=int)
    ap.add_argument("--output", required=True, type=Path)
    args = ap.parse_args()
    start = time.perf_counter()
    source = args.source_dir.resolve()
    payload = json.loads(args.core_json.read_text())
    core_row = next(row for row in payload["cores"] if int(row["k"]) == args.core_k)
    core = [Determinant(int(d["alpha"]), int(d["beta"])) for d in core_row["determinants"]]
    core_set = set(core)
    inp = fcidump.read(str(source / "input.fcidump"), verbose=0)
    h1 = np.load(source / "final_h1.npy"); eri = np.load(source / "final_eri.npy"); ecore = float(inp.get("ECORE", 0.0)); norb = h1.shape[0]
    Hcc = build_hamiltonian_matrix(core, norb, h1, eri, ecore, nelec=(core[0].alpha.bit_count(), core[0].beta.bit_count()))
    core_energy = float(np.linalg.eigvalsh(Hcc)[0]); coeff = np.asarray(np.linalg.eigh(Hcc)[1][:, 0], dtype=float)
    index = {d: i for i, d in enumerate(core)}
    g = {}; m = {}; raw = 0
    for parent in core:
        for target in connected_determinants(parent, norb):
            raw += 1
            if target in core_set: continue
            h = joint_matrix_element(parent, target, norb, h1, eri, ecore)
            term = h * float(coeff[index[parent]])
            g[target] = g.get(target, 0.0) + term
            m[target] = m.get(target, 0.0) + term * term
    candidates = list(g)
    diagonals = np.asarray([_diagonal(d, norb, h1, eri, ecore) for d in candidates], dtype=float)
    C = np.asarray([g[d] * g[d] for d in candidates]); M = np.asarray([m[d] for d in candidates]); U = C / np.maximum(np.abs(core_energy - diagonals), 1e-8); I = C / np.maximum(M, 1e-30)
    def order(values): return np.argsort(-values, kind="stable")
    def overlap(a, b, n): return float(len(set(order(a)[:n]).intersection(set(order(b)[:n]))) / n)
    def rank_metrics(score): return {"spearman_vs_U": float(spearmanr(score, U).statistic), "top100_overlap_vs_U": overlap(score, U, min(100, len(score))), "top250_overlap_vs_U": overlap(score, U, min(250, len(score))), "top500_overlap_vs_U": overlap(score, U, min(500, len(score))), "top1000_overlap_vs_U": overlap(score, U, min(1000, len(score)))}
    selections = {}
    for name, score in (("C", C), ("M", M), ("U", U)):
        rows=[]
        for budget in (100, 250, 500, 1000):
            chosen = [candidates[int(i)] for i in order(score)[:min(budget, len(candidates))]]
            H = build_hamiltonian_matrix(core + chosen, norb, h1, eri, ecore, nelec=(core[0].alpha.bit_count(), core[0].beta.bit_count()))
            energy=float(np.linalg.eigvalsh(H)[0]); rows.append({"budget": budget, "selected": len(chosen), "energy_eh": energy, "gain_mha": (core_energy-energy)*1000})
        selections[name]=rows
    result={"status":"PASS","system_source":str(source),"fcidump_sha256":hashlib.sha256((source/"input.fcidump").read_bytes()).hexdigest(),"core_k":args.core_k,"core_energy_eh":core_energy,"coefficient_mass":core_row.get("coefficient_mass"),"raw_generated_excitations":raw,"unique_external_candidates":len(candidates),"coherent_rank_metrics":rank_metrics(C),"incoherent_rank_metrics":rank_metrics(M),"interference_factor":{"median":float(np.median(I)),"p90":float(np.quantile(I,.90)),"p99":float(np.quantile(I,.99)),"fraction_gt_1":float(np.mean(I>1)),"fraction_gt_10":float(np.mean(I>10)),"fraction_lt_0_1":float(np.mean(I<.1))},"energy_by_selection":selections,"coherence_hypothesis":"COHERENCE_HYPOTHESIS_SUPPORTED" if selections["C"][0]["gain_mha"] > selections["M"][0]["gain_mha"] * 1.05 else "COHERENCE_NOT_PRIMARY_BOTTLENECK","wall_seconds":time.perf_counter()-start}
    args.output.parent.mkdir(parents=True,exist_ok=True); args.output.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n"); print(json.dumps(result,indent=2,sort_keys=True)); return 0


if __name__ == "__main__": raise SystemExit(main())
