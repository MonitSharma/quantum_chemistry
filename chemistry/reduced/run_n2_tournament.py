"""Local multi-seed N2 sampler tournament.

The input systems are exact reduced Hamiltonians saved by run_n2_analysis.py.
No molecule is regenerated and no candidate name is an alias.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

WORKSPACE_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(WORKSPACE_DIR / "chemistry" / "sqd"))
sys.path.insert(0, str(WORKSPACE_DIR / "chemistry" / "reduced"))

from lucj import build_lucj, screen_pairs, spanning_pairs
from lucj_to_guppy import lucj_qiskit_circuit
from run_reduced import inject_bitflip, postselect_energy, sample
from sqd_recovery import score_recovery


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Multi-seed N2 ansatz tournament")
    parser.add_argument(
        "--analysis-dir",
        type=Path,
        required=True,
        help="Directory containing n2_12q.npz, n2_16q.npz, ...",
    )
    parser.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3, 4, 5])
    parser.add_argument("--shots", type=int, nargs="+", default=[500, 2000])
    parser.add_argument(
        "--variants",
        nargs="+",
        default=["S", "D1", "D2", "Truncated-LUCJ", "Spanning-Ansatz"],
    )
    parser.add_argument("--noise", type=float, default=0.03)
    parser.add_argument("--n-reps", type=int, default=2)
    parser.add_argument(
        "--truncated-frac",
        type=float,
        default=0.15,
        help="Strongest pair fraction retained by Truncated-LUCJ",
    )
    parser.add_argument(
        "--sizes",
        nargs="+",
        help="Optional labels to run, for example 12q 16q",
    )
    parser.add_argument("--out-dir", type=Path)
    return parser.parse_args()


def load_system(path: Path) -> dict:
    with np.load(path, allow_pickle=False) as archive:
        required = {
            "h1e",
            "eri",
            "t1",
            "t2",
            "ecore",
            "norb",
            "nelec",
            "e_fci",
            "e_hf",
        }
        missing = sorted(required.difference(archive.files))
        if missing:
            raise RuntimeError(f"{path} is missing arrays: {missing}")
        system = {key: archive[key] for key in required}
    system["norb"] = int(system["norb"])
    system["nelec"] = tuple(map(int, np.asarray(system["nelec"]).tolist()))
    for key in ("ecore", "e_fci", "e_hf"):
        system[key] = float(system[key])
    if system["h1e"].shape != (system["norb"], system["norb"]):
        raise RuntimeError(f"Invalid one-electron tensor in {path}")
    return system


def candidate_operator(system: dict, variant: str, args: argparse.Namespace):
    t1, t2, norb = system["t1"], system["t2"], system["norb"]
    if variant in {"S", "D1", "D2"}:
        pairs = screen_pairs(t1, t2, norb, variant=variant)
        reps = args.n_reps
    elif variant == "Truncated-LUCJ":
        if not 0.0 < args.truncated_frac <= 1.0:
            raise ValueError("--truncated-frac must be in (0, 1]")
        pairs = screen_pairs(
            t1,
            t2,
            norb,
            variant="D1",
            frac=args.truncated_frac,
        )
        reps = 1
    elif variant == "Spanning-Ansatz":
        pairs = spanning_pairs(t1, t2, norb)
        reps = 1
    else:
        raise ValueError(f"Unknown ansatz variant: {variant}")
    operator, pairs = build_lucj(
        t1,
        t2,
        norb,
        n_reps=reps,
        interaction_pairs=pairs,
    )
    return operator, pairs, reps


def evaluate_candidate(
    system: dict,
    label: str,
    variant: str,
    shots: int,
    noise: float,
    seed: int,
    args: argparse.Namespace,
) -> dict:
    operator, pairs, reps = candidate_operator(system, variant, args)
    circuit = lucj_qiskit_circuit(operator, system["norb"], system["nelec"])
    two_qubit_gates = sum(
        1
        for instruction in circuit.data
        if instruction.operation.num_qubits == 2
    )
    raw = sample(circuit, n_shots=shots, seed=seed)
    noisy = inject_bitflip(raw, noise, seed=seed)
    e_post, valid_post = postselect_energy(noisy, system)
    e_score, _, subspace_size = score_recovery(
        noisy,
        system["h1e"],
        system["eri"],
        system["norb"],
        system["nelec"],
        ecore=system["ecore"],
        seed=seed,
    )
    post_error = (e_post - system["e_fci"]) * 1000.0
    score_error = (e_score - system["e_fci"]) * 1000.0
    return {
        "size": label,
        "variant": variant,
        "seed": seed,
        "shots": shots,
        "noise": noise,
        "n_reps": reps,
        "same_spin_pairs": len(pairs[0]),
        "opposite_spin_pairs": len(pairs[1]),
        "two_qubit_gates": two_qubit_gates,
        "valid_post_pct": valid_post,
        "subspace_size": int(subspace_size),
        "err_post_mHa": post_error,
        "err_score_mHa": score_error,
        "e_sqd": min(e_post, e_score),
        "best_err_mHa": min(post_error, score_error),
    }


def rank_results(rows: list[dict]) -> list[dict]:
    groups = defaultdict(list)
    for row in rows:
        groups[(row["size"], row["variant"], row["shots"])].append(row)
    ranking = []
    for (size, variant, shots), members in groups.items():
        errors = np.asarray([row["best_err_mHa"] for row in members], dtype=float)
        ranking.append(
            {
                "size": size,
                "variant": variant,
                "shots": shots,
                "seeds": len(members),
                "mean_err_mHa": float(np.mean(errors)),
                "std_err_mHa": float(np.std(errors)),
                "worst_err_mHa": float(np.max(errors)),
                "mean_two_qubit_gates": float(
                    np.mean([row["two_qubit_gates"] for row in members])
                ),
            }
        )
    return sorted(
        ranking,
        key=lambda row: (
            row["mean_err_mHa"],
            row["worst_err_mHa"],
            row["mean_two_qubit_gates"],
        ),
    )


def main() -> None:
    args = parse_args()
    analysis_dir = args.analysis_dir.expanduser().resolve()
    files = sorted(analysis_dir.glob("n2_*q.npz"))
    if args.sizes:
        wanted = set(args.sizes)
        files = [path for path in files if path.stem.removeprefix("n2_") in wanted]
    if not files:
        raise FileNotFoundError(f"No requested n2_*q.npz systems found in {analysis_dir}")
    systems = {
        path.stem.removeprefix("n2_"): load_system(path)
        for path in files
    }
    out_dir = (
        args.out_dir.expanduser().resolve()
        if args.out_dir
        else analysis_dir / "tournament_results"
    )
    out_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    for label, system in systems.items():
        print(
            f"{label}: CAS({sum(system['nelec'])}e,{system['norb']}o), "
            f"FCI={system['e_fci']:.9f} Ha"
        )
        for variant in args.variants:
            for shots in args.shots:
                for seed in args.seeds:
                    row = evaluate_candidate(
                        system,
                        label,
                        variant,
                        shots,
                        args.noise,
                        seed,
                        args,
                    )
                    rows.append(row)
                    print(
                        f"  {variant:<18} shots={shots:>6} seed={seed:>4} "
                        f"error={row['best_err_mHa']:>9.3f} mHa"
                    )

    ranking = rank_results(rows)
    winner = ranking[0]
    payload = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "selection_rule": (
            "Lowest mean best-of-postselection/S-CORE error across seeds; "
            "worst-seed error and two-qubit gates break ties."
        ),
        "winner": winner,
        "ranking": ranking,
        "all_evaluations": rows,
    }
    with (out_dir / "TOURNAMENT_RESULTS.json").open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)

    lines = [
        "# N2 multi-seed ansatz tournament",
        "",
        f"Generated UTC: {payload['generated_utc']}",
        "",
        "## Winner",
        "",
        f"- Architecture: `{winner['variant']}`",
        f"- Active space: `{winner['size']}`",
        f"- Shots: `{winner['shots']}`",
        f"- Mean error: `{winner['mean_err_mHa']:.3f} mHa`",
        f"- Seed standard deviation: `{winner['std_err_mHa']:.3f} mHa`",
        f"- Worst-seed error: `{winner['worst_err_mHa']:.3f} mHa`",
        "",
        "The winner is selected from local simulation only. Helios compilation, "
        "costing, emulator submission, and hardware authorization are separate gates.",
        "",
    ]
    (out_dir / "TOURNAMENT_SUMMARY.md").write_text(
        "\n".join(lines),
        encoding="utf-8",
    )
    print(f"Tournament report: {out_dir / 'TOURNAMENT_SUMMARY.md'}")


if __name__ == "__main__":
    main()
