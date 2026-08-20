"""Fail-closed validation and gate writing for frozen server stages."""
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
EXPECTED_FCIDUMP = "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7"
EXPECTED_SAMPLE = "dc10eab91f9a320067723b87208565fb5369ad67a8795c59a48ee5164e4d7eb7"
EXPECTED_E = -116.41886630099515
EXPECTED_HASH = "aa938272e38572213745d7670edb275566326e55db52e1a018391c6696eecf3d"
EXPECTED_K10_CHECKPOINT_SHA256 = "cfa66626bba8ad26abd8c9b75481a7f58b19dd25abde7a1a67d1a0a364f6d7f6"

def load(path): return json.loads(Path(path).read_text(encoding="utf-8"))
def fail(message): raise SystemExit(f"REFUSED: {message}")
def validate_common(payload):
    for key in ("provider_calls", "emulator_hqc", "physical_hqc"):
        if int(payload.get(key, 0)) != 0: fail(f"{key} is nonzero")
    if payload.get("canonical_fcidump_sha256") != EXPECTED_FCIDUMP: fail("FCIDUMP hash mismatch")
    if payload.get("sample_archive_sha256") != EXPECTED_SAMPLE: fail("sample archive hash mismatch")
    candidate = payload.get("candidate")
    if candidate is None:
        candidate = (payload.get("sample_metadata") or {}).get("candidate")
    if candidate != "dice_path_G128_L2_A0.2": fail("candidate mismatch")
    for key, value in {"anchor_size": 500, "batch_size": 1000, "coefficient_core": 1000, "method": "EN_TOP_B"}.items():
        if payload.get(key) != value: fail(f"{key} mismatch")


def validate_promotion(payload):
    target_size = payload.get("target_size")
    if target_size not in (10000, 25000): fail("unexpected promotion target")
    if payload.get("returned_basis_size") != target_size: fail("promotion returned basis does not match target size")
    if payload.get("final_residual_norm") is None or float(payload["final_residual_norm"]) >= 1e-9: fail("residual gate failed")
    records = payload.get("records") or []
    if not records: fail("promotion iteration history missing")
    if records[-1].get("termination_status") != "target_reached": fail("promotion target was not reached")
    if target_size == 25000:
        extension = payload.get("extension") or {}
        if extension.get("parent_target_size") != 10000 or extension.get("target_size") != 25000: fail("K25 extension metadata mismatch")
        if extension.get("parent_checkpoint_sha256") != EXPECTED_K10_CHECKPOINT_SHA256: fail("K25 parent checkpoint SHA mismatch")
        if not extension.get("parent_basis_hash") or extension.get("parent_final_energy_Eh") is None or not extension.get("parent_iteration_history_sha256"):
            fail("K25 extension provenance incomplete")

def main() -> int:
    if len(sys.argv) < 3: fail("usage: validate_server_gate.py s0|gate|promotion path [gate-name]")
    kind = sys.argv[1]
    path = Path(sys.argv[2])
    if not path.is_absolute():
        path = (Path.cwd() / path).resolve()
    else:
        path = path.resolve()
    try:
        relative_result = path.relative_to(ROOT)
    except ValueError:
        fail("result path is outside repository")
    if kind == "gate":
        payload = load(path)
        if payload.get("status") not in {"PASS", "GO"}: fail("gate artifact is not PASS/GO")
        print(f"PASS {path}"); return 0
    payload = load(path); validate_common(payload)
    if kind == "s0":
        if payload.get("target_size") != 5000 or abs(float(payload.get("final_energy_Eh")) - EXPECTED_E) > 1e-9: fail("S0 energy/target mismatch")
        if payload.get("basis_hash_ordered") != EXPECTED_HASH: fail("S0 determinant hash mismatch")
        output = path.parent / "gates" / "S0_PASS.json"; output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps({"status": "PASS", "stage": "S0", "result": str(relative_result), "energy_Eh": payload["final_energy_Eh"], "basis_hash_ordered": payload["basis_hash_ordered"]}, indent=2) + "\n", encoding="utf-8")
        print(f"S0 PASS {output}"); return 0
    if kind == "promotion":
        name = sys.argv[3] if len(sys.argv) > 3 else fail("promotion gate name required")
        validate_promotion(payload)
        output = path.parent / "gates" / name; output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps({"status": "GO", "stage": name, "result": str(relative_result), "target_size": payload["target_size"], "basis_hash_ordered": payload.get("basis_hash_ordered")}, indent=2) + "\n", encoding="utf-8")
        print(f"GO {output}"); return 0
    fail(f"unknown kind {kind}")

if __name__ == "__main__": raise SystemExit(main())
