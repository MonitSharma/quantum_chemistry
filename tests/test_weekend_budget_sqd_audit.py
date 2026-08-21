import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_live_qat_manifest_is_hash_and_posix_path_pinned():
    manifest = json.loads((ROOT / "results/weekend_budget_sqd/HAMILTONIAN_MANIFEST.json").read_text())
    assert manifest["qat_commit"] == "e4a922f447dbcc10a994a2a2ca8c86cf4a5989e1"
    assert manifest["provider_calls"] == manifest["emulator_hqc"] == manifest["physical_hqc"] == 0
    assert manifest["hamiltonians"]
    assert all(item["server_relative_path"].startswith("/home/hclau/") for item in manifest["hamiltonians"])
    assert all(len(item["sha256"]) == 64 for item in manifest["hamiltonians"])


def test_literature_matrix_has_reproduction_status():
    matrix = json.loads((ROOT / "results/weekend_budget_sqd/LITERATURE_MATRIX.json").read_text())
    assert {row["method"] for row in matrix["entries"]} >= {"TrimCI", "COO", "ph-AFQMC-SQD", "RCI", "PIGen-SQD"}
    assert all("code_status" in row and "variational" in row for row in matrix["entries"])
