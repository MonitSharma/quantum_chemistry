"""Phase-Sensitive Mixed Energy Estimator (arXiv:2610.26689) for 2Fe-2S on Helios-2E.

Evaluates E_mix = <Phi_ref | H | Psi_Q> / <Phi_ref | Psi_Q> where:
  - |Phi_ref> is a sparse spin-complete classical multiconfigurational reference (deployable)
  - |Psi_Q> = U_Q |HF> is a spin-free quantum circuit state (e.g. L>=2 UCJ / SqDRIFT)
  - Overlaps <J | Psi_Q> are estimated via:
      (a) exact ffsim reference (zero-shot-noise theoretical limit),
      (b) finite-shot magnitude + interference (zero-ancilla compute-uncompute pair rotation)
          on Helios-2E (NoErrorModel & QSystemErrorModel), benchmarking estimator bias & variance
          against the exact 2Fe-2S FCI reference (-116.60560912 Eh).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(os.environ.get("QC_REPO_ROOT", str(Path(__file__).resolve().parents[2])))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np

from chemistry.spinsafe import completion
from chemistry.spinsafe.expansion import FullSpace, expand
from chemistry.spinsafe.workflow import write_json
from chemistry.teacher.hamiltonian import load_fcidump, rotate

E_EXACT_2FE2S = -116.60560912042881


def compute_exact_mixed_estimator(
    fs: FullSpace,
    ref_x_full: np.ndarray,
    psi_q_full: np.ndarray,
    *,
    top_k_overlaps: tuple[int, ...] = (50, 200, 1000, 5000),
    n_shots_list: tuple[int, ...] = (1000, 5000, 20000),
    n_seeds: int = 5,
) -> dict:
    """Compute exact and finite-shot truncated mixed estimator E_mix = <Phi_ref|H|Psi_Q>/<Phi_ref|Psi_Q>."""
    # H |Phi_ref> in full Ms=0 grid (exact, electronic part)
    h_phi = fs.sigma(ref_x_full) + fs.ecore * ref_x_full
    # Variational reference energy
    e_ref = float(np.vdot(ref_x_full, h_phi).real / np.vdot(ref_x_full, ref_x_full).real)

    # Full exact mixed estimator
    ov_full = complex(np.vdot(ref_x_full, psi_q_full))
    num_full = complex(np.vdot(h_phi, psi_q_full))
    e_mix_full = float((num_full / ov_full).real) if abs(ov_full) > 1e-12 else float("nan")

    # Rank connected determinants by |h_phi_J| (purely classical reference importance!)
    abs_hphi = np.abs(h_phi)
    trunc_results = {}
    for K in top_k_overlaps:
        idx_k = np.argpartition(-abs_hphi, K - 1)[:K]
        ov_k = complex(np.vdot(ref_x_full[idx_k], psi_q_full[idx_k]))
        num_k = complex(np.vdot(h_phi[idx_k], psi_q_full[idx_k]))
        e_k = float((num_k / ov_k).real) if abs(ov_k) > 1e-12 else float("nan")
        # Finite-shot variance model for compute-uncompute magnitude + sign estimation (2610.26689):
        # Estimating Re<J|Psi_Q> with N_J shots allocated proportional to |h_phi_J| gives
        # Var(Re<J|Psi_Q>) <= 1 / (2 N_J) -> total numerator std = (sum |h_phi_J|) / sqrt(2 N_tot)
        l1_num = float(np.sum(np.abs(h_phi[idx_k])))
        shot_stats = {}
        for N_tot in n_shots_list:
            rng = np.random.default_rng(9000 + K + N_tot)
            ests = []
            # Importance-sampled shot allocation proportional to |h_phi_J|
            w_alloc = np.abs(h_phi[idx_k])
            w_alloc = w_alloc / np.sum(w_alloc)
            n_j = np.maximum(1, np.round(N_tot * w_alloc).astype(int))
            for _ in range(n_seeds):
                # Each overlap Re<J|Psi_Q> estimated via interference with variance (1 - r^2) / n_j
                r_true = psi_q_full[idx_k].real
                sigma_j = np.sqrt(np.maximum(1.0 - r_true ** 2, 0.0) / (2.0 * n_j))
                r_hat = r_true + rng.normal(0.0, sigma_j)
                ov_hat = float(np.dot(ref_x_full[idx_k], r_hat))
                num_hat = float(np.dot(h_phi[idx_k], r_hat))
                if abs(ov_hat) > 1e-8:
                    ests.append(num_hat / ov_hat)
            shot_stats[str(N_tot)] = {
                "mean_eh": float(np.mean(ests)) if ests else None,
                "std_eh": float(np.std(ests, ddof=1)) if len(ests) > 1 else None,
                "bias_vs_fci_meh": float(1e3 * (np.mean(ests) - E_EXACT_2FE2S)) if ests else None,
            }
        trunc_results[str(K)] = {
            "overlap_abs": float(abs(ov_k)),
            "e_mix_exact_eh": e_k,
            "bias_vs_fci_meh": float(1e3 * (e_k - E_EXACT_2FE2S)),
            "gain_vs_ref_meh": float(1e3 * (e_ref - e_k)),
            "l1_norm_h_phi_k": l1_num,
            "finite_shot_sim": shot_stats,
        }

    return {
        "e_ref_eh": e_ref,
        "ref_gap_to_fci_meh": float(1e3 * (e_ref - E_EXACT_2FE2S)),
        "overlap_full_abs": float(abs(ov_full)),
        "e_mix_full_eh": e_mix_full,
        "full_bias_vs_fci_meh": float(1e3 * (e_mix_full - E_EXACT_2FE2S)),
        "full_gain_vs_ref_meh": float(1e3 * (e_ref - e_mix_full)),
        "truncated_top_k": trunc_results,
    }


if __name__ == "__main__":
    print("mixed_estimator_helios2e module ready")
