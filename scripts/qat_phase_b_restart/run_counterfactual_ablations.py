"""Run the small, local-only counterfactual set for the SCI restart."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.determinants import Determinant
from scripts.qat_phase_b_restart.run_sci_campaign import HAM, OUT, NELEC, NORB, Seed, solve_seed


def main() -> int:
    with np.load(HAM / "tracker_2fe2s_30e_20o_rhf.npz", allow_pickle=False) as data:
        h1e = np.asarray(data["h1e"], dtype=float)
        eri = np.asarray(data["eri"], dtype=float)
        ecore = float(data["ecore"])
    hf = Determinant((1 << 15) - 1, (1 << 15) - 1)
    seed = Seed("ablation_hf_only", "representative", (hf,), "HF-only counterfactual", 1, 1)
    trajectories, summary = solve_seed(seed, h1e, eri, ecore)
    output = {"schema_version": 1, "counterfactuals": [{"label": "HF-only", "status": "COMPLETED", "trajectories": trajectories, "summary": summary}, {"label": "random-replacement", "status": "REFERENCED", "reference": "results/qat_phase_b_restart_2fe2s/solver/solver_summary.json", "selection": "random_matched/replicate_01"}, {"label": "strongest-classical-replacement", "status": "REFERENCED", "reference": "results/qat_phase_b_restart_2fe2s/solver/solver_summary.json", "selection": "classical_asci/matched_to_H2_v2_25"}]}
    path = OUT / "ablations" / "counterfactual_ablations.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": "PASS", "path": str(path)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
