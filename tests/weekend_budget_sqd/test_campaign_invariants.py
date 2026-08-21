import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_all_live_qat_sectors_are_singlet_even_electron_sectors():
    manifest = json.loads((ROOT / "results/weekend_budget_sqd/HAMILTONIAN_MANIFEST.json").read_text())
    assert manifest["hamiltonians"]
    for item in manifest["hamiltonians"]:
        assert item["exact_qat_hamiltonian"] is True
        assert item["ms2"] == 0
        assert item["nelec"] % 2 == 0


def test_live_manifest_hashes_and_paths_are_unique():
    manifest = json.loads((ROOT / "results/weekend_budget_sqd/HAMILTONIAN_MANIFEST.json").read_text())
    rows = manifest["hamiltonians"]
    assert len({row["id"] for row in rows}) == len(rows)
    assert len({row["sha256"] for row in rows}) == len(rows)
    assert all(row["server_relative_path"].startswith("/home/hclau/") for row in rows)


def test_zero_quantum_resource_ledger_is_preserved_in_scorecards():
    for name in ("METHOD_SCORECARD.json", "CROSS_SYSTEM_SCORECARD.json", "QUANTUM_RESOURCE_ESTIMATES.json"):
        payload = json.loads((ROOT / "results/weekend_budget_sqd" / name).read_text())
        ledger = payload.get("resources", payload.get("resource_ledger", payload.get("assumptions", {})))
        assert ledger.get("provider_calls", 0) == 0
        assert ledger.get("emulator_hqc", 0) == 0
        assert ledger.get("physical_hqc", 0) == 0
