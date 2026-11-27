"""Run 56-qubit N2 Spin-Adapted QRE + 1-layer LUCJ baseline on Quantinuum Helios-2SC / Helios-2E.

STRICT EMULATOR-ONLY POLICY: Uses `Helios-2SC` and `Helios-2E` ONLY. ZERO real QPU submissions.

Modes:
  --syntax-only : Check all circuits on `Helios-2SC` (0 HQC) and record exact predicted costs.
  --chi-ladder  : Run 56q MPS `chi` convergence audit (`chi=32, 64, 128`, noiseless + noisy check)
                  on `2.00 A` Spin-Adapted QRE (Gate 8 compliance).
  --sample-anchors : Sample Spin-Adapted QRE + 1-layer LUCJ baseline across `1.10, 1.50, 2.00, 3.00 A`
                     on `Helios-2E` for VGSQD cross-geometry sample reuse (`2610.38701`).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from n2_helios_runner import run_on_helios  # noqa: E402
from n2_vgsqd_circuits import (  # noqa: E402
    build_n2_lucj_1layer_baseline,
    build_n2_spin_adapted_qre_circuit,
)


def build_circuits_from_spec(
    g_spec: dict,
    *,
    n_pair_doubles: int = 8,
    n_open_doubles: int = 3,
    n_lucj_pairs: int = 8,
):
    r0 = g_spec["round0_spec"]
    occ = r0["occ_orbs"]
    qre_circ = build_n2_spin_adapted_qre_circuit(
        occ_orbs=occ,
        pair_doubles=[tuple(x) for x in r0["pair_doubles"][:n_pair_doubles]],
        open_doubles=[tuple(x) for x in r0["open_doubles"][:n_open_doubles]],
        singles=[tuple(x) for x in r0.get("singles", [])],
    )
    lucj_circ = build_n2_lucj_1layer_baseline(
        occ_orbs=occ,
        givens_pairs=[tuple(x) for x in r0["lucj_givens_pairs"][:n_lucj_pairs]],
        zz_pairs=[tuple(x) for x in r0["lucj_zz_pairs"][:n_lucj_pairs]],
    )
    return qre_circ, lucj_circ


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--specs-json", default="results/n2_swarm/vgsqd_prep/n2_deployable_qre_specs.json")
    ap.add_argument("--out-dir", default="results/n2_swarm/helios_vgsqd")
    ap.add_argument("--geometries", default="1-10,1-50,2-00,3-00")
    ap.add_argument("--n-pair-doubles", type=int, default=8)
    ap.add_argument("--n-open-doubles", type=int, default=3)
    ap.add_argument("--n-lucj-pairs", type=int, default=8)
    ap.add_argument("--shots", type=int, default=200)
    ap.add_argument("--chi", type=int, default=64)
    ap.add_argument("--max-cost", type=int, default=300)
    ap.add_argument("--syntax-only", action="store_true")
    ap.add_argument("--chi-ladder", action="store_true")
    ap.add_argument("--sample-anchors", action="store_true")
    args = ap.parse_args()

    specs = json.loads(Path(args.specs_json).read_text(encoding="utf-8"))
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tags = [t.strip() for t in args.geometries.split(",") if t.strip()]

    summary = {"runs": []}

    if args.syntax_only:
        for tag in tags:
            R = float(tag.replace("-", "."))
            g_spec = specs["geometries"][f"{R:.2f}A"]
            qre_c, lucj_c = build_circuits_from_spec(
                g_spec,
                n_pair_doubles=args.n_pair_doubles,
                n_open_doubles=args.n_open_doubles,
                n_lucj_pairs=args.n_lucj_pairs,
            )
            for label, circ in ((f"n2_qre_r0_{tag}_sc", qre_c), (f"n2_lucj_r0_{tag}_sc", lucj_c)):
                r = run_on_helios(
                    circ,
                    name=label,
                    device_name="Helios-2SC",
                    chi=args.chi,
                    noisy_simulation=False,
                    n_shots=args.shots,
                    max_cost=args.max_cost,
                    out_dir=out_dir / "syntax",
                )
                print(
                    f"[SC {label}] status={r['status']} 2q={r['rebased_circuit']['n_2q_gates']} "
                    f"pred_hqc={r['job_cost_hqc']} wall={r['wall_s']}s",
                    flush=True,
                )
                summary["runs"].append(r)

    if args.chi_ladder:
        g_spec = specs["geometries"]["2.00A"]
        qre_c, _ = build_circuits_from_spec(
            g_spec,
            n_pair_doubles=args.n_pair_doubles,
            n_open_doubles=args.n_open_doubles,
            n_lucj_pairs=args.n_lucj_pairs,
        )
        chi_runs = [
            (32, False, "n2_2-00_qre_chi32_noiseless"),
            (64, False, "n2_2-00_qre_chi64_noiseless"),
            (128, False, "n2_2-00_qre_chi128_noiseless"),
            (64, True, "n2_2-00_qre_chi64_noisy"),
        ]
        for chi_val, noisy, label in chi_runs:
            r = run_on_helios(
                qre_c,
                name=label,
                device_name="Helios-2E",
                chi=chi_val,
                noisy_simulation=noisy,
                n_shots=args.shots,
                max_cost=args.max_cost,
                out_dir=out_dir / "chi_ladder",
            )
            print(
                f"[CHI {label}] status={r['status']} hqc={r['job_cost_hqc']} "
                f"stats={r['shot_stats']} wall={r['wall_s']}s",
                flush=True,
            )
            summary["runs"].append(r)

    if args.sample_anchors:
        for tag in tags:
            R = float(tag.replace("-", "."))
            g_spec = specs["geometries"][f"{R:.2f}A"]
            qre_c, lucj_c = build_circuits_from_spec(
                g_spec,
                n_pair_doubles=args.n_pair_doubles,
                n_open_doubles=args.n_open_doubles,
                n_lucj_pairs=args.n_lucj_pairs,
            )
            for label, circ in ((f"n2_qre_r0_{tag}", qre_c), (f"n2_lucj_r0_{tag}", lucj_c)):
                r = run_on_helios(
                    circ,
                    name=label,
                    device_name="Helios-2E",
                    chi=args.chi,
                    noisy_simulation=False,
                    n_shots=args.shots,
                    max_cost=args.max_cost,
                    out_dir=out_dir / "anchors",
                )
                print(
                    f"[ANCHOR {label}] status={r['status']} hqc={r['job_cost_hqc']} "
                    f"stats={r['shot_stats']} wall={r['wall_s']}s",
                    flush=True,
                )
                summary["runs"].append(r)

    (out_dir / "campaign_receipts_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
