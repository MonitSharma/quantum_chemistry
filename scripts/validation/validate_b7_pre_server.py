"""Validate the B7 pre-server package without executing a control."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
C1 = ROOT / "results/qat_phase_b7_2fe2s/pre_server/C1_G8_D32.json"
C2_SEEDS = ROOT / "results/qat_phase_b7_2fe2s/pre_server/C2_SEEDS.json"
C3 = ROOT / "results/qat_phase_b7_2fe2s/controls/C3_HAMILTONIAN_PERTURBATIVE.json"
C2 = ROOT / "results/qat_phase_b7_2fe2s/controls/C2_RANK_SPIN_MATCHED_RANDOM_seed0.json"
C_CHEAP = ROOT / "results/qat_phase_b7_2fe2s/controls/C_CHEAP.json"
from scripts.qat_phase_b7.b7_common import validate_control_source
EXPECTED_FCIDUMP = "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7"
EXPECTED_C1 = "98535891b5c3ecb98acdb5cc59c7a90fd969122a4cbd694f998f79f1eefe5ec8"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--execution-commit", required=True)
    args = parser.parse_args()
    errors = []
    handoff_path = ROOT / "results/qat_phase_b7_2fe2s/pre_server/B7_SERVER_HANDOFF.json"
    handoff = json.loads(handoff_path.read_text(encoding="utf-8"))
    if subprocess.run(["git", "cat-file", "-e", f"{args.execution_commit}^{{commit}}"], cwd=ROOT).returncode != 0:
        errors.append("execution commit does not exist")
    if handoff.get("execution_commit") != args.execution_commit:
        errors.append("handoff execution commit mismatch")
    if sha(FCIDUMP) != EXPECTED_FCIDUMP:
        errors.append("FCIDUMP hash mismatch")
    c1 = json.loads(C1.read_text(encoding="utf-8"))
    c1_archive = ROOT / c1["archive"]
    if sha(c1_archive) != EXPECTED_C1 or c1.get("archive_sha256") != EXPECTED_C1:
        errors.append("C1 archive hash mismatch")
    c2_manifests = [ROOT / f"results/qat_phase_b7_2fe2s/controls/C2_RANK_SPIN_MATCHED_RANDOM_seed{seed}.json" for seed in range(10)]
    if not all(path.exists() for path in c2_manifests) or not C3.exists() or not C_CHEAP.exists() or not C2_SEEDS.exists():
        errors.append("B7 control manifests are incomplete")
    for manifest in [C1, *c2_manifests, C3]:
        try:
            validate_control_source(manifest)
        except (OSError, ValueError, KeyError) as exc:
            errors.append(f"{manifest.name} source binding failed: {exc}")
    for artifact in (C1, C2_SEEDS, *c2_manifests, C3, C_CHEAP):
        payload = json.loads(artifact.read_text(encoding="utf-8"))
        if any(int(payload.get(key, 0)) != 0 for key in ("provider_calls", "emulator_hqc", "physical_hqc")):
            errors.append(f"{artifact.name} resource ledger is nonzero")
    payload = {"schema_version": 1, "status": "PASS" if not errors else "FAIL", "execution_commit": args.execution_commit, "validated_head": git("rev-parse", "HEAD"), "branch": git("branch", "--show-current"), "errors": errors, "provider_calls": 0, "emulator_hqc": 0, "physical_hqc": 0}
    output = ROOT / "results/qat_phase_b7_2fe2s/validation/b7_pre_server_validation.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
