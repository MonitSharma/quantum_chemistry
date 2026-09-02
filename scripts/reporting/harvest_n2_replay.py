"""Harvest completed N2 production checkpoints into the canonical state.

Only the energy of the independently replayed retained checkpoint is written
to the geometry record.  A replay that fails the energy-match gate remains
EXPLORATORY and is never promoted to CERTIFIED.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


GEOMETRIES = {
    "0p8000": "0.80A", "0p9000": "0.90A", "1p0000": "1.00A",
    "1p1000": "1.10A", "1p2000": "1.20A", "1p5000": "1.50A",
    "2p0000": "2.00A", "2p5000": "2.50A", "3p0000": "3.00A",
}


def stable_hash(payload: object) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def harvest(state_path: Path, production_root: Path) -> int:
    state = json.loads(state_path.read_text(encoding="utf-8"))
    records = state["systems"]["n2"]["geometries"]
    harvested = 0
    for directory, geometry in GEOMETRIES.items():
        result_path = production_root / directory / "fiedler_seed1234" / "result.json"
        replay_path = result_path.parent / "retained_checkpoint_replay" / "REPLAY_REPORT.json"
        if not result_path.is_file() or not replay_path.is_file():
            continue
        result = json.loads(result_path.read_text(encoding="utf-8"))
        replay = json.loads(replay_path.read_text(encoding="utf-8"))
        replayed = replay.get("replayed_checkpoint_energy")
        if replayed is None:
            continue
        stages = result.get("forward_stages") or []
        last_stage = stages[-1] if stages else {}
        ordering_indices = result.get("ordering_indices")
        derived_ordering_sha256 = (
            stable_hash({"ordering_indices": ordering_indices})
            if ordering_indices is not None
            else None
        )
        record = records[geometry]
        record["our_best_variational"] = {
            "energy_eh": replayed,
            "method": "HPC DMRG/MPS Fiedler; retained-checkpoint replay",
            "bond_dimension": max(result.get("completed_bond_dimensions") or [0]),
            "discarded_weight": last_stage.get("discarded_weight"),
            "optimization_converged": bool(result.get("converged", False)),
            "representation_converged": False,
            "certified": False,
            "scientific_label": "EXPLORATORY",
            "result_path": str(result_path).replace("\\", "/"),
            "mps_available": True,
            "resource_record": str(result_path).replace("\\", "/"),
            "ordering_sha256": derived_ordering_sha256,
            "source_ordering_sha256": result.get("ordering_sha256"),
            "independent_replay_energy_eh": replayed,
            "replay_energy_match": replay.get("energy_match"),
            "replay_report": str(replay_path).replace("\\", "/"),
        }
        harvested += 1
    state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return harvested


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, default=Path("results/project_state/CANONICAL_STATUS.json"))
    parser.add_argument("--production-root", type=Path, required=True)
    args = parser.parse_args()
    count = harvest(args.state, args.production_root)
    print(f"harvested {count} replayed N2 checkpoints")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
