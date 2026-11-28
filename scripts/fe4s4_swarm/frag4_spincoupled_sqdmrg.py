"""Milestone 3b Part 2: 2-Body Quantum Spin-Correlator (<Sz_a Sz_b>) Guided Dimer-Separated SU(2) SqDMRG.

Tests the direct hypothesis surfaced by Milestone 3b Part 1 (board #154/#157):
- In Part 1, passing ONLY 1-body spin-summed occupations `occs` + mixed Fe/ligand Fiedler blocks
  allowed `M=1000` SU(2) SqDMRG to collapse into the low-entanglement antiferromagnetic-dimer excited
  singlet (`Fe1-Fe2 = -3.94`, `Fe3-Fe4 = -3.94`, `E = -327.220527 Eh`, `+10.3 mEh` above ground state).
- Here we use the 2-body inter-Fe spin correlators `<Sz_a Sz_b>` measured directly from 72-qubit
  Quantinuum `Helios-2E` (`frag4_chi64_noisy` QSystemErrorModel `74%` survival & `frag4_chi128_ideal` ->
  `12_34` pairing `+8.53 / +8.19`, vs `control_bit_shuffled` -> wrong `14_23` pairing) to construct the
  dimer-separated chain `[Fe_a(5), Fe_b(5) | bridging_S(16, Fiedler) | Fe_c(5), Fe_d(5)]` and run
  12-sweep `M=250` warmup -> `M=500` -> `M=1000` SU(2) SqDMRG + pre/post-polish audit + independent
  fresh-process `fe4s4_replay.py` + exact 2-RDM `fe4s4_spin_check.py`.

Zero oracle pairing selection; zero new HQC / zero real QPU submissions.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np

REPO = Path(os.environ.get("QCHEM_REPO_ROOT", "/home/hclau/quantum_chemistry_main"))
sys.path.insert(0, str(REPO / "scripts/server"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fe4s4_dmrg_worker import NORB, load_rotated  # noqa: E402
from frag4_sqdmrg import extract_fragment_seed, run_sqdmrg_from_seed  # noqa: E402


PAIRINGS = {
    "12_34": ((0, 1), (2, 3)),
    "13_24": ((0, 2), (1, 3)),
    "14_23": ((0, 3), (1, 2)),
}


def build_dimer_separated_order(
    pairing_key: str,
    loc_basis: Path,
    run_basis: Path,
    g2: np.ndarray,
) -> tuple[list[int], dict]:
    """Map the 36 run-basis orbitals into [Fe_a(5), Fe_b(5) | bridging_S(16, Fiedler) | Fe_c(5), Fe_d(5)]."""
    loc = np.load(loc_basis)
    u_loc = np.asarray(loc["u"], dtype=float)
    labels_loc = np.asarray(loc["site_labels"], dtype=int)
    u_run = np.asarray(np.load(run_basis)["u"], dtype=float)
    w = u_loc.T @ u_run
    orth_err = float(np.abs(w @ w.T - np.eye(NORB)).max())
    assert orth_err < 1e-10, f"basis overlap not orthogonal: {orth_err}"

    # Assign each run orbital to its dominant localized group (Fe0..Fe3 or ligand=-1)
    group_masks = [labels_loc == k for k in range(4)] + [labels_loc < 0]
    weights = np.array([(w[m, :] ** 2).sum(axis=0) for m in group_masks])  # (5, 36)
    dom_group = np.argmax(weights, axis=0)
    fe_orbs = [np.where(dom_group == k)[0].tolist() for k in range(4)]
    lig_orbs = np.where(dom_group == 4)[0].tolist()
    assert all(len(x) == 5 for x in fe_orbs) and len(lig_orbs) == 16, (
        f"Unexpected group counts: Fe={[len(x) for x in fe_orbs]}, lig={len(lig_orbs)}"
    )

    kmat = np.einsum("ijji->ij", g2)

    def fiedler_sub(orbs: list[int]) -> list[int]:
        if len(orbs) < 3:
            return list(orbs)
        wt = np.abs(kmat[np.ix_(orbs, orbs)])
        np.fill_diagonal(wt, 0.0)
        lap = np.diag(wt.sum(1)) - wt
        _, vecs = np.linalg.eigh(lap)
        return [int(orbs[i]) for i in np.argsort(vecs[:, 1])]

    (a, b), (c, d) = PAIRINGS[pairing_key]
    left_dimer = fiedler_sub(fe_orbs[a]) + fiedler_sub(fe_orbs[b])
    middle_lig = fiedler_sub(lig_orbs)
    right_dimer = fiedler_sub(fe_orbs[c]) + fiedler_sub(fe_orbs[d])
    order = left_dimer + middle_lig + right_dimer
    assert sorted(order) == list(range(NORB))
    meta = dict(
        pairing_key=pairing_key,
        left_dimer_fe=[a + 1, b + 1],
        right_dimer_fe=[c + 1, d + 1],
        min_group_weight=float(weights.max(axis=0).min()),
        orth_err=orth_err,
        order=order,
    )
    return order, meta


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples-dir", required=True, type=Path)
    ap.add_argument("--outdir", required=True, type=Path)
    ap.add_argument("--rot-fcidump", type=Path,
                    default=REPO / "results/fe4s4_ext_p2b_20261008T045424Z/p2b_split_no_12_34/fe4s4_localized.fcidump")
    ap.add_argument("--loc-basis", type=Path, default=REPO / "research/4fe4s/prerun/results/localized_basis.npz")
    ap.add_argument("--run-basis", type=Path, default=REPO / "results/fe4s4_p2_p3_20261007T025837Z/p2_split_no_basis.npz")
    ap.add_argument("--ladder", default="250:12,500:6,1000:6")
    ap.add_argument("--threads", type=int, default=12)
    ap.add_argument("--stack-gib", type=float, default=45.0)
    ap.add_argument("--device-tag", default="Helios-2E")
    ap.add_argument("--arms", default="frag4_chi64_noisy,control_bit_shuffled")
    args = ap.parse_args()

    args.outdir.mkdir(parents=True, exist_ok=True)
    h1, g2, _ = load_rotated(str(args.rot_fcidump))

    summary = {"protocol": "2body_sz_dimer_separated_sqdmrg", "ladder": args.ladder, "arms": {}}
    arm_keys = [s.strip() for s in args.arms.split(",") if s.strip()]
    for key in arm_keys:
        if key == "control_bit_shuffled":
            sp = args.samples_dir / f"samples_frag4_chi64_noisy_{args.device_tag}.npz"
            info = extract_fragment_seed(sp, h1, g2, shuffle=True, seed=2026)
        else:
            sp = args.samples_dir / f"samples_{key}_{args.device_tag}.npz"
            info = extract_fragment_seed(sp, h1, g2, shuffle=False)

        order, meta = build_dimer_separated_order(info["inferred_pairing"], args.loc_basis, args.run_basis, g2)
        print(
            f"[SpinCoupled {key}] inferred_pairing={info['inferred_pairing']} "
            f"pair_scores={info['pair_scores']} left={meta['left_dimer_fe']} right={meta['right_dimer_fe']}",
            flush=True,
        )
        res = run_sqdmrg_from_seed(
            args.outdir / key, args.rot_fcidump, args.loc_basis, args.run_basis,
            info, order, args.ladder, args.threads, args.stack_gib, init_seed=1,
            cached_contraction=False,
        )
        summary["arms"][key] = {
            "seed_diagnostics": {k: v for k, v in info.items() if k not in ("unique_alpha", "unique_beta")},
            "dimer_order_meta": meta,
            "sqdmrg": res,
        }
        (args.outdir / "spincoupled_sqdmrg_summary.json").write_text(
            json.dumps(summary, indent=2) + "\n", encoding="utf-8"
        )

    print("Wrote:", args.outdir / "spincoupled_sqdmrg_summary.json", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
