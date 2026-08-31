"""Freeze live QAT submissions and exact Hamiltonian metadata for the weekend campaign."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = ROOT / "results/weekend_budget_sqd/qat_snapshot"
FCIDUMP_ROOT_DEFAULT = Path(r"C:\Users\monitsharma\Downloads\qat-live-audit\data\variational-problems\hamiltonians")
FCIDUMP_ROOT_POSIX = "/home/hclau/quantum_chem/weekend_budget_sqd/inputs/hamiltonians"
QAT_COMMIT = "e4a922f447dbcc10a994a2a2ca8c86cf4a5989e1"
CANONICAL_B7 = {
    "2fe_2s_30e_20o": "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7",
    "4fe_4s_54e_36o": "4ef1d5750ddd9896bb418c5cec7ce89df4fe6da92c8ff772d4c5e19d06cd0e53",
    "n2_3-00_14e_28o": "5c80d819ebedf73bfdc3c2a9c9507378aad82a15dd9b27096812194fee47e4fb",
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def parse_fcidump(path: Path) -> dict:
    data = path.read_bytes()
    header = data[:8192].decode("ascii", errors="ignore").split("/")[0]
    fields = {k.lower(): int(v.strip()) for k, v in re.findall(r"(NORB|NELEC|MS2|ISYM)\s*=\s*([^,\n]+)", header, re.I)}
    return {
        "path": str(path),
        "relative_path": path.name,
        "bytes": len(data),
        "sha256": sha256(path),
        "norb": fields.get("norb"),
        "nelec": fields.get("nelec"),
        "ms2": fields.get("ms2"),
        "source": "live QAT repository snapshot",
        "exact_qat_hamiltonian": True,
    }


def submission_summary(submissions: list[dict], hamiltonians: dict) -> dict:
    result = {}
    for family, entry in hamiltonians.items():
        for instance in entry.get("instances", []):
            hid = instance["id"]
            rows = [x for x in submissions if x.get("hamiltonian") == hid]
            quantum = [x for x in rows if x.get("computeResourcesQuantum") or x.get("runtimeQuantum") is not None]
            classical = [x for x in rows if not (x.get("computeResourcesQuantum") or x.get("runtimeQuantum") is not None)]
            sqd = [x for x in rows if any(k in str(x.get("method", "")).lower() for k in ("sqd", "qsci", "hi-vqe"))]
            result[hid] = {
                "geometry_angstrom": (float(hid.split("_")[1].replace("-", ".")) if hid.startswith("n2_") else None),
                "submissions": rows,
                "best_classical_variational": min(classical, key=lambda x: x.get("energy", float("inf")), default=None),
                "best_quantum_hybrid": min(quantum, key=lambda x: x.get("energy", float("inf")), default=None),
                "best_sqd_like": min(sqd, key=lambda x: x.get("energy", float("inf")), default=None),
                "tracker_submission_count": len(rows),
            }
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fcidump-root", type=Path, default=FCIDUMP_ROOT_DEFAULT)
    parser.add_argument("--qat-commit", default=QAT_COMMIT)
    args = parser.parse_args()
    hamiltonians = json.loads((SNAPSHOT / "hamiltonians.json").read_text(encoding="utf-8"))
    submissions = json.loads((SNAPSHOT / "submissions.json").read_text(encoding="utf-8"))
    snapshot_hashes = {p.name: sha256(p) for p in SNAPSHOT.glob("*.json")}

    baselines = submission_summary(submissions, hamiltonians)
    baselines["frozen_project_results"] = {
        "2fe_2s_30e_20o": {"C5_K10_Eh": -116.442601571925, "G128_K25_Eh": -116.46150972201595, "DMRG_M1000_Eh": -116.6051498552224},
        "4fe_4s_54e_36o": {"local_DMRG_M500_Eh": -326.8330034080638, "local_result_is_not_live_QAT_hash": True},
        "n2_pilot": {"source": "results/three_geometry_campaign/N2_THREE_GEOMETRY_CAMPAIGN.json", "geometries": [1.1, 1.5, 3.0]},
    }
    baselines["provenance"] = {
        "qat_repository": "https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io",
        "qat_commit": args.qat_commit,
        "snapshot_files": snapshot_hashes,
        "provider_calls": 0,
        "emulator_hqc": 0,
        "physical_hqc": 0,
    }
    (ROOT / "results/weekend_budget_sqd/QAT_BASELINES.json").write_text(json.dumps(baselines, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    manifest = []
    for family, subdir in (("2fe_2s", "2fe_2s"), ("4fe_4s", "4fe_4s"), ("n2_ccpvdz", "n2_ccpvdz")):
        for path in sorted((args.fcidump_root / subdir).glob("*.fcidump")):
            item = parse_fcidump(path)
            stem = path.stem
            item["id"] = stem
            item["family"] = family
            # Keep this manifest field POSIX even when generated on Windows.
            item["server_relative_path"] = f"{FCIDUMP_ROOT_POSIX}/{subdir}/{path.name}"
            item["historical_frozen_hash"] = CANONICAL_B7.get(stem)
            item["matches_historical_frozen_hash"] = item["historical_frozen_hash"] == item["sha256"] if stem in CANONICAL_B7 else None
            manifest.append(item)
    payload = {
        "schema_version": 1,
        "status": "WEEKEND_QAT_HAMILTONIANS_FROZEN",
        "qat_repository": "https://github.com/quantum-advantage-tracker/quantum-advantage-tracker.github.io",
        "qat_commit": args.qat_commit,
        "hamiltonians": manifest,
        "sector_convention": "FCIDUMP NELEC and MS2; target singlet means Nalpha=Nbeta=NELEC/2",
        "provider_calls": 0,
        "emulator_hqc": 0,
        "physical_hqc": 0,
    }
    (ROOT / "results/weekend_budget_sqd/HAMILTONIAN_MANIFEST.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
