"""Harvest the 6-7 October 2026 server campaigns into the canonical project state.

Reads the copied records in results/server_campaigns_20261006 and updates
results/project_state/CANONICAL_STATUS.json:

* N2: each geometry's ``our_best_variational`` becomes the polished, fresh-process-replayed
  D2h + natural-orbital DMRG state, provided the run's Hamiltonian-equivalence check passed
  against the ledger's live FCIDUMP hash and the replay matched within 1e-8 Eh. The record it
  replaces is appended to ``historical_project_results`` (nothing is deleted).
* N2 headline (``our_best_exploratory``) follows the 3.00 A geometry, as before.
* 4Fe-4S: ``our_best_exploratory`` becomes the replayed P1 lane A state (gate G1).

Labels follow the existing convention: VALIDATED = retained-state evaluation with a matching
independent replay; not a converged or certified ground-state energy.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAMPAIGNS = ROOT / "results/server_campaigns_20261006"
N2_RUNS = CAMPAIGNS / "n2_d2h_no_campaign_20261006T034945Z"
N2_REFINED = CAMPAIGNS / "n2_refined_no_20261006T104146Z"
FE4S4_P1 = CAMPAIGNS / "fe4s4_p1_dmrg_20261006T104151Z"
REPLAY_TOL = 1e-8


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def n2_record(run: Path, ledger_hash: str, refined: bool) -> dict:
    progress = json.loads((run / "progress.json").read_text(encoding="utf-8"))
    replay = json.loads((run / "replay.json").read_text(encoding="utf-8"))
    equivalence = progress["stages"]["equivalence"]
    live = equivalence.get("live", {})
    if not (equivalence["qat"].get("pass") and live.get("pass") and live.get("sha256") == ledger_hash):
        raise SystemExit(f"{run}: Hamiltonian equivalence against the ledger hash not established")
    if abs(replay["delta_eh"]) > REPLAY_TOL:
        raise SystemExit(f"{run}: replay mismatch {replay['delta_eh']}")
    ladder = [s for s in progress["ladder"] if s.get("discarded_weights")]
    top = ladder[-1]
    prev = ladder[-2] if len(ladder) > 1 else None
    method = ("DMRG SU(2) D2h, natural orbitals refined from a finished M4000 state; one-site polish; "
              "independent replay") if refined else ("DMRG SU(2) D2h, natural orbitals from canonical M500; "
                                                     "one-site polish; independent replay")
    return {
        "energy_eh": replay["replay_energy"],
        "method": method,
        "bond_dimension": int(replay["source_M"]),
        "discarded_weight": float(top["discarded_weights"][-1]),
        "last_step_energy_change_eh": None if prev is None else float(top["energy"] - prev["energy"]),
        "last_step": None if prev is None else f"M{prev['M']}->M{top['M']}",
        "optimization_converged": False,
        "representation_converged": False,
        "certified": False,
        "scientific_label": "VALIDATED",
        "result_path": rel(run / "progress.json"),
        "mps_available": True,
        "mps_location": "server:" + str(progress.get("host", "LHC-104-070")) + " " +
                        "/home/hclau/quantum_chemistry_main/results/" + run.parent.name + "/" + run.name + "/scratch",
        "resource_record": rel(run / "progress.json"),
        "peak_rss_gib": progress.get("peak_rss_gib"),
        "independent_replay_energy_eh": replay["replay_energy"],
        "replay_energy_match": True,
        "replay_delta_eh": replay["delta_eh"],
        "replay_report": rel(run / "replay.json"),
        "hamiltonian_equivalence": {
            "tracker_fcidump_sha256": equivalence["qat"]["sha256"],
            "live_fcidump_sha256": live["sha256"],
            "max_eigenvalue_deviation_eh": max(equivalence["qat"]["d_eri_eigen"], live["d_eri_eigen"],
                                               equivalence["qat"]["d_h1_eigen"], live["d_h1_eigen"]),
        },
        "note": "VALIDATED describes retained-state evaluation with a matching fresh-process replay. "
                "Energies still fell between the last two bond dimensions; not a converged limit.",
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--state", type=Path, default=ROOT / "results/project_state/CANONICAL_STATUS.json")
    args = ap.parse_args()
    state = json.loads(args.state.read_text(encoding="utf-8"))
    n2 = state["systems"]["n2"]
    for geometry, record in n2["geometries"].items():
        tag = geometry.replace("A", "").replace(".", "-")
        run = (N2_REFINED / f"R{tag}") if tag == "1-50" else (N2_RUNS / f"R{tag}")
        new = n2_record(run, n2["fcidump"]["instances"][geometry], refined=(tag == "1-50"))
        old = record.get("our_best_variational")
        if old and old.get("result_path") != new["result_path"]:
            old = dict(old, superseded_by="results/server_campaigns_20261006", superseded_on="2026-10-07")
            record.setdefault("historical_project_results", []).append(old)
        if tag == "1-50":
            first = n2_record(N2_RUNS / "R1-50", n2["fcidump"]["instances"][geometry], refined=False)
            first.update(scientific_label="SUPERSEDED", superseded_by=new["result_path"],
                         note="First D2h + NO attempt; ended 132.7 microHa above HCI. Superseded by the refined-NO rerun.")
            if all(h.get("result_path") != first["result_path"] for h in record.get("historical_project_results", [])):
                record.setdefault("historical_project_results", []).append(first)
        record["our_best_variational"] = new

    head = n2["geometries"]["3.00A"]["our_best_variational"]
    n2["our_best_exploratory"] = {
        "energy_eh": head["energy_eh"],
        "method": "DMRG M4000 at 3.00A, D2h natural orbitals; one-site polish; independent replay",
        "scientific_label": "VALIDATED",
        "variational": True,
        "converged": False,
        "residual": None,
        "wavefunction_or_vector": True,
        "evidence": "results/server_campaigns_20261006/README.md",
    }
    n2["current_state"] = "d2h_no_curve_replayed_all_nine_below_hci"
    n2["current_blocker"] = ("All nine geometries are 0.6-15.9 microHa below QAT HCI as replayed finite-M states, "
                             "but energies still fell 5-21 microHa from M3000 to M4000, so no geometry is a "
                             "converged limit.")
    n2["next_experiment"] = ("Decide a per-geometry convergence claim: extrapolate in discarded weight from the "
                             "recorded M2000-M4000 ladders and, where the target needs it, add one larger-M or "
                             "refined-orbital step. Submission to the tracker is a team decision.")
    n2["resources"]["hpc"]["summary"] = ("6 Oct 2026 D2h+NO campaign: two lanes, 18 threads each, about 1 h per "
                                         "geometry to M4000, peak RSS 90 GiB; 1.50A rerun to M5000 peak 87 GiB.")

    fe = state["systems"]["4fe4s"]
    lane = FE4S4_P1 / "lane_A"
    progress = json.loads((lane / "progress.json").read_text(encoding="utf-8"))
    replay = json.loads((lane / "replay.json").read_text(encoding="utf-8"))
    if abs(replay["delta_eh"]) > REPLAY_TOL:
        raise SystemExit("4Fe-4S P1 replay mismatch")
    fe.setdefault("historical_exploratory", []).append(dict(fe["our_best_exploratory"], superseded_on="2026-10-07"))
    fe["our_best_exploratory"] = {
        "energy_eh": replay["replay_energy"],
        "method": "SU(2) DMRG M2000, ER-localized orbitals (plan P1 lane A); one-site polish; independent replay",
        "scientific_label": "VALIDATED",
        "variational": True,
        "converged": False,
        "residual": None,
        "discarded_weight": progress["ladder"][-1]["discarded_weights"][-1],
        "wavefunction_or_vector": True,
        "fcidump_sha256_lf": progress["stages"]["hamiltonian"]["source_sha256"],
        "evidence": "results/server_campaigns_20261006/README.md",
    }
    fe["fcidump"]["line_ending_note"] = ("6ab501c8... is the CRLF form of the live LF file "
                                         "4ef1d5750ddd9896bb418c5cec7ce89df4fe6da92c8ff772d4c5e19d06cd0e53.")
    fe["current_state"] = "p1_dmrg_baseline_g1_passed"
    fe["current_blocker"] = ("The replayed M2000 state is 62.0 mHa below QAT TrimCI but 2.6-10.0 mHa above "
                             "published finite DMRG; M4000 would need about 640 GiB, beyond the 503 GiB server.")
    fe["next_experiment"] = ("P2: split-localized natural orbitals and a four-point M500-M3000 extrapolation "
                             "(running); P3: spin-basin check of the 10 mHa lane-B deficit (running).")
    fe["resources"]["hpc"]["summary"] = ("P1 lane A M2000: 6.7 h, 18 threads, peak RSS 160 GiB across two NUMA "
                                         "nodes; lane B stopped at M1000 by a 115 GiB gate.")
    state["last_reviewed"] = "2026-10-07"
    args.state.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("harvested N2 x9 and 4Fe-4S P1")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
