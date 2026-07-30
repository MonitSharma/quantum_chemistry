"""Consolidate the 4Fe-4S classical evidence and emit a gated launch packet.

The builder is read-only with respect to raw inputs.  It does not contact Nexus,
cost HQC, or claim convergence.  Its output is a reproducible snapshot that
keeps full-system tracker/DMRG evidence separate from reduced-space proxy data.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(path: Path):
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def fcidump_header(path: Path):
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        text = "".join(next(handle) for _ in range(3))

    def value(field: str):
        match = re.search(rf"\b{field}\s*=\s*(-?\d+)", text, re.IGNORECASE)
        if match is None:
            raise ValueError(f"FCIDUMP missing {field}")
        return int(match.group(1))

    return {"norb": value("NORB"), "nelec": value("NELEC"), "ms2": value("MS2")}


def stage_rows(result: dict):
    rows = []
    for stage in result.get("forward_stages", []):
        rows.append(
            {
                "bond_dimension": stage["requested_bond_dimension"],
                "energy_ha": stage["energy"],
                "discarded_weight": stage.get("discarded_weight"),
                "sweeps": stage.get("n_sweeps_completed"),
                "converged": bool(stage.get("converged", False)),
                "phase": "forward",
            }
        )
    for stage in result.get("reverse_stages", []):
        rows.append(
            {
                "bond_dimension": stage["requested_bond_dimension"],
                "energy_ha": stage["energy"],
                "discarded_weight": stage.get("discarded_weight"),
                "sweeps": stage.get("n_sweeps_completed"),
                "converged": bool(stage.get("converged", False)),
                "phase": "reverse",
            }
        )
    return rows


def aggregate_candidate(candidate: dict):
    aggregate = {}
    for shots in sorted({row["shots"] for row in candidate["rows"]}):
        rows = [row for row in candidate["rows"] if row["shots"] == shots]

        def mean(field: str):
            return sum(float(row[field]) for row in rows) / len(rows)

        aggregate[str(shots)] = {
            "n_seeds": len(rows),
            "mean_valid_pct": mean("valid_pct"),
            "mean_observed_joint_determinants": mean("observed_joint_determinants"),
            "mean_recovered_determinants": mean("recovered_determinants"),
            "mean_score_error_mha": mean("score_error_mha"),
            "worst_score_error_mha": max(row["score_error_mha"] for row in rows),
        }
    return aggregate


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fcidump", required=True)
    parser.add_argument("--tracker-submissions", required=True)
    parser.add_argument(
        "--fresh-dmrg",
        default="results/production_fresh/4fe4s/4fe_4s_54e_36o/laptop_fiedler_seed1234/result.json",
    )
    parser.add_argument("--legacy-dmrg", default="results/4fe4s_dmrg_results.json")
    parser.add_argument(
        "--candidates",
        default="results/4fe4s_classical_first/candidate_results.json",
    )
    parser.add_argument("--costs", default="results/lucj_helios_cost.json")
    parser.add_argument(
        "--output", default="results/4fe4s_classical_first/launch_packet.json"
    )
    parser.add_argument(
        "--summary", default="results/4fe4s_classical_first/README.md"
    )
    args = parser.parse_args()

    paths = {
        name: Path(value).resolve()
        for name, value in {
            "fcidump": args.fcidump,
            "tracker_readme": str(Path(args.fcidump).resolve().parent / "README.md"),
            "tracker_submissions": args.tracker_submissions,
            "fresh_dmrg": args.fresh_dmrg,
            "legacy_dmrg": args.legacy_dmrg,
            "candidates": args.candidates,
            "costs": args.costs,
        }.items()
    }
    missing = [name for name, path in paths.items() if not path.is_file()]
    if missing:
        raise FileNotFoundError(f"missing required inputs: {missing}")

    identity = fcidump_header(paths["fcidump"])
    expected = {"norb": 36, "nelec": 54, "ms2": 0}
    if identity != expected:
        raise ValueError(f"FCIDUMP identity {identity} != {expected}")

    tracker = [
        row
        for row in read_json(paths["tracker_submissions"])
        if row.get("hamiltonian") == "4fe_4s_54e_36o"
    ]
    if not tracker:
        raise ValueError("tracker snapshot has no 4fe_4s_54e_36o rows")
    fresh = read_json(paths["fresh_dmrg"])
    legacy = read_json(paths["legacy_dmrg"])
    candidates = read_json(paths["candidates"])
    costs = read_json(paths["costs"])

    if fresh["fcidump_sha256"] != sha256(paths["fcidump"]):
        raise ValueError("fresh DMRG FCIDUMP hash does not match current FCIDUMP")
    if candidates["full_system"]["fcidump_sha256"] != sha256(paths["fcidump"]):
        raise ValueError("candidate FCIDUMP hash does not match current FCIDUMP")
    if candidates["hqc_spent"] != 0:
        raise ValueError("local candidate report unexpectedly records HQC spend")

    trimci = [row for row in tracker if row.get("method") == "TrimCI"]
    best_trimci = min(trimci, key=lambda row: row["energy"])
    tracker_sqd = next(row for row in tracker if row.get("name", "").startswith("SQD "))
    rhf = next(row for row in tracker if "RHF" in row.get("name", ""))
    cisd = next(row for row in tracker if "CISD" in row.get("name", ""))
    fresh_rows = stage_rows(fresh)
    best_fresh = min(fresh_rows, key=lambda row: row["energy_ha"])
    fresh_scratch = Path(str(fresh.get("scratch", "")))
    fresh_scratch_exists = fresh_scratch.is_dir()
    fresh_resumable = bool(
        fresh.get("status") in {"running", "partial"}
        and fresh.get("completed_bond_dimensions")
        and fresh_scratch_exists
    )
    fresh_effective_status = (
        str(fresh.get("status", "unknown"))
        if fresh_resumable
        else "historical_interrupted_not_resumable"
    )
    old_energies = {
        int(bond): float(energy) for bond, energy in legacy["energies"].items()
    }
    old_best = min(old_energies.items(), key=lambda item: item[1])

    evidence = [
        {
            "method": "RHF",
            "energy_ha": rhf["energy"],
            "source_kind": "tracker full 54e/36o",
            "converged": None,
        },
        {
            "method": "CISD",
            "energy_ha": cisd["energy"],
            "source_kind": "tracker full 54e/36o",
            "converged": None,
        },
        {
            "method": f"local DMRG legacy M={old_best[0]}",
            "energy_ha": old_best[1],
            "source_kind": "local claimed full 54e/36o; raw FCIDUMP hash absent",
            "provenance_verified": False,
            "converged": False,
        },
        {
            "method": f"local DMRG fresh M={best_fresh['bond_dimension']}",
            "energy_ha": best_fresh["energy_ha"],
            "source_kind": "local full 54e/36o",
            "provenance_verified": True,
            "converged": False,
        },
        {
            "method": "SQD tracker",
            "energy_ha": tracker_sqd["energy"],
            "source_kind": "external full 54e/36o",
            "converged": None,
        },
        {
            "method": best_trimci["name"],
            "energy_ha": best_trimci["energy"],
            "source_kind": "external full 54e/36o",
            "converged": None,
        },
    ]
    for row in evidence:
        row["delta_vs_best_trimci_mha"] = 1000.0 * (
            row["energy_ha"] - best_trimci["energy"]
        )

    candidate_summary = []
    for candidate in candidates["candidates"]:
        candidate_summary.append(
            {
                "label": candidate["label"],
                "full_two_qubit_gates_prefusion": candidate[
                    "full_two_qubit_gates_prefusion"
                ],
                "reduced_two_qubit_gates_prefusion": candidate[
                    "reduced_two_qubit_gates_prefusion"
                ],
                "reduced_proxy": aggregate_candidate(candidate),
            }
        )

    s_cost = costs["S-r1"]
    s_candidate = next(
        row for row in candidate_summary if row["label"] == "s-chain-r1"
    )
    if s_candidate["full_two_qubit_gates_prefusion"] != s_cost["n2q_prefusion"]:
        raise ValueError(
            "S-chain structural gate count does not match the existing SC-costed S-r1"
        )
    proposed_hardware = {
        "authorized": False,
        "candidate": "s-chain-r1",
        "scientific_purpose": "shot-limited full-system support pilot only; not an energy/convergence claim",
        "shots": candidates["helios_cost_projection"]["shots_at_1000_hqc"],
        "predicted_hqc_from_existing_sc_model": (
            s_cost["fixed_overhead_hqc"]
            + candidates["helios_cost_projection"]["shots_at_1000_hqc"]
            * s_cost["marginal_hqc_per_shot"]
        ),
        "hard_max_cost_hqc": 1000,
        "required_before_submission": [
            "explicit new user approval",
            "2Fe-2S 40q de-risk gate passes",
            "freeze molecule-specific parameters and HUGR hash",
            "fresh Helios-1SC cost of that exact HUGR",
            "predeclare spin-aware recovery and stop rules",
            "demonstrate projected full-system support is scientifically useful",
        ],
    }

    packet = {
        "schema_version": 1,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "hqc_spent_by_builder": 0,
        "identity": {
            "instance": "4fe_4s_54e_36o",
            **identity,
            "n_qubits_without_ancillas": 72,
            "target_total_spin_s": 0,
            "fcidump_sha256": sha256(paths["fcidump"]),
            "basis_provenance": "localized Fe 3d and S 3p active orbitals from BP86/TZP-DKH with sf-X2C, per tracker Hamiltonian README",
        },
        "input_artifacts": {
            name: {"path": str(path), "sha256": sha256(path)}
            for name, path in paths.items()
        },
        "full_system_classical_evidence": evidence,
        "dmrg_assessment": {
            "fresh_status": fresh_effective_status,
            "fresh_raw_status": fresh.get("status"),
            "fresh_scratch": str(fresh_scratch),
            "fresh_scratch_exists": fresh_scratch_exists,
            "fresh_resumable": fresh_resumable,
            "fresh_converged": bool(fresh["converged"]),
            "fresh_completed_bond_dimensions": fresh["completed_bond_dimensions"],
            "fresh_stages": fresh_rows,
            "best_fresh_energy_ha": best_fresh["energy_ha"],
            "legacy_best_energy_ha": old_best[1],
            "legacy_fcidump_hash_present": "fcidump_sha256" in legacy,
            "m500_replication_spread_mha": 1000.0
            * abs(
                next(
                    row["energy_ha"]
                    for row in fresh_rows
                    if row["bond_dimension"] == 500
                )
                - old_energies[500]
            ),
            "conclusion": "not converged; no extrapolation is defensible from two incomplete bond dimensions and inconsistent M=500 replicas",
        },
        "hci_assessment": {
            "full_system_hci_artifact_present": False,
            "conclusion": "no full 54e/36o HCI/SHCI evidence was found; do not relabel TrimCI as HCI",
        },
        "reduced_proxy": candidates["reduced_proxy"],
        "candidate_summary": candidate_summary,
        "helios_sc_cost": {
            "source": "existing Helios-1SC result",
            "candidate_architecture": "S-r1 / s-chain-r1",
            **s_cost,
            "frozen_finalist_requires_recost": True,
        },
        "support_assessment": {
            "full_system_support_measured": False,
            "reduced_50_shot_proxy_available": True,
            "transfer_claim_allowed": False,
            "stop_condition": "do not launch 72q if the frozen 1000-HQC shot count lacks a predeclared, evidence-backed determinant-support target",
        },
        "proposed_hardware_pilot": proposed_hardware,
        "emulator_packet": {
            "authorized_by_this_builder": False,
            "candidate": "s-chain-r1",
            "purpose": "MPS support smoke only, after an exact SC cost and bond-dimension semantics are frozen",
            "stop_conditions": [
                "particle sector or shot count invalid",
                "MPS truncation/bond dimension semantics unclear",
                "cost exceeds goal cap",
                "support target not met",
            ],
        },
        "exact_local_commands": {
            "candidate_comparison": (
                ".venv-qtm/bin/python chemistry/reduced/evaluate_4fe4s_candidates.py "
                "--fcidump /ABSOLUTE/PATH/4fe_4s_54e_36o.fcidump"
            ),
            "packet_rebuild": (
                ".venv-qtm/bin/python chemistry/validate/build_4fe4s_launch_packet.py "
                "--fcidump /ABSOLUTE/PATH/4fe_4s_54e_36o.fcidump "
                "--tracker-submissions /ABSOLUTE/PATH/submissions.json"
            ),
            "sc_recost_structure_only": (
                ".venv-qtm/bin/python chemistry/sqd/cost_full_lucj.py "
                "--variants S-r1 --out results/4fe4s_classical_first/"
                "s_chain_sc_recost.json"
            ),
            "fresh_restart_dmrg": (
                "/home/monitsharma/.venv-block2/bin/python "
                "chemistry/validate/run_dmrg_benchmarks.py "
                f"--hamiltonian-root {paths['fcidump'].parent} "
                "--results-dir /home/monitsharma/4fe4s-dmrg/fresh-smoke-v1 "
                "--only 4fe4s --profile smoke --threads 8 "
                "--orderings fiedler --seeds 1234"
            ),
        },
        "readiness": {
            "classical_packet_complete": True,
            "72q_emulator_ready": False,
            "72q_hardware_ready": False,
            "blocking_reason": "full-system support is unmeasured and the <=1000 HQC SC projection affords only about 50 shots",
        },
    }

    output = Path(args.output).resolve()
    summary = Path(args.summary).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        json.dump(packet, handle, indent=2)
        handle.write("\n")

    lines = [
        "# 4Fe-4S classical-first evidence and launch gate",
        "",
        f"Generated `{packet['generated_utc']}`. This builder spent **0 HQC**.",
        "",
        "## Identity and provenance",
        "",
        f"- FCIDUMP: 54 electrons, 36 spatial orbitals, MS2=0; SHA-256 `{packet['identity']['fcidump_sha256']}`.",
        "- Target: singlet (S=0), 72 system qubits before any implementation ancillas.",
        f"- Basis: {packet['identity']['basis_provenance']}.",
        "",
        "## Full-system evidence (same claimed tracker identifier; see legacy hash caveat)",
        "",
        "| Method | Energy (Ha) | vs best TrimCI (mHa) | Status |",
        "|---|---:|---:|---|",
    ]
    for row in evidence:
        status = (
            "not converged; FCIDUMP hash absent"
            if row["method"].startswith("local DMRG legacy")
            else (
                "not converged"
                if row["converged"] is False
                else "external/reference; convergence metadata unavailable"
            )
        )
        lines.append(
            f"| {row['method']} | {row['energy_ha']:.12f} | "
            f"{row['delta_vs_best_trimci_mha']:+.3f} | {status} |"
        )
    lines.extend(
        [
            "",
            f"The best fresh local DMRG checkpoint is `{best_fresh['energy_ha']:.12f} Ha` "
            f"at M={best_fresh['bond_dimension']}; it is not converged. The two M=500 "
            f"runs differ by `{packet['dmrg_assessment']['m500_replication_spread_mha']:.3f} mHa`. "
            "The legacy summary lacks an FCIDUMP hash, so it is a claimed rather than "
            "cryptographically verified replica. Therefore discarded-weight extrapolation "
            "is not defensible.",
            "",
            (
                f"The raw checkpoint status is `{fresh.get('status', 'unknown')}`, "
                f"but its recorded scratch directory "
                f"{'exists' if fresh_scratch_exists else 'is absent'}. "
                + (
                    "It is eligible for same-configuration resume."
                    if fresh_resumable
                    else "It is historical evidence only and must not be presented as resumable; use a new result root for a fresh restart."
                )
            ),
            "",
            "No full-system HCI/SHCI artifact was found. TrimCI is retained under its own method name.",
            "",
            "## Local sparse-circuit evidence",
            "",
            "The tests use the frozen-core CAS(8e,8o) proxy with exact FCI. They compare "
            "one chain and three edge-diverse connected spanning trees over three fixed seeds. "
            "They establish executable architecture and recovery behavior only; they do not "
            "measure 54e/36o accuracy or support.",
            "",
            "| Candidate | 72q pre-fusion 2q gates | 50-shot mean recovered | 50-shot mean error (mHa) | 2000-shot mean error (mHa) |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for row in candidate_summary:
        fifty = row["reduced_proxy"]["50"]
        two_thousand = row["reduced_proxy"]["2000"]
        lines.append(
            f"| {row['label']} | {row['full_two_qubit_gates_prefusion']} | "
            f"{fifty['mean_recovered_determinants']:.1f} | "
            f"{fifty['mean_score_error_mha']:.3f} | "
            f"{two_thousand['mean_score_error_mha']:.3f} |"
        )
    lines.extend(
        [
            "",
            "## Cost and launch decision",
            "",
            f"The existing Helios-1SC S-r1 measurement is `{s_cost['cost_1_shot_hqc']:.1f}` HQC "
            f"for 1 shot and `{s_cost['cost_100_shots_hqc']:.1f}` HQC for 100 shots "
            f"(95% confidence). Under a 1,000-HQC hard cap it projects only "
            f"**{proposed_hardware['shots']} shots**. The exact frozen HUGR must be costed again.",
            "",
            "**Decision: the 72q system is not emulator- or hardware-ready.** Full-system "
            "determinant support is unmeasured, and reduced 50-shot behavior cannot justify "
            "a 54e/36o energy claim. Prepare the packet, but do not submit it.",
            "",
            "Promotion requires: a passing 2Fe-2S de-risk, frozen molecule-specific parameters, "
            "exact SC cost, a prospective spin-aware recovery policy, and an evidence-backed "
            "full-system support target that fits the cap.",
            "",
            "## Reproduce",
            "",
            "```bash",
            packet["exact_local_commands"]["candidate_comparison"],
            packet["exact_local_commands"]["packet_rebuild"],
            "```",
            "",
            "After molecule-specific parameters are frozen, refresh the free "
            "structure-only SC cost (this contacts Nexus):",
            "",
            "```bash",
            packet["exact_local_commands"]["sc_recost_structure_only"],
            "```",
            "",
            f"Machine-readable packet: `{output.name}`.",
        ]
    )
    with summary.open("w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
    print(output)
    print(summary)


if __name__ == "__main__":
    main()
