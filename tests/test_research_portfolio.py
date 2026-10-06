from pathlib import Path
import hashlib
import json

import numpy as np

from chemistry.validate.dmrg import (
    DMRGResult,
    _resume_compatible,
    _run_stage_with_best_checkpoint,
    stable_hash,
)


ROOT = Path(__file__).resolve().parents[1]
PROGRAMMES = ("2fe2s", "n2", "4fe4s")
DOCUMENTS = ("README.md", "STATUS.md", "RESULTS.md", "METHODS.md", "HISTORY.md", "PLAN.md", "REPRODUCE.md")
LANES = ("classical", "quantum", "hybrid", "certificates")
FIGURES = ("overview.png", "energy_comparison.png", "convergence.png", "resource_scaling.png")
N2_FIGURES = (
    "n2_dissociation_curve.png",
    "n2_error_vs_bond_length.png",
    "n2_bond_dimension.png",
    "n2_discarded_weight.png",
)
PRIMARY_2FE_FIGURES = (
    "energy_ladder.png",
    "convergence_to_final_energy.png",
    "dmrg_discarded_weight.png",
    "representation_size_vs_error.png",
    "sampler_closeout.png",
    "resources_vs_error.png",
)
README_SECTIONS = (
    "## A. What is the problem?",
    "## B. Benchmark definition",
    "## C. Current answer",
    "## D. What methods did we try?",
    "## E. What did we learn?",
    "## F. Evidence",
)


def test_each_research_programme_has_the_canonical_template():
    for programme in PROGRAMMES:
        base = ROOT / "research" / programme
        for document in DOCUMENTS:
            assert (base / document).is_file(), f"missing {programme}/{document}"
        for lane in LANES:
            assert (base / lane / "README.md").is_file(), f"missing {programme}/{lane}/README.md"
        for figure in FIGURES:
            assert (base / "figures" / figure).is_file(), f"missing {programme}/figures/{figure}"
        readme = (base / "README.md").read_text(encoding="utf-8")
        for section in README_SECTIONS:
            assert section in readme, f"missing human-readable README section in {programme}: {section}"


def test_n2_has_geometry_centric_records_and_figures():
    readme = (ROOT / "research" / "n2" / "README.md").read_text(encoding="utf-8")
    geometries = (ROOT / "research" / "n2" / "GEOMETRIES.md").read_text(encoding="utf-8")
    assert "## Geometry overview" in readme
    assert "GEOMETRIES.md" in readme
    for distance in ("0.80", "0.90", "1.00", "1.10", "1.20", "1.50", "2.00", "2.50", "3.00"):
        assert f"R = {distance} Å" in geometries
    for figure in N2_FIGURES:
        assert (ROOT / "research" / "n2" / "figures" / figure).is_file(), f"missing N2 figure {figure}"


def test_2fe_has_curated_primary_figures():
    readme = (ROOT / "research" / "2fe2s" / "README.md").read_text(encoding="utf-8")
    assert "## Curated primary figures" in readme
    for figure in PRIMARY_2FE_FIGURES:
        assert figure in readme
        assert (ROOT / "research" / "2fe2s" / "figures" / figure).is_file(), f"missing 2Fe figure {figure}"


def test_2fe_history_is_a_compact_archaeology_index():
    history = (ROOT / "research" / "2fe2s" / "HISTORY.md").read_text(encoding="utf-8")
    for era in ("B1", "B2", "B3", "B4", "B5", "B6", "B7", "B8", "B9", "Classical closeout"):
        assert f"| {era} |" in history
    assert "Raw result paths are intentionally not moved" in history


def test_promoted_result_manifests_track_immutable_origins():
    for scope, expected_status in (("certified/2fe2s", "CERTIFIED"), ("promoted/n2", "PROMOTED"), ("promoted/4fe4s", "PROMOTED")):
        base = ROOT / "results" / scope
        manifest = json.loads((base / "PROMOTION_MANIFEST.json").read_text(encoding="utf-8"))
        assert manifest["promotion_date"] == "2026-08-31"
        assert manifest["scientific_status"] == expected_status
        assert manifest["scientific_label"] in {"CERTIFIED", "VALIDATED", "EXPLORATORY", "DIAGNOSTIC", "NEGATIVE", "SUPERSEDED", "INVALID"}
        for artifact in manifest["artifacts"]:
            promoted = base / artifact["path"]
            origin = ROOT / artifact["origin_path"]
            assert promoted.is_file()
            assert origin.is_file()
            raw = origin.read_bytes()
            lf = raw.replace(b"\r\n", b"\n")
            # Historical manifests include Windows CRLF serializations.
            # Preserve their original digest and accept only newline-equivalent
            # checkouts; a content change still fails every comparison.
            hashes = {hashlib.sha256(data).hexdigest() for data in
                      (raw, lf, lf.replace(b"\n", b"\r\n"))}
            assert artifact["origin_sha256"] in hashes


def test_methods_and_scripts_have_classification_layers():
    assert (ROOT / "methods" / "README.md").is_file()
    assert (ROOT / "scripts" / "README.md").is_file()
    assert (ROOT / "scripts" / "legacy" / "README.md").is_file()
    mapping = (ROOT / "docs" / "repository" / "METHODS_AND_SCRIPTS_MAP.md").read_text(encoding="utf-8")
    for family in ("FCI", "DMRG", "Selected CI", "Orbital optimization", "SQD", "Residual SQD", "ML selection"):
        assert f"| {family} |" in mapping
    assert "Do not move or rename implementation files" in mapping


def test_generated_reporting_outputs_match_canonical_state():
    from scripts.reporting.build_portfolio_tables import portfolio, system_page

    data = json.loads((ROOT / "results" / "project_state" / "CANONICAL_STATUS.json").read_text(encoding="utf-8"))
    assert (ROOT / "generated" / "portfolio_summary.md").read_text(encoding="utf-8") == portfolio(data)
    for name in PROGRAMMES:
        generated = ROOT / "generated" / f"{name}_results.md"
        assert generated.read_text(encoding="utf-8") == system_page(name, data["systems"][name])


def test_root_status_is_current_and_uses_canonical_navigation():
    status = (ROOT / "STATUS.md").read_text(encoding="utf-8")
    assert "results/project_state/CANONICAL_STATUS.json" in status
    assert "research/2fe2s/STATUS.md" in status
    assert "research/n2/STATUS.md" in status
    assert "research/4fe4s/STATUS.md" in status
    assert "docs/archive/legacy_budget_sqd_status.md" in status
    for stale_path in ("research/2Fe-2S/", "research/N2/", "research/4Fe-4S/"):
        assert stale_path not in status


def test_root_readme_uses_case_correct_programme_links():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for path in ("research/2fe2s/", "research/n2/", "research/4fe4s/"):
        assert path in readme
    for stale_path in ("research/2Fe-2S/", "research/N2/", "research/4Fe-4S/"):
        assert stale_path not in readme


def test_documentation_quality_gate_passes():
    import pytest

    pytest.importorskip("jsonschema")
    from scripts.reporting.validate_docs import main

    assert main() == 0


def test_n2_phase2_canonical_geometry_contract_and_profile():
    state = json.loads((ROOT / "results/project_state/CANONICAL_STATUS.json").read_text(encoding="utf-8"))
    n2 = state["systems"]["n2"]
    expected = {"0.80A", "0.90A", "1.00A", "1.10A", "1.20A", "1.50A", "2.00A", "2.50A", "3.00A"}
    assert set(n2["geometries"]) == expected
    assert all(record["NORB"] == 28 and record["NELEC"] == 14 and record["MS2"] == 0 for record in n2["geometries"].values())
    reference = json.loads((ROOT / "benchmarks/reference_results/N2_QAT_REFERENCE.json").read_text(encoding="utf-8"))
    assert set(reference["geometries"]) == expected
    profile = json.loads((ROOT / "research/n2/phase2/production/n2_production_v1.json").read_text(encoding="utf-8"))
    assert profile["profile_name"] == "n2_production_v1"
    assert profile["bond_dimension_schedule"] == [250, 500, 1000, 1500, 2000]
    assert profile["rss_safety_gate"]["required"] is True


def test_n2_phase2_provenance_is_explicitly_unresolved():
    audit = json.loads((ROOT / "results/n2_phase2/provenance/FCIDUMP_PROVENANCE_AUDIT.json").read_text(encoding="utf-8"))
    certificate = json.loads((ROOT / "research/n2/certificates/HAMILTONIAN_PROVENANCE_3P00.json").read_text(encoding="utf-8"))
    assert audit["verdict"] == "NOT_ESTABLISHED"
    assert certificate["verdict"] == "NOT_ESTABLISHED"


def test_n2_retained_mps_replay_preserves_source_and_independent_values():
    audit = json.loads((ROOT / "results/n2_phase2/retained_mps/3p00/RETAINED_MPS_AUDIT.json").read_text(encoding="utf-8"))
    replay = json.loads((ROOT / audit["replay_summary"]).read_text(encoding="utf-8"))
    assert audit["checkpoint_load"] == "PASS"
    assert audit["energy_match"] == "FAIL"
    assert replay["replayed_checkpoint_energy"] == audit["replayed_checkpoint_energy_eh"]
    assert replay["fcidump_sha256"] == audit["fcidump_sha256"]
    assert abs(replay["absolute_difference_eh"] - audit["absolute_difference_eh"]) < 1e-15


def test_n2_phase2_reporter_reads_machine_result_records(tmp_path):
    from scripts.reporting.build_n2_phase2_report import rows, render

    source = ROOT / "results/n2_phase2/production/3p00/hpc_3p00_completed"
    records = rows(source)
    assert len(records) == 1
    assert records[0]["fcidump_sha256"].startswith("ec6ce6")
    assert "3.00" in render(records)


def test_n2_replay_semantics_are_separate_from_checkpoint_load():
    source = (ROOT / "chemistry/validate/run_n2_analysis.py").read_text(encoding="utf-8")
    runner = (ROOT / "chemistry/validate/run_n2_curve.py").read_text(encoding="utf-8")
    assert "--replay-only" in source
    assert '"energy_match"' in source
    assert "--post-run-replay" in runner
    assert "retained_checkpoint_replay" in runner


def test_n2_production_profile_is_executable_and_hashes_ordering():
    runner = (ROOT / "chemistry/validate/run_n2_curve.py").read_text(encoding="utf-8")
    dmrg = (ROOT / "chemistry/validate/dmrg.py").read_text(encoding="utf-8")
    assert "load_frozen_production_profile" in runner
    assert "--allow-profile-override" in runner
    assert "ordering_sha256" in dmrg
    profile = json.loads((ROOT / "research/n2/phase2/production/n2_production_v1.json").read_text(encoding="utf-8"))
    assert profile["ordering_hash"] is not None


def test_dmrg_stage_persists_each_new_best_retained_state():
    class FakeDriver:
        def __init__(self):
            self.energies = iter((-1.0, -2.0, -1.5))
            self.copies = []
            self.retained = iter((-0.9, -1.4, -1.45))

        def dmrg(self, *args, **kwargs):
            self.current = next(self.energies)

        def get_dmrg_results(self):
            return [250], [0.1], np.asarray([self.current])

        def expectation(self, ket, mpo, bra, iprint=0):
            return next(self.retained)

        def copy_mps(self, ket, tag):
            self.copies.append(tag)

    driver = FakeDriver()
    records, best = _run_stage_with_best_checkpoint(
        driver,
        object(),
        object(),
        bond_dimension=250,
        noises=[1e-4, 0.0, 0.0],
        thresholds=[1e-6, 1e-9, 1e-9],
        tol=1e-8,
        iprint=0,
        best_tag="KET_BEST",
        best_energy=None,
        copy_warnings=[],
    )
    assert [record.energy for record in records] == [-1.0, -2.0, -1.5]
    assert best == -1.45
    assert [record.retained_energy for record in records] == [-0.9, -1.4, -1.45]
    assert driver.copies == ["KET_BEST", "KET_BEST", "KET_BEST"]


def test_dmrg_resume_allows_only_safe_schedule_extensions(tmp_path):
    scratch = tmp_path / "scratch"
    previous = DMRGResult(
        schema_version=2,
        run_id="fixture",
        instance="n2_R_1.1000",
        status="partial",
        converged=False,
        error_message=None,
        traceback=None,
        fcidump_path="fixture.fcidump",
        fcidump_sha256="abc123",
        config_hash="old",
        symmetry="SU2",
        point_group="c1",
        n_sites=28,
        n_electrons=14,
        two_s=0,
        multiplicity=1,
        ecore=0.0,
        orbital_symmetries=[0] * 28,
        ordering_method="fiedler",
        ordering_indices=list(range(28)),
        requested_bond_dimensions=[250, 500],
        completed_bond_dimensions=[250, 500],
        reverse_bond_dimensions=[],
        seed=1234,
        n_threads=18,
        scratch=str(scratch),
        mps_tag="KET",
    )
    common = {
        "fcidump_sha256": "abc123",
        "symm": "SU2",
        "point_group": "c1",
        "reorder": "fiedler",
        "ordering_indices": list(range(28)),
        "seed": 1234,
        "n_threads": 18,
        "scratch_path": scratch.resolve(),
        "mps_tag": "KET",
        "reverse_dims": [],
    }
    assert _resume_compatible(
        previous, forward_dims=[250, 500, 1000], **common
    )
    expected_hash = stable_hash({"ordering_indices": list(range(28))})
    assert _resume_compatible(previous, forward_dims=[250, 500], ordering_sha256=expected_hash, **common)
    assert not _resume_compatible(previous, forward_dims=[250, 500], ordering_sha256="bad", **common)
    previous.ordering_sha256 = "bad"
    assert not _resume_compatible(previous, forward_dims=[250, 500], ordering_sha256=expected_hash, **common)
    previous.ordering_sha256 = expected_hash

    assert not _resume_compatible(
        previous, forward_dims=[250, 1000], **common
    )
    assert not _resume_compatible(
        previous, forward_dims=[250, 500, 1000], seed=7, **{k: v for k, v in common.items() if k != "seed"}
    )
