"""Fail-closed validation for the complete 2Fe-2S B5 QAT attack package."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
EXPECTED_FCIDUMP = "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7"
EXPECTED_CHECKPOINT = "aac0c8072f090fb27351ea617820d18b2d53aa8d"
EXPECTED_OPTIMIZED_DAVIDSON_SHA = "1d9314c2c6e48fe82e45c932e8ca97f59d7156ec95ce7c19facad522f502a267"
EXPECTED_GUIDED_SCREEN_STATUS = "LOCAL_ZERO_HQC_GUIDED_SUPPORT_SAMPLER_SCREEN"
OUT = ROOT / "results/qat_phase_b5_2fe2s/validation/final_attack_validation.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load(path: Path, errors: list[str]) -> dict:
    if not path.exists() or path.stat().st_size == 0:
        errors.append(f"missing or empty artifact: {path.relative_to(ROOT)}")
        return {}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        errors.append(f"invalid JSON {path.relative_to(ROOT)}: {exc}")
        return {}
    if not isinstance(value, dict):
        errors.append(f"JSON object required: {path.relative_to(ROOT)}")
        return {}
    return value


def main() -> int:
    errors: list[str] = []
    warnings: list[str] = []
    state = load(ROOT / "results/qat_phase_b5_2fe2s/global_state.json", errors)
    env = load(ROOT / "results/qat_phase_b5_2fe2s/phase_a_environment.json", errors)
    support = load(ROOT / "results/qat_phase_b5_2fe2s/correlations/support_gap_metrics.json", errors)
    recovery = load(ROOT / "results/qat_phase_b5_2fe2s/recovery/frozen_recovery_audit.json", errors)
    design = load(ROOT / "results/qat_phase_b5_2fe2s/sampler_design/correlated_sampler_design_grid.json", errors)
    figures = load(ROOT / "results/qat_phase_b5_2fe2s/figures/figure_manifest.json", errors)
    tables = load(ROOT / "results/qat_phase_b5_2fe2s/tables/table_manifest.json", errors)
    tracker = load(ROOT / "results/qat_phase_b5_2fe2s/reference/tracker_live_snapshot_2026-08-14.json", errors)
    b5_validation = load(ROOT / "results/qat_phase_b5_2fe2s/validation/b5_validation.json", errors)
    basis_audit = load(ROOT / "results/qat_phase_b5_2fe2s/validation/basis_provenance_audit.json", errors)
    backend_repair = load(ROOT / "results/qat_phase_b5_2fe2s/local_sampling/local_backend_repair.json", errors)
    davidson_manifest = load(ROOT / "results/qat_phase_b5_2fe2s/davidson/public_davidson_support_manifest.json", errors)
    davidson_analysis = load(ROOT / "results/qat_phase_b5_2fe2s/davidson/top512_support_analysis.json", errors)
    optimized_manifest = load(ROOT / "results/qat_phase_b5_2fe2s/davidson/optimized_512_support_manifest.json", errors)
    optimized_analysis = load(ROOT / "results/qat_phase_b5_2fe2s/davidson/optimized_512_support_analysis.json", errors)
    optimized_validation = load(ROOT / "results/qat_phase_b5_2fe2s/davidson/optimized_512_validation.json", errors)
    optimized_overlap = load(ROOT / "results/qat_phase_b5_2fe2s/davidson/optimized_512_local_overlap.json", errors)
    local_screen = load(ROOT / "results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_local_screen.json", errors)
    local_best = load(ROOT / "results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_best_10k.json", errors)
    guided_graph = load(ROOT / "results/qat_phase_b5_2fe2s/correlations/guided_support_correlation_graph.json", errors)
    guided_screen = load(ROOT / "results/qat_phase_b5_2fe2s/local_sampling/guided_support_sampler_screen.json", errors)
    guided_runtime = load(ROOT / "results/qat_phase_b5_2fe2s/recovery/large_support_recovery_runtime_diagnostic.json", errors)
    measured_ordering = load(ROOT / "results/qat_phase_b5_2fe2s/recovery/measured_recovery_ordering_screen.json", errors)
    fast_recovery = load(ROOT / "results/qat_phase_b5_2fe2s/recovery/large_support_recovery_fast_screen.json", errors)
    deep_2500 = load(ROOT / "results/qat_phase_b5_2fe2s/recovery/large_support_recovery_deep_2500_v2.json", errors)
    deep_5000 = load(ROOT / "results/qat_phase_b5_2fe2s/recovery/large_support_recovery_deep_5000.json", errors)
    full_2500 = load(ROOT / "results/qat_phase_b5_2fe2s/recovery/large_support_recovery_full_measured_2500_one_iter.json", errors)
    full_runtime = load(ROOT / "results/qat_phase_b5_2fe2s/recovery/large_support_recovery_full_measured_runtime_diagnostic.json", errors)
    mp2_lucj = load(ROOT / "results/qat_phase_b5_2fe2s/local_sampling/mp2_initialized_lucj_screen.json", errors)
    mp2_jastrow = load(ROOT / "results/qat_phase_b5_2fe2s/local_sampling/mp2_jastrow_fixed_givens_screen.json", errors)
    natural_reference = load(ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_reference_validation.json", errors)
    natural_projection = load(ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_top512_rediagonalization.json", errors)
    natural_screen = load(ROOT / "results/qat_phase_b5_2fe2s/local_sampling/natural_basis_correlated_screen.json", errors)
    natural_graph = load(ROOT / "results/qat_phase_b5_2fe2s/local_sampling/natural_target_graph_screen.json", errors)
    natural_angle = load(ROOT / "results/qat_phase_b5_2fe2s/local_sampling/natural_target_graph_gjg_angle_sweep.json", errors)
    natural_j030 = load(ROOT / "results/qat_phase_b5_2fe2s/local_sampling/natural_target_graph_gjg_j0p30.json", errors)
    natural_j100 = load(ROOT / "results/qat_phase_b5_2fe2s/local_sampling/natural_target_graph_gjg_j1p00.json", errors)
    natural_jcount = load(ROOT / "results/qat_phase_b5_2fe2s/local_sampling/natural_target_graph_sparse_jcount_screen.json", errors)
    natural_recovery = load(ROOT / "results/qat_phase_b5_2fe2s/recovery/natural_measured_recovery_g0p48_2500.json", errors)
    double_screen = load(ROOT / "results/qat_phase_b5_2fe2s/local_sampling/target_double_excitation_screen.json", errors)
    double_runtime = load(ROOT / "results/qat_phase_b5_2fe2s/local_sampling/target_double_excitation_screen_J32_runtime_diagnostic.json", errors)
    hamiltonian_double = load(ROOT / "results/qat_phase_b5_2fe2s/local_sampling/hamiltonian_double_sparse_screen.json", errors)
    hamiltonian_double_high = load(ROOT / "results/qat_phase_b5_2fe2s/local_sampling/hamiltonian_double_sparse_screen_high.json", errors)
    hamiltonian_correlated = load(ROOT / "results/qat_phase_b5_2fe2s/local_sampling/hamiltonian_correlated_sparse_screen.json", errors)
    dmrg_transition = load(ROOT / "results/qat_phase_b5_2fe2s/local_sampling/dmrg_transition_sampler_screen.json", errors)
    dmrg_double = load(ROOT / "results/qat_phase_b5_2fe2s/local_sampling/dmrg_double_sparse_screen.json", errors)
    dmrg_natural = load(ROOT / "results/qat_phase_b5_2fe2s/local_sampling/dmrg_natural_sampler_screen.json", errors)
    natural_replay_runtime = load(ROOT / "results/qat_phase_b5_2fe2s/reference/public_natural_support_energy_replay_runtime_diagnostic.json", errors)
    architecture_runtime = load(ROOT / "results/qat_phase_b5_2fe2s/local_sampling/cross_spin_architecture_runtime_diagnostic.json", errors)
    ensemble_recovery = load(ROOT / "results/qat_phase_b5_2fe2s/recovery/sampler_ensemble_recovery.json", errors)
    ensemble_control = load(ROOT / "results/qat_phase_b5_2fe2s/recovery/correlated_sampler_best_10k_recovery.json", errors)
    ensemble_anchor = load(ROOT / "results/qat_phase_b5_2fe2s/recovery/sampler_ensemble_recovery_anchor99_5000.json", errors)

    if not FCIDUMP.exists() or sha256(FCIDUMP) != EXPECTED_FCIDUMP:
        errors.append("canonical FCIDUMP hash mismatch")
    if state.get("checkpoint") != EXPECTED_CHECKPOINT:
        errors.append("global state is not anchored to the frozen B4 checkpoint")
    if state.get("canonical_fcidump_sha256") != EXPECTED_FCIDUMP:
        errors.append("global state canonical FCIDUMP hash mismatch")
    if env.get("canonical_fcidump_sha256") != EXPECTED_FCIDUMP:
        errors.append("environment record canonical FCIDUMP hash mismatch")
    if basis_audit.get("status") != "PASS_WITH_DOWNGRADED_HISTORICAL_EVIDENCE":
        errors.append("basis provenance audit is missing or not explicitly resolved")
    endpoint = basis_audit.get("fully_verified_canonical_endpoint", {})
    if endpoint.get("energy_Eh") != -116.42138990799783 or endpoint.get("residual_norm") != 2.2590406059936705e-13:
        errors.append("basis provenance audit does not identify the verified canonical endpoint")
    endpoint_sample = ROOT / str(endpoint.get("sample_source", ""))
    endpoint_recovery = ROOT / str(endpoint.get("artifact", ""))
    if not endpoint_sample.is_file() or sha256(endpoint_sample) != endpoint.get("sample_archive_sha256"):
        errors.append("basis provenance audit sample archive hash does not verify")
    if not endpoint_recovery.is_file() or sha256(endpoint_recovery) != endpoint.get("recovery_artifact_sha256"):
        errors.append("basis provenance audit recovery artifact hash does not verify")
    endpoint_manifest = ROOT / str(endpoint.get("determinant_manifest", ""))
    if not endpoint_manifest.is_file() or sha256(endpoint_manifest) != endpoint.get("determinant_manifest_sha256"):
        errors.append("basis provenance audit determinant manifest hash does not verify")

    gate = state.get("execution_gate", {})
    emulator_hqc = int(gate.get("emulator_hqc_spent_phase_b5", 0))
    physical_hqc = int(gate.get("physical_hqc_spent_phase_b5", 0))
    provider_calls = int(gate.get("provider_calls_phase_b5", 0))
    if emulator_hqc > 120:
        errors.append("emulator HQC exceeds 120-HQC hard cap")
    if physical_hqc > 150:
        errors.append("physical HQC exceeds 150-HQC automatic cap")
    if state.get("state") == "REFERENCE_INCOMPLETE" and (gate.get("emulator_execution_allowed") or gate.get("physical_execution_allowed")):
        errors.append("execution is enabled while the reference state is incomplete")
    if provider_calls != 0 or emulator_hqc != 0 or physical_hqc != 0:
        warnings.append("B5 contains provider activity; raw provider records must be audited before certification")
    if guided_graph.get("status") != "ZERO_HQC_GUIDED_SUPPORT_CORRELATION_GRAPH" or guided_graph.get("source_csv_sha256") != EXPECTED_OPTIMIZED_DAVIDSON_SHA:
        errors.append("guided-support correlation graph is missing or invalid")
    if guided_screen.get("status") != EXPECTED_GUIDED_SCREEN_STATUS or guided_screen.get("guided_support_sha256") != EXPECTED_OPTIMIZED_DAVIDSON_SHA:
        errors.append("guided-support sampler screen is missing or invalid")
    if guided_screen.get("graph_sha256") != sha256(ROOT / "results/qat_phase_b5_2fe2s/correlations/guided_support_correlation_graph.json"):
        errors.append("guided-support sampler screen is not linked to its graph")
    if guided_screen.get("provider_calls") != 0 or guided_screen.get("new_emulator_hqc") != 0 or guided_screen.get("new_physical_hqc") != 0:
        errors.append("guided-support sampler screen reports quantum/provider activity")
    if "never appended" not in guided_screen.get("proposal_policy", ""):
        errors.append("guided-support screen does not prohibit public-support injection")
    if guided_runtime.get("status") != "LOCAL_ZERO_HQC_LARGE_MEASURED_SUPPORT_RECOVERY_RUNTIME_LIMIT":
        errors.append("large measured-support recovery runtime diagnostic is missing")
    if measured_ordering.get("status") != "LOCAL_ZERO_HQC_MEASURED_SUPPORT_RECOVERY_ORDERING_DIAGNOSTIC" or measured_ordering.get("target_size") != 500 or len(measured_ordering.get("results", [])) != 3:
        errors.append("measured-support recovery-order diagnostic is missing or invalid")
    if any(measured_ordering.get(key) != 0 for key in ("provider_calls", "new_emulator_hqc", "new_physical_hqc")):
        errors.append("measured-support recovery-order diagnostic reports quantum/provider activity")
    frequency_row = next((row for row in measured_ordering.get("results", []) if row.get("ordering") == "frequency_top_k"), {})
    if frequency_row.get("energy_Eh") != -116.30948786955302:
        errors.append("measured-support recovery-order frequency endpoint is inconsistent")
    if fast_recovery.get("status") != "LOCAL_ZERO_HQC_LARGE_MEASURED_SUPPORT_RECOVERY_SCREEN" or len(fast_recovery.get("runs", [])) != 1:
        errors.append("bounded measured-support recovery screen is missing or invalid")
    elif fast_recovery["runs"][0].get("final_energy_Eh") != -116.35539948697607 or fast_recovery["runs"][0].get("returned_basis_size") != 500:
        errors.append("bounded measured-support recovery final result is inconsistent")
    if architecture_runtime.get("status") != "LOCAL_ZERO_HQC_CROSS_SPIN_ARCHITECTURE_RUNTIME_LIMIT" or architecture_runtime.get("completed_candidates") != 0:
        errors.append("dense cross-spin architecture runtime diagnostic is missing or invalid")
    if deep_2500.get("status") != "LOCAL_ZERO_HQC_LARGE_MEASURED_SUPPORT_RECOVERY_SCREEN" or deep_2500.get("runs", [{}])[0].get("final_energy_Eh") != -116.38962690304429:
        errors.append("deep 2,500-determinant recovery result is missing or inconsistent")
    if deep_5000.get("status") != "LOCAL_ZERO_HQC_LARGE_MEASURED_SUPPORT_RECOVERY_SCREEN" or deep_5000.get("runs", [{}])[0].get("final_energy_Eh") != -116.398650660827:
        errors.append("deep 5,000-determinant recovery result is missing or inconsistent")
    if full_2500.get("status") != "LOCAL_ZERO_HQC_LARGE_MEASURED_SUPPORT_RECOVERY_SCREEN" or full_2500.get("runs", [{}])[0].get("final_energy_Eh") != -116.37245741215915:
        errors.append("full measured-support bounded comparison is missing or inconsistent")
    if full_runtime.get("status") != "LOCAL_ZERO_HQC_FULL_MEASURED_SUPPORT_RECOVERY_RUNTIME_LIMIT" or full_runtime.get("completed_variants") != 0:
        errors.append("full measured-support runtime diagnostic is missing or inconsistent")
    for label, artifact in (("MP2 LUCJ screen", mp2_lucj), ("MP2 fixed-Givens Jastrow screen", mp2_jastrow)):
        if not artifact.get("status", "").startswith("LOCAL_ZERO_HQC_") or any(artifact.get(key) != 0 for key in ("provider_calls", "new_emulator_hqc", "new_physical_hqc")):
            errors.append(f"{label} is missing or reports quantum/provider activity")
    if natural_reference.get("status") != "LOCAL_ZERO_HQC_PUBLIC_NATURAL_REFERENCE_ROUNDED_ROTATION_CONSISTENT":
        errors.append("public natural-orbital reference validation is missing or inconsistent")
    if natural_reference.get("public_repository_commit") != "22c3ff682752f49159d8c1a9bc305507857ec20c":
        errors.append("public natural-orbital reference is not pinned to the verified source commit")
    if natural_reference.get("reference_fcidump_sha256") != "adb401872023da5b0345ac473a121961d0553f9ddaaa808072423b0a6b24b2aa":
        errors.append("public natural-orbital FCIDUMP hash mismatch")
    if natural_projection.get("same_support_optimized_energy_pyscf_eh") != -116.48626027879892 or natural_projection.get("projected_residual_pyscf_eh") > 1e-10:
        errors.append("public natural top-512 projected-energy reference is missing or inconsistent")
    for label, artifact in (("natural-basis correlated screen", natural_screen), ("natural target graph screen", natural_graph), ("natural graph angle sweep", natural_angle), ("natural J=0.30 screen", natural_j030), ("natural J=1.00 screen", natural_j100), ("natural graph-size sparse screen", natural_jcount), ("mixed-spin double screen", double_screen), ("Hamiltonian sparse double screen", hamiltonian_double), ("Hamiltonian sparse high-angle screen", hamiltonian_double_high), ("Hamiltonian correlated sparse screen", hamiltonian_correlated), ("DMRG transition sampler screen", dmrg_transition), ("DMRG double sparse screen", dmrg_double), ("DMRG natural sampler screen", dmrg_natural)):
        if not artifact.get("status", "").startswith("LOCAL_ZERO_HQC_") or any(artifact.get(key) != 0 for key in ("provider_calls", "new_emulator_hqc", "new_physical_hqc")):
            errors.append(f"{label} is missing or reports quantum/provider activity")
        if not artifact.get("results"):
            errors.append(f"{label} contains no candidate results")
        for row in artifact.get("results", []):
            analysis = row.get("analysis", row)
            if int(analysis.get("unique_valid_determinants", 0)) <= 0:
                errors.append(f"{label} contains a candidate with no measured support")
    if double_runtime.get("status") != "LOCAL_ZERO_HQC_TARGET_DOUBLE_EXCITATION_RUNTIME_LIMIT" or double_runtime.get("completed_candidates") != 0 or double_runtime.get("raw_result_written") is not False:
        errors.append("32-generator mixed-spin double runtime diagnostic is missing or inconsistent")
    if any(double_runtime.get(key) != 0 for key in ("provider_calls", "new_emulator_hqc", "new_physical_hqc")):
        errors.append("32-generator mixed-spin double runtime diagnostic reports quantum/provider activity")
    for label, artifact, expected_count in (
        ("natural J=0.30 screen", natural_j030, 3),
        ("natural J=1.00 screen", natural_j100, 3),
        ("natural graph-size sparse screen", natural_jcount, 12),
        ("Hamiltonian sparse double screen", hamiltonian_double, 9),
        ("Hamiltonian sparse high-angle screen", hamiltonian_double_high, 3),
        ("Hamiltonian correlated sparse screen", hamiltonian_correlated, 9),
        ("DMRG transition sampler screen", dmrg_transition, 6),
        ("DMRG double sparse screen", dmrg_double, 9),
        ("DMRG natural sampler screen", dmrg_natural, 6),
    ):
        if len(artifact.get("results", [])) != expected_count:
            errors.append(f"{label} has an unexpected candidate count")
    if natural_recovery.get("status") != "LOCAL_ZERO_HQC_NATURAL_MEASURED_EXT_SQD_RECOVERY" or len(natural_recovery.get("runs", [])) != 1:
        errors.append("natural measured Ext-SQD recovery artifact is missing or invalid")
    elif natural_recovery["runs"][0].get("final_energy_Eh") != -116.31546282792279 or natural_recovery["runs"][0].get("returned_basis_size") != 2099:
        errors.append("natural measured Ext-SQD recovery result is inconsistent")
    if any(natural_recovery.get(key) != 0 for key in ("provider_calls", "new_emulator_hqc", "new_physical_hqc")):
        errors.append("natural measured Ext-SQD recovery reports quantum/provider activity")
    if dmrg_natural.get("basis_metadata", {}).get("rotation_orthogonality_residual", 1.0) > 1e-10 or len(dmrg_natural.get("basis_metadata", {}).get("natural_occupations_descending", [])) != 20:
        errors.append("DMRG natural-orbital basis metadata is missing or inconsistent")
    if dmrg_double.get("selection_metadata", {}).get("sample_selection") != "largest coefficient-squared DMRG CSF samples":
        errors.append("DMRG double screen does not record its bounded sample selection")
    if natural_replay_runtime.get("status") != "LOCAL_ZERO_HQC_PUBLIC_NATURAL_SUPPORT_REPLAY_RUNTIME_LIMIT" or natural_replay_runtime.get("raw_result_written") is not False:
        errors.append("public natural-support replay runtime diagnostic is missing or inconsistent")
    for label, artifact in (("sampler ensemble recovery", ensemble_recovery), ("sampler ensemble control", ensemble_control), ("sampler ensemble anchor recovery", ensemble_anchor)):
        if artifact.get("status") != "LOCAL_ZERO_HQC_SAMPLER_ENSEMBLE_RECOVERY":
            errors.append(f"{label} is missing or invalid")
        if any(artifact.get(key) != 0 for key in ("provider_calls", "new_emulator_hqc", "new_physical_hqc")):
            errors.append(f"{label} reports quantum/provider activity")
        if not artifact.get("source_archives") or artifact.get("combined_unique_valid_determinants", 0) <= 0:
            errors.append(f"{label} lacks measured-source provenance or support")
        for row in artifact.get("results", []):
            if not row.get("final_converged") or row.get("final_residual_norm", 1.0) > 1e-8:
                errors.append(f"{label} lacks an independently replayed variational certificate")
    if ensemble_recovery.get("combined_unique_valid_determinants") != 1713:
        errors.append("sampler ensemble combined support count is inconsistent")
    if ensemble_recovery.get("results", [{}, {}])[1].get("final_energy_Eh") != -116.37919522804992:
        errors.append("sampler ensemble K=2500 result is inconsistent")
    if ensemble_control.get("results", [{}, {}])[1].get("final_energy_Eh") != -116.38048264373879:
        errors.append("sampler ensemble single-stratum control is inconsistent")
    if ensemble_anchor.get("anchor_size") != 99 or ensemble_anchor.get("results", [{}])[0].get("final_energy_Eh") != -116.39614431688385:
        errors.append("sampler ensemble anchor-99 ablation is inconsistent")

    if support.get("target_size") != 1000:
        errors.append("support-gap target size is not the frozen 1,000-determinant proxy")
    if len(recovery.get("rows", [])) != 50:
        errors.append("frozen recovery audit does not contain the expected 50 rows")
    if recovery.get("recovery_policy", {}).get("no_fallback_padding") is not True:
        errors.append("recovery policy does not explicitly prohibit fallback padding")
    if design.get("candidate_count") != 36:
        errors.append("correlated sampler grid does not contain the expected 36 design candidates")
    if design.get("new_emulator_hqc") != 0 or design.get("new_physical_hqc") != 0:
        errors.append("design-only grid reports nonzero quantum resource use")
    if figures.get("figure_count") != 14:
        errors.append("figure manifest does not contain the required 14 entries")
    if tables.get("table_count") != 12:
        errors.append("table manifest does not contain the required 12 entries")
    for entry in figures.get("figures", []):
        path = ROOT / entry.get("path", "")
        if entry.get("status", "").startswith("generated") and (not path.exists() or path.stat().st_size == 0):
            errors.append(f"generated figure is missing or empty: {entry.get('path')}")
    if b5_validation.get("status") != "PASS":
        errors.append("B5 package validator is not PASS")
    if backend_repair.get("import_check") != "PASS":
        errors.append("local Aer backend repair was not verified")

    davidson_csv = ROOT / "results/qat_phase_b5_2fe2s/davidson/top512_support_rediagonalized.csv"
    if davidson_manifest.get("status") != "PUBLIC_DAVIDSON_TOP512_SUPPORT_IMPORTED":
        errors.append("public Davidson support manifest is missing or invalid")
    if davidson_manifest.get("canonical_fcidump_sha256") != EXPECTED_FCIDUMP:
        errors.append("public Davidson support has the wrong canonical FCIDUMP hash")
    if davidson_manifest.get("source_commit") != "22c3ff682752f49159d8c1a9bc305507857ec20c":
        errors.append("public Davidson support is not pinned to the verified source commit")
    if davidson_manifest.get("source_csv_rows") != 512:
        errors.append("public Davidson support does not contain 512 rows")
    if not davidson_csv.exists() or sha256(davidson_csv) != davidson_manifest.get("source_csv_sha256"):
        errors.append("public Davidson support CSV does not match its manifest hash")
    if davidson_analysis.get("status") != "PUBLIC_DAVIDSON_TOP512_SUPPORT_ANALYSIS":
        errors.append("public Davidson support analysis is missing or invalid")
    if davidson_analysis.get("support_size") != 512:
        errors.append("public Davidson support analysis has the wrong support size")
    davidson_rank_weights = davidson_analysis.get("rank_coefficient_weight_fraction_within_rediagonalized_support", {})
    if not davidson_rank_weights or abs(sum(float(value) for value in davidson_rank_weights.values()) - 1.0) > 1e-10:
        errors.append("public Davidson support rank weights are not normalized")
    if support.get("davidson_top512_reference", {}).get("support_size") != 512:
        errors.append("support-gap metrics omit the public Davidson support")
    optimized_csv = ROOT / "results/qat_phase_b5_2fe2s/davidson/optimized_512_state.csv"
    if optimized_manifest.get("status") != "PUBLIC_DAVIDSON_OPTIMIZED_512_SUPPORT_IMPORTED":
        errors.append("optimized public Davidson support manifest is missing or invalid")
    if optimized_manifest.get("canonical_fcidump_sha256") != EXPECTED_FCIDUMP or optimized_manifest.get("source_commit") != "22c3ff682752f49159d8c1a9bc305507857ec20c":
        errors.append("optimized public Davidson support provenance is invalid")
    if optimized_manifest.get("source_csv_sha256") != EXPECTED_OPTIMIZED_DAVIDSON_SHA or optimized_manifest.get("source_csv_rows") != 512:
        errors.append("optimized public Davidson support identity is invalid")
    if not optimized_csv.exists() or sha256(optimized_csv) != EXPECTED_OPTIMIZED_DAVIDSON_SHA:
        errors.append("optimized public Davidson support CSV hash mismatch")
    if optimized_validation.get("fcidump_sha256") != EXPECTED_FCIDUMP or optimized_validation.get("wavefunction_sha256") != EXPECTED_OPTIMIZED_DAVIDSON_SHA:
        errors.append("optimized public Davidson validation hash mismatch")
    if optimized_validation.get("energy_clean_room_slater_condon_eh") != -116.37046267584526:
        errors.append("optimized public Davidson projected energy mismatch")
    if optimized_analysis.get("status") != "PUBLIC_DAVIDSON_OPTIMIZED_512_SUPPORT_ANALYSIS" or optimized_analysis.get("support_size") != 512:
        errors.append("optimized public Davidson support analysis is missing or invalid")
    if optimized_overlap.get("status") != "LOCAL_ZERO_HQC_OPTIMIZED_DAVIDSON_SUPPORT_OVERLAP" or optimized_overlap.get("support_source_sha256") != EXPECTED_OPTIMIZED_DAVIDSON_SHA:
        errors.append("optimized Davidson local-overlap analysis is missing or invalid")
    if not any(row.get("guided_support_weight_fraction", 0.0) > 0.9 for row in optimized_overlap.get("rows", [])):
        errors.append("optimized Davidson local-overlap analysis lacks positive coverage")
    for label, artifact in (("local correlated screen", local_screen), ("local best-candidate screen", local_best)):
        if artifact.get("status") != "LOCAL_ZERO_HQC_CORRELATED_SAMPLER_SCREEN":
            errors.append(f"{label} is missing or invalid")
        if any(artifact.get(key) != 0 for key in ("provider_calls", "new_emulator_hqc", "new_physical_hqc")):
            errors.append(f"{label} reports unexpected quantum/provider activity")
        if artifact.get("provenance", {}).get("decoder_status") != "corrected_cudaq_q0_first_count_order_with_asymmetric_test":
            errors.append(f"{label} lacks corrected decoder provenance")
        for row in artifact.get("results", []):
            sector = row.get("sector_metrics", {})
            if sector.get("particle_sector_validity") != 1.0 or sector.get("bits_per_shot") != 40:
                errors.append(f"{label} has invalid sector or bit-width metrics")
            if row.get("davidson_top512_support", {}).get("support_size") != 512:
                errors.append(f"{label} lacks Davidson top-512 support metrics")
    if local_best.get("results", [{}])[0].get("fixed_budget_variational", {}).get("500", {}).get("converged") is not True:
        errors.append("best local correlated artifact lacks converged K=500 recovery")

    report_path = ROOT / "docs/BUDGET_SQD_2FE2S_QAT_FINAL_ATTACK_REPORT.md"
    if not report_path.exists() or report_path.stat().st_size < 5000:
        errors.append("final attack report is missing or incomplete")
    report_text = report_path.read_text(encoding="utf-8", errors="replace") if report_path.exists() else ""
    required_questions = [f"{number}." for number in range(1, 51)]
    if any(marker not in report_text for marker in required_questions):
        errors.append("final attack report does not answer all 50 required questions")

    # Only reject unsupported language in the active final report, not in the
    # protocol's quoted claim policy.  The current report intentionally says
    # that quantum advantage is not warranted.
    if re.search(r"\b(practical quantum advantage|quantum speedup)\b", report_text, flags=re.IGNORECASE):
        errors.append("unsupported advantage/speedup wording appears in the final attack report")

    if tracker.get("best_live_quantum_hybrid_energy_Eh") != state.get("live_qat_snapshot", {}).get("best_live_quantum_hybrid_energy_Eh"):
        errors.append("live Tracker target is inconsistent between state and snapshot")
    if tracker.get("best_live_classical_energy_Eh") != state.get("live_qat_snapshot", {}).get("best_live_classical_energy_Eh"):
        errors.append("live Tracker classical reference is inconsistent between state and snapshot")

    # A QAT submission package is valid only after a certified crossing and a
    # separate protocol.  The current state must therefore fail closed rather
    # than manufacture submission artifacts.
    submission = ROOT / "results/qat_final_2fe2s_submission"
    final_ready = state.get("state") == "QAT_SUBMISSION_READY_FOR_HUMAN_REVIEW"
    if final_ready and not submission.exists():
        errors.append("global state claims final readiness but submission package is missing")
    if not final_ready:
        warnings.append("QAT submission is intentionally not ready: no certified energy beats the refreshed live target")

    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
        branch = subprocess.run(["git", "branch", "--show-current"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        commit, branch = None, None
        warnings.append("could not read git branch/commit")

    result = {
        "schema_version": 1,
        "status": "PASS" if not errors else "FAIL",
        "integrity_pass": not errors,
        "final_qat_submission_ready": final_ready and not errors,
        "execution_authorized": bool(gate.get("emulator_execution_allowed") or gate.get("physical_execution_allowed")) and not errors,
        "branch": branch,
        "commit": commit,
        "canonical_fcidump_sha256": sha256(FCIDUMP) if FCIDUMP.exists() else None,
        "errors": errors,
        "warnings": warnings,
        "provider_calls_b5": provider_calls,
        "emulator_hqc_b5": emulator_hqc,
        "physical_hqc_b5": physical_hqc,
        "live_tracker_quantum_target_Eh": tracker.get("best_live_quantum_hybrid_energy_Eh"),
        "live_tracker_classical_reference_Eh": tracker.get("best_live_classical_energy_Eh"),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
