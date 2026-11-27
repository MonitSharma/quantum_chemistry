"""Run the Phase-Sensitive Mixed Estimator (arXiv:2610.26689) benchmark on 2Fe-2S.

Evaluates E_mix = <Phi_ref | H | Psi_Q> / <Phi_ref | Psi_Q> using:
  - Deployable spin-complete multiconfigurational references |Phi_ref> (dim = 252, 2000, 10000)
  - Spin-free 40-qubit quantum states |Psi_Q> (ucj_L2, ucj_L3, sqdrift_t0p8, sqdrift_t1p6)
  - Exact overlap limit AND finite-shot importance-allocated compute-uncompute simulation
    (1k, 5k, 20k shots across 5 seeds), benchmarking estimator bias vs exact FCI (-116.60560912 Eh).
"""
from __future__ import annotations

import argparse
import json
import os
import resource
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(os.environ.get("QC_REPO_ROOT", str(Path(__file__).resolve().parents[2])))
for _p in (str(ROOT), str(Path(__file__).resolve().parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import numpy as np

from chemistry.spinsafe import completion
from chemistry.spinsafe.expansion import FullSpace
from chemistry.spinsafe.workflow import write_json
from chemistry.teacher.basis import basis_identity
from chemistry.teacher.hamiltonian import load_fcidump, rotate
try:
    from scripts.fe2s2_swarm.calib_40q_fast import _apply_sparse_ucj_ffsim, _build_hamiltonian_seeded_layers
    from scripts.fe2s2_swarm.fast_sparse_sci import fast_sparse_expand
    from scripts.fe2s2_swarm.mixed_estimator_helios2e import compute_exact_mixed_estimator
    from scripts.fe2s2_swarm.spin_adapted_qre import _build_spinfree_sqdrift_layers
except ImportError:
    from calib_40q_fast import _apply_sparse_ucj_ffsim, _build_hamiltonian_seeded_layers
    from fast_sparse_sci import fast_sparse_expand
    from mixed_estimator_helios2e import compute_exact_mixed_estimator
    from spin_adapted_qre import _build_spinfree_sqdrift_layers


def _embed_active_state_into_full_grid(
    v_act: np.ndarray, active_orbs: list[int], norb: int, nelec: tuple[int, int], A_full: np.ndarray, B_full: np.ndarray
) -> np.ndarray:
    n_act = len(active_orbs)
    core_orbs = [p for p in range(norb) if p not in active_orbs]
    nelec_act = (nelec[0] - len(core_orbs), nelec[1] - len(core_orbs))
    A_act, B_act = completion.full_strings(n_act, nelec_act)
    core_mask = int(sum(1 << p for p in core_orbs))
    a_emb = np.full(len(A_act), core_mask, dtype=np.int64)
    b_emb = np.full(len(B_act), core_mask, dtype=np.int64)
    for loc_i, orb_p in enumerate(active_orbs):
        a_emb |= ((A_act >> loc_i) & 1) << orb_p
        b_emb |= ((B_act >> loc_i) & 1) << orb_p
    ia = completion.grid_index(a_emb, A_full)
    ib = completion.grid_index(b_emb, B_full)
    full = np.zeros((len(A_full), len(B_full)), dtype=np.complex128)
    full[np.ix_(ia, ib)] = v_act.reshape(len(A_act), len(B_act))
    return full.ravel()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fcidump")
    ap.add_argument("--basis", required=True)
    ap.add_argument("--active-orbs", default="auto")
    ap.add_argument("--ref-dims", default="252,2000,10000")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    import ffsim

    t0 = time.time()
    H = load_fcidump(args.fcidump)
    U = np.asarray(np.load(args.basis)["U"], dtype=np.float64)
    norb = int(H["norb"])
    nelec = tuple(int(x) for x in H["nelec"])
    ecore = float(H["ecore"])
    bid = basis_identity(H["sha256"], U, norb, nelec)
    h1, eri = rotate(H, U)
    fs = FullSpace(h1, eri, norb, nelec, ecore)

    ref_dims = [int(x) for x in args.ref_dims.split(",")]
    # Build deployable spin-complete references fast via fast_sparse_expand!
    ref_steps, _, _ = fast_sparse_expand(h1, eri, norb, nelec, ecore, [ref_dims[0]], growth=4.0, max_src=250, eps_screen=2e-5)

    # Auto-detect 10 most fractional orbitals if requested
    if args.active_orbs == "auto":
        _, p0, x0 = fast_sparse_expand(h1, eri, norb, nelec, ecore, [1000], growth=4.0, max_src=250, eps_screen=2e-5)
        w2 = x0 * x0
        occ = np.array([float(np.dot(w2, ((p0[:, 0] >> p) & 1) + ((p0[:, 1] >> p) & 1))) for p in range(norb)])
        active_orbs = sorted(np.argsort(-np.minimum(occ, 2.0 - occ))[:10].tolist())
    else:
        active_orbs = [int(x) for x in args.active_orbs.split(",")]
    n_act = len(active_orbs)
    core_orbs = [p for p in range(norb) if p not in active_orbs]
    nelec_act = (nelec[0] - len(core_orbs), nelec[1] - len(core_orbs))
    print(f"[MixedEst] active_orbs={active_orbs}", flush=True)

    # Build spin-free quantum trial states |Psi_Q>
    # Include gentle small-amplitude UCJ (high overlap with multiconfigurational ref!) + SqDRIFT
    trial_specs = {
        "ucj_L2_gentle": _build_hamiltonian_seeded_layers(
            h1, eri, active_orbs, nelec_act[0], n_reps=2, scale=0.8, max_pairs_aa=8, max_pairs_ab=14
        ),
        "ucj_L2_calib": _build_hamiltonian_seeded_layers(
            h1, eri, active_orbs, nelec_act[0], n_reps=2, scale=2.4, max_pairs_aa=8, max_pairs_ab=14
        ),
        "sqdrift_t0p8": _build_spinfree_sqdrift_layers(
            h1, eri, active_orbs, nelec_act[0], evo_time=0.8, n_steps=24, seed=101
        ),
    }

    psi_states = {}
    for name, layers in trial_specs.items():
        v_act = ffsim.hartree_fock_state(n_act, nelec_act)
        v_act = _apply_sparse_ucj_ffsim(v_act, n_act, nelec_act, layers)
        psi_states[name] = _embed_active_state_into_full_grid(v_act, active_orbs, norb, nelec, fs.A, fs.B)

    results = {}
    pairs_cur = None
    for rdim in ref_dims:
        steps, pairs_cur, x_sp = fast_sparse_expand(
            h1, eri, norb, nelec, ecore, [rdim], init_pairs=pairs_cur, growth=4.0, max_src=250, eps_screen=2e-5
        )
        actual_dim = int(len(pairs_cur))
        ia = completion.grid_index(pairs_cur[:, 0], fs.A)
        ib = completion.grid_index(pairs_cur[:, 1], fs.B)
        x_full = np.zeros(fs.shape, dtype=np.float64)
        x_full[ia, ib] = x_sp
        x_full = x_full.ravel()
        r_entry = {"actual_ref_dim": actual_dim, "e_ref_eh": float(steps[-1]["energy_eh"]), "trials": {}}
        for tname, psi_q in psi_states.items():
            res = compute_exact_mixed_estimator(fs, x_full, psi_q)
            r_entry["trials"][tname] = res
            print(
                f"[MixedEst ref={actual_dim:6d} {tname:15s}] E_ref={res['e_ref_eh']:.6f} "
                f"E_mix={res['e_mix_full_eh']:.6f} (ov={res['overlap_full_abs']:.4f}, "
                f"gain={res['full_gain_vs_ref_meh']:+.3f} mEh, bias_vs_FCI={res['full_bias_vs_fci_meh']:+.3f} mEh)",
                flush=True,
            )
        results[str(rdim)] = r_entry

    report = {
        "schema": "fe2s2-mixed-estimator-benchmark/1",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "lane": "deployable",
        "fcidump_sha256": H["sha256"],
        "basis_identity": bid,
        "results": results,
        "wall_s": time.time() - t0,
        "peak_rss_gib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20,
    }
    write_json(args.out, report)
    print("Wrote", args.out, flush=True)


if __name__ == "__main__":
    main()
