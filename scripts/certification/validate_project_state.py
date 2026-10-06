"""Validate the additive canonical project-state layer without running chemistry."""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / "results/project_state/CANONICAL_STATUS.json"
README = ROOT / "README.md"
SYSTEMS = ("2fe2s", "n2", "4fe4s")
STATUS_FILES = {name: ROOT / "research" / name / "STATUS.md" for name in SYSTEMS}
REQUIRED = ("hamiltonian_id", "fcidump", "qat_snapshot", "accepted_external", "best_known_literature", "our_best_certified", "our_best_exploratory", "current_state", "current_blocker", "next_experiment", "resources")
SCIENTIFIC_LABELS = {"CERTIFIED", "VALIDATED", "EXPLORATORY", "DIAGNOSTIC", "NEGATIVE", "SUPERSEDED", "INVALID"}
N2_GEOMETRIES = ("0.80A", "0.90A", "1.00A", "1.10A", "1.20A", "1.50A", "2.00A", "2.50A", "3.00A")
N2_REFERENCE = ROOT / "benchmarks/reference_results/N2_QAT_REFERENCE.json"
N2_PROFILE = ROOT / "research/n2/phase2/production/n2_production_v1.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fail(message: str) -> None:
    raise AssertionError(message)


def validate_readme_headline(data: dict) -> None:
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from scripts.certification.generate_readme import BEGIN, END, render_table

    text = README.read_text(encoding="utf-8")
    pattern = re.compile(re.escape(BEGIN) + r"\n(.*?)\n" + re.escape(END), re.DOTALL)
    match = pattern.search(text)
    if not match or pattern.search(text, match.end()):
        fail("README generated headline markers are missing or duplicated")
    if match.group(1) != render_table(data):
        fail("README headline results are stale relative to CANONICAL_STATUS.json")


def validate() -> list[str]:
    data = json.loads(STATE.read_text(encoding="utf-8"))
    reference = json.loads(N2_REFERENCE.read_text(encoding="utf-8"))
    if set(reference.get("geometries", {})) != set(N2_GEOMETRIES):
        fail("N2 reference ledger must contain exactly nine geometries")
    if set(reference.get("availability_status_definition", [])) != {"available", "not_found", "not_applicable"}:
        fail("N2 reference ledger has incomplete availability vocabulary")
    profile = json.loads(N2_PROFILE.read_text(encoding="utf-8"))
    if profile.get("profile_name") != "n2_production_v1":
        fail("N2 production profile has the wrong name")
    if profile.get("bond_dimension_schedule") != [250, 500, 1000, 1500, 2000]:
        fail("N2 production profile has an unsafe or unexpected M schedule")
    validate_readme_headline(data)
    if data.get("schema_version") != 1:
        fail("unsupported schema_version")
    systems = data.get("systems")
    if set(systems or {}) != set(SYSTEMS):
        fail(f"systems must be exactly {SYSTEMS}")
    for name in SYSTEMS:
        item = systems[name]
        missing = [key for key in REQUIRED if key not in item]
        if missing:
            fail(f"{name}: missing {missing}")
        fcidump = item["fcidump"]
        header = fcidump["header"]
        if header["Nalpha"] + header["Nbeta"] != header["NELEC"] or header["Nalpha"] - header["Nbeta"] != header["MS2"]:
            fail(f"{name}: inconsistent particle/spin sector")
        digest = fcidump.get("sha256")
        path = fcidump.get("canonical_path")
        if path and digest and (ROOT / path).exists() and sha256(ROOT / path) != digest:
            fail(f"{name}: FCIDUMP SHA-256 mismatch")
        if name == "n2":
            geometries = item.get("geometries")
            if not isinstance(geometries, dict) or set(geometries) != set(N2_GEOMETRIES):
                fail(f"n2: geometry records must be exactly {N2_GEOMETRIES}")
            instances = fcidump.get("instances", {})
            for geometry in N2_GEOMETRIES:
                record = geometries[geometry]
                if record.get("fcidump_sha256") != instances.get(geometry):
                    fail(f"n2: {geometry} hash disagrees with fcidump.instances")
                if (record.get("NORB"), record.get("NELEC"), record.get("MS2")) != (28, 14, 0):
                    fail(f"n2: {geometry} has invalid sector")
                for lane in ("external_hci", "external_hivqe"):
                    external_record = record.get(lane, {})
                    if external_record.get("availability_status") not in {"available", "not_found", "not_applicable"}:
                        fail(f"n2: {geometry} has invalid {lane} availability")
                result = record.get("our_best_variational", {})
                if result.get("scientific_label") not in SCIENTIFIC_LABELS | {"HISTORICAL"}:
                    fail(f"n2: {geometry} has invalid scientific label")
                reference_record = reference["geometries"].get(geometry)
                if reference_record.get("fcidump_sha256") != record.get("fcidump_sha256"):
                    fail(f"n2: {geometry} reference-ledger hash mismatch")
        qat = item["qat_snapshot"]
        if not re.fullmatch(r"[0-9a-f]{64}", qat["sha256"]):
            fail(f"{name}: invalid QAT snapshot SHA-256")
        external = item["accepted_external"]
        if set(external) != {"classical", "quantum_hybrid"}:
            fail(f"{name}: accepted_external must contain classical and quantum_hybrid records")
        for lane in ("classical", "quantum_hybrid"):
            record = external[lane]
            if not isinstance(record, dict):
                fail(f"{name}: accepted_external.{lane} must be an object")
            if record.get("energy_eh") is not None and not record.get("method"):
                fail(f"{name}: accepted_external.{lane} energy has no method")
            if record.get("issue") is not None and not isinstance(record["issue"], int):
                fail(f"{name}: accepted_external.{lane} issue must be an integer")
            if record.get("scientific_label") not in SCIENTIFIC_LABELS:
                fail(f"{name}: accepted_external.{lane} has invalid scientific_label")
        for lane in ("our_best_certified", "our_best_exploratory"):
            record = item[lane]
            if record["energy_eh"] is not None and not record.get("method"):
                fail(f"{name}: {lane} energy has no method")
            if lane == "our_best_certified" and record["energy_eh"] is not None and not record.get("wavefunction_or_vector"):
                fail(f"{name}: certified energy lacks vector/wavefunction availability")
            if record.get("energy_eh") is not None and record.get("scientific_label") not in SCIENTIFIC_LABELS:
                fail(f"{name}: {lane} has invalid scientific_label")
        status = STATUS_FILES[name].read_text(encoding="utf-8")
        exploratory = item["our_best_exploratory"]
        certified_energy = item["our_best_certified"]["energy_eh"]
        expected = {
            "State": item["current_state"],
            "Hamiltonian": item["hamiltonian_id"],
            "Certified energy": "null" if certified_energy is None else str(certified_energy),
            "Exploratory energy": f"{exploratory['energy_eh']} Eh",
            "Blocker": item["current_blocker"],
            "Next experiment": item["next_experiment"],
        }
        for label, value in expected.items():
            matching = next((line.strip().replace("`", "") for line in status.splitlines() if line.strip().startswith(f"- {label}:")), "")
            if not matching.startswith(f"- {label}: {value}"):
                fail(f"{name}: STATUS.md is stale for {label}")
    return [f"validated {len(SYSTEMS)} canonical system records", "validated sector arithmetic", "validated available local FCIDUMP hashes", "validated programme STATUS.md mirrors"]


def main() -> int:
    try:
        for line in validate():
            print(line)
    except (AssertionError, json.JSONDecodeError, OSError) as exc:
        print(f"canonical project-state validation failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
