"""Fail-closed integrity and execution-gate validator for the B5 2Fe-2S attack."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXPECTED_FCIDUMP_SHA = "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7"
EXPECTED_CHECKPOINT = "aac0c8072f090fb27351ea617820d18b2d53aa8d"
EXPECTED_OPTIMIZED_DAVIDSON_SHA = "1d9314c2c6e48fe82e45c932e8ca97f59d7156ec95ce7c19facad522f502a267"
EXPECTED_GUIDED_GRAPH_STATUS = "ZERO_HQC_GUIDED_SUPPORT_CORRELATION_GRAPH"
EXPECTED_GUIDED_SCREEN_STATUS = "LOCAL_ZERO_HQC_GUIDED_SUPPORT_SAMPLER_SCREEN"


def read_json(path: Path, errors: list[str]) -> dict:
    if not path.exists() or path.stat().st_size == 0:
        errors.append(f"missing or empty JSON: {path.relative_to(ROOT)}")
        return {}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # pragma: no cover - diagnostic path
        errors.append(f"invalid JSON {path.relative_to(ROOT)}: {exc}")
        return {}
    if not isinstance(value, dict):
        errors.append(f"JSON object required: {path.relative_to(ROOT)}")
        return {}
    return value


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    errors: list[str] = []
    state_path = ROOT / "results/qat_phase_b5_2fe2s/global_state.json"
    env_path = ROOT / "results/qat_phase_b5_2fe2s/phase_a_environment.json"
    inventory_path = ROOT / "results/qat_phase_b5_2fe2s/reference/REFERENCE_INVENTORY.json"
    production_dmrg_summary_path = ROOT / "results/qat_phase_b5_2fe2s/reference/production_dmrg_reference_summary.json"
    triple_screen_path = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/hamiltonian_triple_sparse_screen.json"
    lucj_runtime_path = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_lucj_j8_L2_scale_4p0_20k_runtime_diagnostic.json"
    support_path = ROOT / "results/qat_phase_b5_2fe2s/correlations/support_gap_metrics.json"
    diagnostic_path = ROOT / "results/qat_phase_b5_2fe2s/correlations/dmrg_partial_correlation_diagnostic.json"
    extraction_path = ROOT / "results/qat_phase_b5_2fe2s/dmrg/dmrg_reference_extraction.json"
    davidson_manifest_path = ROOT / "results/qat_phase_b5_2fe2s/davidson/public_davidson_support_manifest.json"
    davidson_analysis_path = ROOT / "results/qat_phase_b5_2fe2s/davidson/top512_support_analysis.json"
    davidson_csv_path = ROOT / "results/qat_phase_b5_2fe2s/davidson/top512_support_rediagonalized.csv"
    optimized_davidson_manifest_path = ROOT / "results/qat_phase_b5_2fe2s/davidson/optimized_512_support_manifest.json"
    optimized_davidson_analysis_path = ROOT / "results/qat_phase_b5_2fe2s/davidson/optimized_512_support_analysis.json"
    optimized_davidson_validation_path = ROOT / "results/qat_phase_b5_2fe2s/davidson/optimized_512_validation.json"
    optimized_davidson_csv_path = ROOT / "results/qat_phase_b5_2fe2s/davidson/optimized_512_state.csv"
    optimized_overlap_path = ROOT / "results/qat_phase_b5_2fe2s/davidson/optimized_512_local_overlap.json"
    local_screen_path = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_local_screen.json"
    local_best_path = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_best_10k.json"
    structured_recovery_path = ROOT / "results/qat_phase_b5_2fe2s/recovery/canonical_lucj_structured_recovery.json"
    recovery_axis_path = ROOT / "results/qat_phase_b5_2fe2s/recovery/canonical_lucj_structured_recovery_axis_screen.json"
    recovery_2k_path = ROOT / "results/qat_phase_b5_2fe2s/recovery/canonical_lucj_structured_recovery_2k_en_core149_batch100.json"
    sampler_2k_path = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_lucj_j8_L2_scale_4p0_2k.json"
    guided_graph_path = ROOT / "results/qat_phase_b5_2fe2s/correlations/guided_support_correlation_graph.json"
    guided_screen_paths = {
        "main": ROOT / "results/qat_phase_b5_2fe2s/local_sampling/guided_support_sampler_screen.json",
        "j16": ROOT / "results/qat_phase_b5_2fe2s/local_sampling/guided_support_sampler_J16_1k.json",
        "s05": ROOT / "results/qat_phase_b5_2fe2s/local_sampling/guided_support_sampler_J8_S0p5_1k.json",
        "s2": ROOT / "results/qat_phase_b5_2fe2s/local_sampling/guided_support_sampler_J8_S2_1k.json",
        "covariance": ROOT / "results/qat_phase_b5_2fe2s/local_sampling/guided_support_sampler_J8_cov_1k.json",
    }
    guided_runtime_path = ROOT / "results/qat_phase_b5_2fe2s/recovery/large_support_recovery_runtime_diagnostic.json"
    measured_ordering_path = ROOT / "results/qat_phase_b5_2fe2s/recovery/measured_recovery_ordering_screen.json"
    fast_recovery_path = ROOT / "results/qat_phase_b5_2fe2s/recovery/large_support_recovery_fast_screen.json"
    architecture_runtime_path = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/cross_spin_architecture_runtime_diagnostic.json"
    basis_audit_path = ROOT / "results/qat_phase_b5_2fe2s/validation/basis_provenance_audit.json"
    mapping_audit_path = ROOT / "results/qat_phase_b5_2fe2s/dmrg/dmrg_mapping_permutation_audit.json"
    fiedler_screen_path = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/fiedler_gjg_screen.json"
    fiedler_samples_path = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/fiedler_gjg_screen.npz"
    asci_recovery_path = ROOT / "results/qat_phase_b5_2fe2s/recovery/canonical_g8_d32_recovery_asci_core1000_25000.json"
    hci_recovery_path = ROOT / "results/qat_phase_b5_2fe2s/recovery/canonical_g8_d32_recovery_hci_core1000_5000.json"
    canonical_recovery_50000_path = ROOT / "results/qat_phase_b5_2fe2s/recovery/canonical_g8_d32_incremental_core1000_50000.json"
    dice_target_gjg_path = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/dice_target_gjg_screen.json"
    dice_target_gjg_utility_path = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/dice_target_gjg_utility_optimization.json"
    dice_target_gjg_fullg1_path = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/dice_target_gjg_fullg1_preflight.json"
    dice_guided_jastrow_path = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/dice_guided_jastrow_overlap_screen_v3.json"
    dice_guided_jastrow_samples_path = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/dice_guided_jastrow_overlap_screen_v3.npz"
    dice_guided_jastrow_g38_path = ROOT / "results/qat_phase_b5_2fe2s/local_sampling/dice_guided_jastrow_overlap_g38_preflight.json"
    dice_convention_audit_path = ROOT / "results/qat_phase_b5_2fe2s/validation/dice_bit_convention_audit.json"
    recovery_followups = {
        "combined_j16": {
            "path": ROOT / "results/qat_phase_b5_2fe2s/recovery/canonical_lucj_structured_recovery_combined_j16_en_core118_batch100.json",
            "sample": "results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_lucj_combined_j16_L2_scale_4p0_1k.npz",
            "core": 118,
            "energy": -116.35630077469874,
            "residual": 1.4655823306723353e-13,
        },
        "same_spin_j16": {
            "path": ROOT / "results/qat_phase_b5_2fe2s/recovery/canonical_lucj_structured_recovery_same_spin_j16_en_core164_batch100.json",
            "sample": "results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_lucj_same_spin_j16_L2_scale_4p0_1k.npz",
            "core": 164,
            "energy": -116.35870802999936,
            "residual": 1.0396969694178977e-13,
        },
    }
    sampler_followups = {
        "scale6": {
            "path": ROOT / "results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_lucj_j8_L2_scale_6p0_1k.json",
            "candidate": "b5_cross_spin_jastrow_8_L2_S6_LUCJ",
            "unique": 115,
            "target_hits": 40,
            "mixed_spin": 59,
            "target_mass": 0.3747793026419712,
            "k100": -116.23650546002649,
            "cross_spin_edges": 8,
            "same_spin_edges": 0,
            "logical_two_qubit": 84,
        },
        "scale8": {
            "path": ROOT / "results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_lucj_j8_L2_scale_8p0_1k.json",
            "candidate": "b5_cross_spin_jastrow_8_L2_S8_LUCJ",
            "unique": 141,
            "target_hits": 44,
            "mixed_spin": 77,
            "target_mass": 0.45442067019774623,
            "k100": -116.23756816083203,
            "cross_spin_edges": 8,
            "same_spin_edges": 0,
            "logical_two_qubit": 84,
        },
        "j16": {
            "path": ROOT / "results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_lucj_j16_L2_scale_4p0_1k.json",
            "candidate": "b5_cross_spin_jastrow_16_L2_S4_LUCJ",
            "unique": 120,
            "target_hits": 42,
            "mixed_spin": 65,
            "target_mass": 0.3399755466980294,
            "k100": -116.22464571008484,
            "cross_spin_edges": 16,
            "same_spin_edges": 0,
            "logical_two_qubit": 92,
        },
        "combined_j16": {
            "path": ROOT / "results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_lucj_combined_j16_L2_scale_4p0_1k.json",
            "candidate": "b5_combined_jastrow_16_L2_S4_LUCJ",
            "unique": 118,
            "target_hits": 43,
            "mixed_spin": 57,
            "target_mass": 0.36284686636656716,
            "k100": -116.22127130537257,
            "cross_spin_edges": 16,
            "same_spin_edges": 16,
            "logical_two_qubit": 108,
        },
        "same_spin_j16": {
            "path": ROOT / "results/qat_phase_b5_2fe2s/local_sampling/correlated_sampler_lucj_same_spin_j16_L2_scale_4p0_1k.json",
            "candidate": "b5_same_spin_jastrow_16_L2_S4_LUCJ",
            "unique": 164,
            "target_hits": 39,
            "mixed_spin": 131,
            "target_mass": 0.39386889498938515,
            "k100": -116.22662653815055,
            "cross_spin_edges": 0,
            "same_spin_edges": 32,
            "logical_two_qubit": 108,
        },
    }
    state = read_json(state_path, errors)
    env = read_json(env_path, errors)
    inventory = read_json(inventory_path, errors)
    production_dmrg = read_json(production_dmrg_summary_path, errors)
    triple_screen = read_json(triple_screen_path, errors)
    lucj_runtime = read_json(lucj_runtime_path, errors)
    support = read_json(support_path, errors)
    diagnostic = read_json(diagnostic_path, errors)
    extraction = read_json(extraction_path, errors)
    davidson_manifest = read_json(davidson_manifest_path, errors)
    davidson_analysis = read_json(davidson_analysis_path, errors)
    optimized_davidson_manifest = read_json(optimized_davidson_manifest_path, errors)
    optimized_davidson_analysis = read_json(optimized_davidson_analysis_path, errors)
    optimized_davidson_validation = read_json(optimized_davidson_validation_path, errors)
    optimized_overlap = read_json(optimized_overlap_path, errors)
    local_screen = read_json(local_screen_path, errors)
    local_best = read_json(local_best_path, errors)
    structured_recovery = read_json(structured_recovery_path, errors)
    recovery_axis = read_json(recovery_axis_path, errors)
    recovery_2k = read_json(recovery_2k_path, errors)
    sampler_2k = read_json(sampler_2k_path, errors)
    guided_graph = read_json(guided_graph_path, errors)
    guided_screens = {label: read_json(path, errors) for label, path in guided_screen_paths.items()}
    guided_runtime = read_json(guided_runtime_path, errors)
    measured_ordering = read_json(measured_ordering_path, errors)
    fast_recovery = read_json(fast_recovery_path, errors)
    architecture_runtime = read_json(architecture_runtime_path, errors)
    basis_audit = read_json(basis_audit_path, errors)
    mapping_audit = read_json(mapping_audit_path, errors)
    fiedler_screen = read_json(fiedler_screen_path, errors)
    asci_recovery = read_json(asci_recovery_path, errors)
    hci_recovery = read_json(hci_recovery_path, errors)
    dice_target_gjg = read_json(dice_target_gjg_path, errors)
    dice_target_gjg_utility = read_json(dice_target_gjg_utility_path, errors)
    dice_guided_jastrow = read_json(dice_guided_jastrow_path, errors)
    dice_guided_jastrow_g38 = read_json(dice_guided_jastrow_g38_path, errors)
    dice_convention_audit = read_json(dice_convention_audit_path, errors)

    if dice_convention_audit.get("status") != "DICE_CSV_BIT_CONVENTION_CORRECTED":
        errors.append("Dice bit-convention audit is missing or has an unexpected status")
    if dice_convention_audit.get("canonical_fcidump_sha256") != EXPECTED_FCIDUMP_SHA:
        errors.append("Dice bit-convention audit carries the wrong canonical FCIDUMP hash")
    source_csv = ROOT / str(dice_convention_audit.get("source_csv", ""))
    if not source_csv.is_file() or sha256(source_csv) != dice_convention_audit.get("source_csv_sha256"):
        errors.append("Dice bit-convention audit source CSV hash does not verify")
    convention = dice_convention_audit.get("convention", {})
    if convention.get("writer") != "format(mask, '020b')" or convention.get("decoder") != "int(bits, 2)":
        errors.append("Dice bit-convention audit does not record the corrected binary-string decoder")
    witness = dice_convention_audit.get("witness", {})
    if witness.get("decoded_mask_hex") != "0x17ff7" or witness.get("decoded_alpha_excitation_rank_from_hf") != 1:
        errors.append("Dice bit-convention witness does not verify the corrected first-row decode")
    if witness.get("legacy_reversed_decoder_mask_hex") != "0xeffe8" or witness.get("legacy_reversed_decoder_excitation_rank_from_hf") != 4:
        errors.append("Dice bit-convention audit does not preserve the legacy-reader witness")
    if any(dice_convention_audit.get(key) != 0 for key in ("new_emulator_hqc", "new_physical_hqc", "provider_calls")):
        errors.append("Dice bit-convention audit reports nonzero quantum/provider activity")
    corrected = dice_convention_audit.get("corrected_artifacts", {})
    for label, entry in corrected.items():
        if not isinstance(entry, dict) or not entry.get("path") or not entry.get("sha256"):
            errors.append(f"Dice corrected artifact {label} lacks path or SHA-256")
            continue
        artifact_path = ROOT / str(entry["path"])
        if not artifact_path.is_file() or sha256(artifact_path) != entry["sha256"]:
            errors.append(f"Dice corrected artifact {label} hash does not verify")

    high_angle_path = ROOT / str(corrected.get("training_path_high_angle", {}).get("path", ""))
    high_angle = read_json(high_angle_path, errors) if high_angle_path.is_file() else {}
    if high_angle.get("fcidump_sha256") != EXPECTED_FCIDUMP_SHA or high_angle.get("status") != "LOCAL_ZERO_HQC_DICE_GUIDED_TRAINING_PATH_SCREEN":
        errors.append("corrected Dice high-angle screen is missing or has unexpected provenance")
    if any(high_angle.get(key) != 0 for key in ("new_emulator_hqc", "new_physical_hqc", "provider_calls")):
        errors.append("corrected Dice high-angle screen reports nonzero quantum/provider activity")
    high_angle_rows = high_angle.get("results", [])
    if len(high_angle_rows) != 2 or max((row.get("analysis", {}).get("unique_valid_determinants", 0) for row in high_angle_rows), default=0) != 564:
        errors.append("corrected Dice high-angle screen does not preserve the 346/564 support result")
    high_angle_k500 = [row.get("analysis", {}).get("fixed_budget_variational", {}).get("500", {}) for row in high_angle_rows]
    if not high_angle_k500 or high_angle_k500[0].get("status") != "support_shortfall" or not isinstance(high_angle_k500[-1].get("energy_Eh"), (int, float)):
        errors.append("corrected Dice high-angle screen does not preserve its K=500 support/energy outcomes")
    corrected_recovery_path = ROOT / str(corrected.get("high_angle_recovery", {}).get("path", ""))
    corrected_recovery = read_json(corrected_recovery_path, errors) if corrected_recovery_path.is_file() else {}
    if corrected_recovery.get("canonical_fcidump_sha256") != EXPECTED_FCIDUMP_SHA or corrected_recovery.get("final_energy_Eh") != -116.41886630099515 or corrected_recovery.get("returned_basis_size") != 5000:
        errors.append("corrected Dice high-angle recovery does not preserve its measured K=5000 result")
    if corrected_recovery.get("final_residual_norm", 1.0) >= 1e-10:
        errors.append("corrected Dice high-angle recovery residual is not numerically small")
    if any(corrected_recovery.get(key) != 0 for key in ("new_emulator_hqc", "new_physical_hqc", "provider_calls")):
        errors.append("corrected Dice high-angle recovery reports nonzero quantum/provider activity")

    fcidump = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
    if not fcidump.exists() or sha256(fcidump) != EXPECTED_FCIDUMP_SHA:
        errors.append("canonical FCIDUMP is missing or has the wrong SHA-256")
    if state.get("checkpoint") != EXPECTED_CHECKPOINT:
        errors.append("B5 state is not anchored to the frozen B4 checkpoint")
    if state.get("canonical_fcidump_sha256") != EXPECTED_FCIDUMP_SHA:
        errors.append("B5 state carries the wrong canonical FCIDUMP hash")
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

    if mapping_audit.get("status") != "DMRG_MAPPING_BRANCH_CLOSED_AS_WEAK":
        errors.append("DMRG mapping audit is missing or not explicitly closed as weak")
    if mapping_audit.get("canonical_fcidump_sha256") != EXPECTED_FCIDUMP_SHA:
        errors.append("DMRG mapping audit carries the wrong canonical FCIDUMP hash")
    if mapping_audit.get("sample_count") != 100000 or len(mapping_audit.get("permutations_tested", [])) != 4:
        errors.append("DMRG mapping audit does not contain the complete four-permutation comparison")
    mapping_samples = ROOT / str(mapping_audit.get("source_samples", ""))
    mapping_extraction = ROOT / str(mapping_audit.get("source_extraction", ""))
    if not mapping_samples.is_file() or sha256(mapping_samples) != mapping_audit.get("source_samples_sha256"):
        errors.append("DMRG mapping audit source sample hash does not verify")
    if not mapping_extraction.is_file() or sha256(mapping_extraction) != mapping_audit.get("source_extraction_sha256"):
        errors.append("DMRG mapping audit extraction hash does not verify")

    if fiedler_screen.get("status") != "LOCAL_ZERO_HQC_FIEDLER_GJG_SCREEN":
        errors.append("Fiedler G-J-G screen is missing or has an unexpected status")
    if fiedler_screen.get("canonical_fcidump_sha256") != EXPECTED_FCIDUMP_SHA:
        errors.append("Fiedler G-J-G screen carries the wrong canonical FCIDUMP hash")
    if fiedler_screen.get("shots_per_candidate") not in (None, 1000) and fiedler_screen.get("shots") != 1000:
        errors.append("Fiedler G-J-G screen shot count is not 1000")
    if fiedler_screen.get("new_emulator_hqc") != 0 or fiedler_screen.get("new_physical_hqc") != 0 or fiedler_screen.get("provider_calls") != 0:
        errors.append("Fiedler G-J-G screen records nonzero HQC or provider calls")
    fiedler_rows = fiedler_screen.get("results", [])
    if len(fiedler_rows) != 3 or fiedler_screen.get("counts") != [8, 16, 24]:
        errors.append("Fiedler G-J-G screen does not contain the J8/J16/J24 candidate set")
    for row in fiedler_rows:
        if row.get("sector_metrics", {}).get("valid_particle_sector_shots") != 1000:
            errors.append("Fiedler G-J-G candidate is not fully particle-sector valid")
        if row.get("unique_valid_determinants", 0) <= 0:
            errors.append("Fiedler G-J-G candidate has no measured support")
        fixed = row.get("fixed_budget_variational", {})
        if fixed.get("100", {}).get("status") != "support_shortfall" or fixed.get("500", {}).get("status") != "support_shortfall":
            errors.append("Fiedler G-J-G candidate is not recorded as support-short at K=100 and K=500")
    fiedler_archive = ROOT / str(fiedler_screen.get("raw_sample_archive", ""))
    if not fiedler_archive.is_file() or sha256(fiedler_archive) != fiedler_screen.get("raw_sample_archive_sha256"):
        errors.append("Fiedler G-J-G raw archive hash does not verify")

    if asci_recovery.get("status") != "LOCAL_ZERO_HQC_INCREMENTAL_HIGHER_RANK_RECOVERY":
        errors.append("ASCI recovery artifact is missing or has an unexpected status")
    if asci_recovery.get("method") != "ASCI_STYLE_TOP_B" or asci_recovery.get("target_size") != 25000:
        errors.append("ASCI recovery artifact does not record the required K=25000 policy")
    if asci_recovery.get("canonical_fcidump_sha256") != EXPECTED_FCIDUMP_SHA:
        errors.append("ASCI recovery artifact carries the wrong canonical FCIDUMP hash")
    if asci_recovery.get("final_energy_Eh") != -116.42121935181157 or asci_recovery.get("final_residual_norm", 1.0) >= 1e-10:
        errors.append("ASCI recovery artifact has an unexpected energy or residual")
    asci_sample = ROOT / str(asci_recovery.get("sample_source", ""))
    asci_manifest = ROOT / str(asci_recovery.get("determinant_manifest", ""))
    if not asci_sample.is_file() or sha256(asci_sample) != asci_recovery.get("sample_archive_sha256"):
        errors.append("ASCI recovery sample archive hash does not verify")
    if not asci_manifest.is_file() or sha256(asci_manifest) != asci_recovery.get("determinant_manifest_sha256"):
        errors.append("ASCI recovery determinant manifest hash does not verify")

    if hci_recovery.get("status") != "LOCAL_ZERO_HQC_INCREMENTAL_HIGHER_RANK_RECOVERY":
        errors.append("canonical HCI recovery artifact is missing or has an unexpected status")
    if hci_recovery.get("method") != "HCI_TOP_B" or hci_recovery.get("anchor_size") != 500 or hci_recovery.get("coefficient_core") != 1000 or hci_recovery.get("target_size") != 5000:
        errors.append("canonical HCI recovery artifact does not record the required matched policy")
    if hci_recovery.get("canonical_fcidump_sha256") != EXPECTED_FCIDUMP_SHA:
        errors.append("canonical HCI recovery artifact carries the wrong canonical FCIDUMP hash")
    if hci_recovery.get("final_energy_Eh") != -116.39654435481722 or hci_recovery.get("final_residual_norm", 1.0) >= 1e-10:
        errors.append("canonical HCI recovery artifact has an unexpected energy or residual")
    hci_sample = ROOT / str(hci_recovery.get("sample_source", ""))
    hci_manifest = ROOT / str(hci_recovery.get("determinant_manifest", ""))
    if not hci_sample.is_file() or sha256(hci_sample) != hci_recovery.get("sample_archive_sha256"):
        errors.append("canonical HCI recovery sample archive hash does not verify")
    if not hci_manifest.is_file() or sha256(hci_manifest) != hci_recovery.get("determinant_manifest_sha256"):
        errors.append("canonical HCI recovery determinant manifest hash does not verify")

    canonical_recovery_50000 = read_json(canonical_recovery_50000_path, errors)
    if canonical_recovery_50000.get("status") != "LOCAL_ZERO_HQC_INCREMENTAL_HIGHER_RANK_RECOVERY":
        errors.append("canonical K=50000 recovery artifact is missing or has an unexpected status")
    if canonical_recovery_50000.get("method") != "EN_TOP_B":
        errors.append("canonical K=50000 recovery does not use the frozen EN_TOP_B policy")
    if canonical_recovery_50000.get("canonical_fcidump_sha256") != EXPECTED_FCIDUMP_SHA:
        errors.append("canonical K=50000 recovery carries the wrong canonical FCIDUMP hash")
    if canonical_recovery_50000.get("anchor_size") != 500 or canonical_recovery_50000.get("target_size") != 50000:
        errors.append("canonical K=50000 recovery does not record the frozen 500-anchor/50,000-target policy")
    if canonical_recovery_50000.get("batch_size") != 1000 or canonical_recovery_50000.get("coefficient_core") != 1000 or canonical_recovery_50000.get("max_iterations") != 50:
        errors.append("canonical K=50000 recovery has unexpected continuation parameters")
    if canonical_recovery_50000.get("final_energy_Eh") != -116.42884505015698 or canonical_recovery_50000.get("final_residual_norm", 1.0) >= 1e-10:
        errors.append("canonical K=50000 recovery has an unexpected energy or residual")
    if canonical_recovery_50000.get("returned_basis_size") != 50000:
        errors.append("canonical K=50000 recovery does not return exactly 50,000 determinants")
    if canonical_recovery_50000.get("sample_archive_sha256") != "98535891b5c3ecb98acdb5cc59c7a90fd969122a4cbd694f998f79f1eefe5ec8":
        errors.append("canonical K=50000 recovery is not linked to the frozen canonical G8/D32 sample archive")
    if any(canonical_recovery_50000.get(key) != 0 for key in ("provider_calls", "new_emulator_hqc", "new_physical_hqc")):
        errors.append("canonical K=50000 recovery reports nonzero quantum/provider activity")
    canonical_recovery_manifest = ROOT / str(canonical_recovery_50000.get("determinant_manifest", ""))
    if not canonical_recovery_manifest.is_file() or sha256(canonical_recovery_manifest) != canonical_recovery_50000.get("determinant_manifest_sha256"):
        errors.append("canonical K=50000 recovery determinant manifest hash does not verify")
    else:
        manifest = read_json(canonical_recovery_manifest, errors)
        if manifest.get("determinant_count") != 50000 or manifest.get("canonical_fcidump_sha256") != EXPECTED_FCIDUMP_SHA:
            errors.append("canonical K=50000 determinant manifest is incomplete or mismatched")

    if dice_target_gjg.get("status") != "LOCAL_ZERO_HQC_DICE_TARGET_ACTIVITY_GJG_SCREEN":
        errors.append("Dice target-activity G-J-G screen is missing or has an unexpected status")
    if dice_target_gjg.get("canonical_fcidump_sha256") != EXPECTED_FCIDUMP_SHA:
        errors.append("Dice target-activity G-J-G screen carries the wrong canonical FCIDUMP hash")
    if dice_target_gjg.get("split", {}).get("training_rows") != 5000 or dice_target_gjg.get("split", {}).get("heldout_rows") != 5000:
        errors.append("Dice target-activity G-J-G screen does not carry the frozen 5000/5000 split")
    if dice_target_gjg.get("g1_count") != 16 or dice_target_gjg.get("g2_counts") != [8, 16] or dice_target_gjg.get("jastrow_counts") != [8, 16]:
        errors.append("Dice target-activity G-J-G screen does not record the expected compact candidate grid")
    if any(dice_target_gjg.get(key) != 0 for key in ("provider_calls", "new_emulator_hqc", "new_physical_hqc")):
        errors.append("Dice target-activity G-J-G screen records nonzero HQC or provider calls")
    dice_target_rows = dice_target_gjg.get("results", [])
    if len(dice_target_rows) != 4 or any(row.get("status") != "COMPLETED" for row in dice_target_rows):
        errors.append("Dice target-activity G-J-G screen does not contain four completed candidates")
    for row in dice_target_rows:
        analysis = row.get("analysis", {})
        if analysis.get("heldout_unique_hits") != 0 or analysis.get("fixed_budget_variational", {}).get("500", {}).get("status") != "support_shortfall":
            errors.append("Dice target-activity G-J-G candidate is not recorded as held-out-negative and K=500 support-short")
        if row.get("state_metrics", {}).get("state_count", 0) <= 0 or row.get("state_metrics", {}).get("state_count", 0) > dice_target_gjg.get("max_states", 0):
            errors.append("Dice target-activity G-J-G candidate has invalid sparse-state metrics")
    dice_target_archive = ROOT / str(dice_target_gjg.get("raw_sample_archive", ""))
    if not dice_target_archive.is_file() or sha256(dice_target_archive) != dice_target_gjg.get("raw_sample_archive_sha256"):
        errors.append("Dice target-activity G-J-G raw archive hash does not verify")

    if dice_target_gjg_utility.get("status") != "LOCAL_ZERO_HQC_DICE_TARGET_GJG_UTILITY_OPTIMIZATION":
        errors.append("Dice target G-J-G utility artifact is missing or has an unexpected status")
    if dice_target_gjg_utility.get("canonical_fcidump_sha256") != EXPECTED_FCIDUMP_SHA:
        errors.append("Dice target G-J-G utility artifact carries the wrong canonical FCIDUMP hash")
    if dice_target_gjg_utility.get("g1_count") != 16 or dice_target_gjg_utility.get("g2_count") != 8 or dice_target_gjg_utility.get("jastrow_count") != 8:
        errors.append("Dice target G-J-G utility artifact does not record the expected compact architecture")
    if dice_target_gjg_utility.get("optimization", {}).get("function_evaluations", 0) <= 0:
        errors.append("Dice target G-J-G utility artifact lacks an optimization trace")
    if dice_target_gjg_utility.get("optimized_fixed_k100", {}).get("energy_Eh") != -116.22472505954474:
        errors.append("Dice target G-J-G utility artifact has an unexpected optimized proxy energy")
    if any(dice_target_gjg_utility.get(key) != 0 for key in ("provider_calls", "new_emulator_hqc", "new_physical_hqc")):
        errors.append("Dice target G-J-G utility artifact records nonzero HQC or provider calls")
    utility_results = dice_target_gjg_utility.get("results", {})
    if set(utility_results) != {"initial", "optimized"}:
        errors.append("Dice target G-J-G utility artifact lacks initial and optimized measured results")
    for label, result in utility_results.items():
        if result.get("heldout_unique_hits") != 0 or result.get("fixed_budget_variational", {}).get("500", {}).get("status") != "support_shortfall":
            errors.append(f"Dice target G-J-G utility {label} result is not recorded as held-out-negative and K=500 support-short")
    utility_archive = ROOT / str(dice_target_gjg_utility.get("raw_sample_archive", ""))
    if not utility_archive.is_file() or sha256(utility_archive) != dice_target_gjg_utility.get("raw_sample_archive_sha256"):
        errors.append("Dice target G-J-G utility raw archive hash does not verify")

    dice_target_gjg_fullg1 = read_json(dice_target_gjg_fullg1_path, errors)
    if dice_target_gjg_fullg1.get("status") != "LOCAL_ZERO_HQC_DICE_TARGET_ACTIVITY_GJG_SCREEN":
        errors.append("Dice target-activity full-G1 preflight is missing or has an unexpected status")
    if dice_target_gjg_fullg1.get("canonical_fcidump_sha256") != EXPECTED_FCIDUMP_SHA:
        errors.append("Dice target-activity full-G1 preflight carries the wrong canonical FCIDUMP hash")
    if dice_target_gjg_fullg1.get("split", {}).get("training_rows") != 5000 or dice_target_gjg_fullg1.get("split", {}).get("heldout_rows") != 5000:
        errors.append("Dice target-activity full-G1 preflight does not carry the frozen 5000/5000 split")
    if dice_target_gjg_fullg1.get("g1_count") != 38 or dice_target_gjg_fullg1.get("g2_counts") != [8] or dice_target_gjg_fullg1.get("jastrow_counts") != [8]:
        errors.append("Dice target-activity full-G1 preflight does not record the expected G38/J8/G2-8 architecture")
    if dice_target_gjg_fullg1.get("max_states") != 2000000:
        errors.append("Dice target-activity full-G1 preflight does not record the 2,000,000-state bound")
    if any(dice_target_gjg_fullg1.get(key) != 0 for key in ("provider_calls", "new_emulator_hqc", "new_physical_hqc")):
        errors.append("Dice target-activity full-G1 preflight records nonzero HQC or provider calls")
    fullg1_rows = dice_target_gjg_fullg1.get("results", [])
    if len(fullg1_rows) != 1 or fullg1_rows[0].get("status") != "RUNTIME_OR_STATE_LIMIT":
        errors.append("Dice target-activity full-G1 preflight is not recorded as one runtime/state-limit diagnostic")
    elif "max_states=2000000" not in str(fullg1_rows[0].get("error", "")):
        errors.append("Dice target-activity full-G1 preflight does not preserve the explicit state-limit error")
    fullg1_archive = ROOT / str(dice_target_gjg_fullg1.get("raw_sample_archive", ""))
    if not fullg1_archive.is_file() or sha256(fullg1_archive) != dice_target_gjg_fullg1.get("raw_sample_archive_sha256"):
        errors.append("Dice target-activity full-G1 preflight raw archive hash does not verify")

    if dice_guided_jastrow.get("status") != "LOCAL_ZERO_HQC_DICE_GUIDED_JASTROW_OVERLAP_SCREEN":
        errors.append("Dice-guided Jastrow screen is missing or has an unexpected status")
    if dice_guided_jastrow.get("canonical_fcidump_sha256") != EXPECTED_FCIDUMP_SHA:
        errors.append("Dice-guided Jastrow screen carries the wrong canonical FCIDUMP hash")
    if dice_guided_jastrow.get("split", {}).get("training_rows") != 5000 or dice_guided_jastrow.get("split", {}).get("heldout_rows") != 5000:
        errors.append("Dice-guided Jastrow screen does not carry the frozen 5000/5000 split")
    if dice_guided_jastrow.get("new_emulator_hqc") != 0 or dice_guided_jastrow.get("new_physical_hqc") != 0 or dice_guided_jastrow.get("provider_calls") != 0:
        errors.append("Dice-guided Jastrow screen records nonzero HQC or provider calls")
    dice_rows = dice_guided_jastrow.get("results", [])
    if len(dice_rows) != 4:
        errors.append("Dice-guided Jastrow screen does not contain the initial/optimized J8/J16 candidate set")
    for row in dice_rows:
        analysis = row.get("analysis", {})
        if analysis.get("heldout_unique_hits") != 0 or analysis.get("fixed_budget_variational", {}).get("500", {}).get("status") != "support_shortfall":
            errors.append("Dice-guided Jastrow candidate is not recorded as held-out-negative and K=500 support-short")
    dice_archive = ROOT / str(dice_guided_jastrow.get("raw_sample_archive", ""))
    if not dice_archive.is_file() or sha256(dice_archive) != dice_guided_jastrow.get("raw_sample_archive_sha256"):
        errors.append("Dice-guided Jastrow raw archive hash does not verify")

    if dice_guided_jastrow_g38.get("status") != "LOCAL_ZERO_HQC_DICE_GUIDED_JASTROW_OVERLAP_SCREEN":
        errors.append("Dice-guided G38 preflight is missing or has an unexpected status")
    if dice_guided_jastrow_g38.get("canonical_fcidump_sha256") != EXPECTED_FCIDUMP_SHA:
        errors.append("Dice-guided G38 preflight carries the wrong canonical FCIDUMP hash")
    if dice_guided_jastrow_g38.get("givens_count") != 38 or dice_guided_jastrow_g38.get("edge_counts") != [8]:
        errors.append("Dice-guided G38 preflight does not record the expected full scaffold")
    if dice_guided_jastrow_g38.get("new_emulator_hqc") != 0 or dice_guided_jastrow_g38.get("new_physical_hqc") != 0 or dice_guided_jastrow_g38.get("provider_calls") != 0:
        errors.append("Dice-guided G38 preflight records nonzero HQC or provider calls")
    g38_rows = dice_guided_jastrow_g38.get("results", [])
    if len(g38_rows) != 2 or any(row.get("status") != "RUNTIME_OR_STATE_LIMIT" for row in g38_rows):
        errors.append("Dice-guided G38 preflight is not recorded as two runtime/state-limit diagnostics")
    g38_archive = ROOT / str(dice_guided_jastrow_g38.get("raw_sample_archive", ""))
    if not g38_archive.is_file() or sha256(g38_archive) != dice_guided_jastrow_g38.get("raw_sample_archive_sha256"):
        errors.append("Dice-guided G38 preflight raw archive hash does not verify")

    required_state = {
        "REFERENCE_INCOMPLETE",
        "LOCAL_SAMPLER_WEAK",
        "CORRELATION_STRUCTURE_READY",
        "LOCAL_RECOVERY_READY",
        "EMULATOR_AUTHORIZED",
        "PHYSICAL_AUTHORIZED",
        "CLOSED_NO_CROSSING",
    }
    if state.get("state") not in required_state:
        errors.append(f"unknown B5 state: {state.get('state')!r}")
    gate = state.get("execution_gate", {})
    for key in ("emulator_execution_allowed", "physical_execution_allowed"):
        if not isinstance(gate.get(key), bool):
            errors.append(f"execution gate {key} must be boolean")
    if int(gate.get("emulator_hqc_spent_phase_b5", 0)) > 120:
        errors.append("B5 emulator HQC exceeds hard cap")
    if int(gate.get("physical_hqc_spent_phase_b5", 0)) > 150:
        errors.append("B5 physical HQC exceeds hard cap")

    if inventory.get("status") != "REFERENCE_INCOMPLETE":
        errors.append("reference inventory must remain explicitly incomplete until a certified reference exists")
    if extraction.get("status") != "PARTIAL_MPS_ANALYSIS_COMPLETE":
        errors.append("DMRG extraction status is missing or falsely promoted")
    if production_dmrg.get("status") != "LOCAL_DMRG_PARTIAL_REFERENCE_M1000":
        errors.append("production DMRG summary is missing or falsely promoted")
    if production_dmrg.get("canonical_fcidump_sha256") != EXPECTED_FCIDUMP_SHA:
        errors.append("production DMRG summary has the wrong canonical FCIDUMP hash")
    if production_dmrg.get("completed_forward_bond_dimensions") != [500, 1000]:
        errors.append("production DMRG summary does not record exactly the completed M=500/M=1000 stages")
    if production_dmrg.get("completed_stage_energies_Eh", {}).get("1000") != -116.6051498552224:
        errors.append("production DMRG M=1000 energy does not match the recorded result")
    production_result_ref = production_dmrg.get("source_result")
    production_result_path = ROOT / Path(production_result_ref) if isinstance(production_result_ref, str) else None
    if production_result_path is None or not production_result_path.is_file() or sha256(production_result_path) != production_dmrg.get("source_result_sha256"):
        errors.append("production DMRG source-result hash does not verify")
    production_resources = production_dmrg.get("resource_observation", {})
    if production_resources.get("emulator_hqc") != 0 or production_resources.get("physical_hqc") != 0 or production_resources.get("provider_calls") != 0:
        errors.append("production DMRG summary reports unexpected quantum/provider activity")
    if triple_screen.get("status") != "LOCAL_ZERO_HQC_HAMILTONIAN_TRIPLE_SPARSE_SCREEN":
        errors.append("Hamiltonian triple sparse screen is missing or falsely promoted")
    if triple_screen.get("fcidump_sha256") != EXPECTED_FCIDUMP_SHA:
        errors.append("Hamiltonian triple sparse screen has the wrong canonical FCIDUMP hash")
    if any(triple_screen.get(key) != 0 for key in ("new_emulator_hqc", "new_physical_hqc", "provider_calls")):
        errors.append("Hamiltonian triple sparse screen reports quantum/provider activity")
    triple_results = triple_screen.get("results", [])
    if len(triple_results) != 9 or any(row.get("analysis", {}).get("unique_valid_determinants", 0) >= 100 for row in triple_results):
        errors.append("Hamiltonian triple sparse screen does not preserve its nine support-short candidates")
    if lucj_runtime.get("status") != "LOCAL_ZERO_HQC_CORRELATED_SAMPLER_RUNTIME_LIMIT" or lucj_runtime.get("completed_candidates") != 0 or lucj_runtime.get("raw_sample_archive_written") is not False:
        errors.append("20,000-shot LUCJ runtime diagnostic is missing or inconsistent")
    if any(lucj_runtime.get(key) != 0 for key in ("provider_calls", "new_emulator_hqc", "new_physical_hqc")):
        errors.append("20,000-shot LUCJ runtime diagnostic reports quantum/provider activity")
    if diagnostic.get("occupation", {}).get("spin_resolved_status") != "UNAVAILABLE_FROM_SU2_EXPORT":
        errors.append("spin-resolved DMRG rank data must remain unavailable for the SU(2) export")

    if davidson_manifest.get("status") != "PUBLIC_DAVIDSON_TOP512_SUPPORT_IMPORTED":
        errors.append("public Davidson support manifest is missing or has an unexpected status")
    if davidson_manifest.get("canonical_fcidump_sha256") != EXPECTED_FCIDUMP_SHA:
        errors.append("public Davidson support carries the wrong canonical FCIDUMP hash")
    if davidson_manifest.get("source_commit") != "22c3ff682752f49159d8c1a9bc305507857ec20c":
        errors.append("public Davidson support is not pinned to the verified source commit")
    if davidson_manifest.get("source_csv_rows") != 512:
        errors.append("public Davidson support does not contain exactly 512 rows")
    if not davidson_csv_path.exists() or sha256(davidson_csv_path) != davidson_manifest.get("source_csv_sha256"):
        errors.append("public Davidson support CSV hash does not match its manifest")
    else:
        csv_lines = davidson_csv_path.read_text(encoding="utf-8").splitlines()
        if not csv_lines or csv_lines[0] != "alpha,beta,coefficient" or len(csv_lines) != 513:
            errors.append("public Davidson support CSV header/row count is invalid")
    if davidson_analysis.get("status") != "PUBLIC_DAVIDSON_TOP512_SUPPORT_ANALYSIS":
        errors.append("public Davidson support analysis is missing or has an unexpected status")
    if davidson_analysis.get("support_size") != 512:
        errors.append("public Davidson support analysis has the wrong support size")
    rank_weights = davidson_analysis.get("rank_coefficient_weight_fraction_within_rediagonalized_support", {})
    if not rank_weights or abs(sum(float(value) for value in rank_weights.values()) - 1.0) > 1e-10:
        errors.append("public Davidson support rank weights are not normalized")
    mixed_weight = davidson_analysis.get("mixed_spin_coefficient_weight_fraction_within_rediagonalized_support")
    if not isinstance(mixed_weight, (int, float)) or not 0.0 <= float(mixed_weight) <= 1.0:
        errors.append("public Davidson mixed-spin support weight is invalid")
    if support.get("davidson_top512_reference", {}).get("support_size") != 512:
        errors.append("support-gap metrics do not include the verified public Davidson support")
    if optimized_davidson_manifest.get("status") != "PUBLIC_DAVIDSON_OPTIMIZED_512_SUPPORT_IMPORTED":
        errors.append("optimized public Davidson support manifest is missing or invalid")
    if optimized_davidson_manifest.get("source_commit") != "22c3ff682752f49159d8c1a9bc305507857ec20c":
        errors.append("optimized public Davidson support is not pinned to the verified source commit")
    if optimized_davidson_manifest.get("canonical_fcidump_sha256") != EXPECTED_FCIDUMP_SHA:
        errors.append("optimized public Davidson support has the wrong canonical FCIDUMP hash")
    if optimized_davidson_manifest.get("source_csv_sha256") != EXPECTED_OPTIMIZED_DAVIDSON_SHA or optimized_davidson_manifest.get("source_csv_rows") != 512:
        errors.append("optimized public Davidson support manifest has the wrong CSV identity")
    if not optimized_davidson_csv_path.exists() or sha256(optimized_davidson_csv_path) != EXPECTED_OPTIMIZED_DAVIDSON_SHA:
        errors.append("optimized public Davidson support CSV hash does not match its manifest")
    else:
        optimized_csv_lines = optimized_davidson_csv_path.read_text(encoding="utf-8").splitlines()
        if not optimized_csv_lines or optimized_csv_lines[0] != "alpha,beta,coefficient" or len(optimized_csv_lines) != 513:
            errors.append("optimized public Davidson support CSV header/row count is invalid")
    if optimized_davidson_validation.get("fcidump_sha256") != EXPECTED_FCIDUMP_SHA or optimized_davidson_validation.get("wavefunction_sha256") != EXPECTED_OPTIMIZED_DAVIDSON_SHA:
        errors.append("optimized public Davidson validation is not hash-linked to the canonical support")
    if optimized_davidson_validation.get("energy_clean_room_slater_condon_eh") != -116.37046267584526:
        errors.append("optimized public Davidson projected energy does not match the recorded result")
    if optimized_davidson_analysis.get("status") != "PUBLIC_DAVIDSON_OPTIMIZED_512_SUPPORT_ANALYSIS" or optimized_davidson_analysis.get("support_size") != 512:
        errors.append("optimized public Davidson support analysis is missing or invalid")
    if optimized_overlap.get("status") != "LOCAL_ZERO_HQC_OPTIMIZED_DAVIDSON_SUPPORT_OVERLAP" or optimized_overlap.get("support_size") != 512:
        errors.append("optimized Davidson local-overlap analysis is missing or invalid")
    if optimized_overlap.get("support_source_sha256") != EXPECTED_OPTIMIZED_DAVIDSON_SHA or len(optimized_overlap.get("rows", [])) < 1:
        errors.append("optimized Davidson local-overlap analysis has incomplete provenance")
    if any(row.get("provider_calls") != 0 or row.get("new_emulator_hqc") != 0 or row.get("new_physical_hqc") != 0 for row in optimized_overlap.get("rows", [])):
        errors.append("optimized Davidson local-overlap analysis reports quantum/provider activity")
    if not any(row.get("guided_support_weight_fraction", 0.0) > 0.9 for row in optimized_overlap.get("rows", [])):
        errors.append("optimized Davidson local-overlap analysis has no positive high-weight sample coverage")

    for label, artifact in (("local correlated screen", local_screen), ("local best-candidate screen", local_best)):
        if artifact.get("status") != "LOCAL_ZERO_HQC_CORRELATED_SAMPLER_SCREEN":
            errors.append(f"{label} has an unexpected status")
        if artifact.get("provider_calls") != 0 or artifact.get("new_emulator_hqc") != 0 or artifact.get("new_physical_hqc") != 0:
            errors.append(f"{label} reports nonzero quantum/provider activity")
        if not artifact.get("results"):
            errors.append(f"{label} has no candidate results")
        provenance = artifact.get("provenance", {})
        if provenance.get("decoder_status") != "corrected_cudaq_q0_first_count_order_with_asymmetric_test":
            errors.append(f"{label} lacks corrected CUDA-Q decoder provenance")
        if not provenance.get("raw_sample_archive_sha256") or not provenance.get("command"):
            errors.append(f"{label} lacks raw-sample hash or command provenance")
        for row in artifact.get("results", []):
            sector = row.get("sector_metrics", {})
            if sector.get("particle_sector_validity") != 1.0 or sector.get("bits_per_shot") != 40:
                errors.append(f"{label} contains a sector-validity or bit-width failure")
            davidson_metrics = row.get("davidson_top512_support", {})
            if davidson_metrics.get("support_size") != 512 or not isinstance(
                davidson_metrics.get("target_coefficient_weight_fraction_within_rediagonalized_support"),
                (int, float),
            ):
                errors.append(f"{label} lacks separate Davidson top-512 support metrics")
    if local_screen.get("shots_per_candidate") != 1000 or len(local_screen.get("results", [])) != 4:
        errors.append("corrected local screen must contain four 1,000-shot candidates")
    if local_best.get("shots_per_candidate") != 10000 or len(local_best.get("results", [])) != 1:
        errors.append("corrected best-candidate screen must contain one 10,000-shot candidate")
    if local_best.get("results", [{}])[0].get("fixed_budget_variational", {}).get("500", {}).get("converged") is not True:
        errors.append("corrected best-candidate screen lacks a converged K=500 recovery")

    if structured_recovery.get("status") != "LOCAL_ZERO_HQC_STRUCTURED_RECOVERY_SCREEN":
        errors.append("structured recovery artifact has an unexpected status")
    if any(structured_recovery.get(key) != 0 for key in ("provider_calls", "new_emulator_hqc", "new_physical_hqc")):
        errors.append("structured recovery artifact reports unexpected quantum/provider activity")
    if structured_recovery.get("sample_metadata", {}).get("hf_present_in_quantum_ordering") is not True:
        errors.append("structured recovery artifact does not prove that HF is present in the frozen proposal")
    if structured_recovery.get("sample_metadata", {}).get("decoder") != "SQD beta-MSB/alpha-MSB to canonical alpha-low-bit/beta-low-bit before ranking":
        errors.append("structured recovery artifact lacks the canonical SQD decoder provenance")
    recorded_hash = structured_recovery.get("output_sha256")
    if structured_recovery.get("output_hash_scope") != "canonical JSON payload with output_sha256=null" or not isinstance(recorded_hash, str):
        errors.append("structured recovery artifact lacks a scoped payload hash")
    else:
        unhashed = dict(structured_recovery)
        unhashed["output_sha256"] = None
        expected_hash = hashlib.sha256((json.dumps(unhashed, indent=2, sort_keys=True) + "\n").encode("utf-8")).hexdigest()
        if recorded_hash != expected_hash:
            errors.append("structured recovery payload hash does not verify")
    structured_runs = structured_recovery.get("runs", [])
    expected_runs = {("HCI_TOP_B", 100), ("HCI_TOP_B", 500), ("ASCI_STYLE_TOP_B", 100), ("ASCI_STYLE_TOP_B", 500)}
    observed_runs = {(row.get("method"), row.get("target_size")) for row in structured_runs}
    if observed_runs != expected_runs:
        errors.append("structured recovery does not contain the expected HCI/ASCI K=100/K=500 coverage")
    for row in structured_runs:
        energy = row.get("terminal_energy_Eh")
        residual = row.get("terminal_residual_norm")
        if row.get("status") != "RECOVERED" or row.get("returned_basis_size") != row.get("target_size"):
            errors.append("structured recovery contains an incomplete run")
        if not isinstance(energy, (int, float)) or not math.isfinite(float(energy)):
            errors.append("structured recovery contains a non-numeric energy")
        if not isinstance(residual, (int, float)) or not math.isfinite(float(residual)):
            errors.append("structured recovery contains a non-numeric residual")

    if recovery_axis.get("status") != "LOCAL_ZERO_HQC_STRUCTURED_RECOVERY_AXIS_SCREEN":
        errors.append("structured recovery axis screen has an unexpected status")
    if any(recovery_axis.get(key) != 0 for key in ("provider_calls", "new_emulator_hqc", "new_physical_hqc")):
        errors.append("structured recovery axis screen reports unexpected quantum/provider activity")
    axis_hash = recovery_axis.get("output_sha256")
    if recovery_axis.get("output_hash_scope") != "canonical JSON payload with output_sha256=null" or not isinstance(axis_hash, str):
        errors.append("structured recovery axis screen lacks a scoped payload hash")
    else:
        unhashed_axis = dict(recovery_axis)
        unhashed_axis["output_sha256"] = None
        expected_axis_hash = hashlib.sha256((json.dumps(unhashed_axis, indent=2, sort_keys=True) + "\n").encode("utf-8")).hexdigest()
        if axis_hash != expected_axis_hash:
            errors.append("structured recovery axis payload hash does not verify")
    axis_variants = recovery_axis.get("variants", [])
    if len(axis_variants) < 6 or not recovery_axis.get("best_variant"):
        errors.append("structured recovery axis screen lacks the bounded variant comparison")
    else:
        best = recovery_axis["best_variant"]
        complete_axis = [row for row in axis_variants if row.get("status") == "RECOVERED" and row.get("returned_basis_size") == row.get("target_size")]
        if best not in complete_axis or best.get("terminal_energy_Eh") != min(row.get("terminal_energy_Eh") for row in complete_axis):
            errors.append("structured recovery axis best-variant selection is inconsistent")

    if sampler_2k.get("status") != "LOCAL_ZERO_HQC_CORRELATED_SAMPLER_SCREEN" or sampler_2k.get("shots_per_candidate") != 2000:
        errors.append("2,000-shot canonical sampler artifact is missing or invalid")

    if guided_graph.get("status") != EXPECTED_GUIDED_GRAPH_STATUS:
        errors.append("guided-support correlation graph is missing or invalid")
    if guided_graph.get("source_csv_sha256") != EXPECTED_OPTIMIZED_DAVIDSON_SHA:
        errors.append("guided-support graph is not hash-linked to the imported public support")
    if guided_graph.get("split_rule", "").startswith("sha256(") is not True:
        errors.append("guided-support graph does not use a determinant-hash held-out split")
    if guided_graph.get("design_rows", 0) <= 0 or guided_graph.get("validation_rows", 0) <= 0:
        errors.append("guided-support graph has an empty design or validation split")
    for family in ("cross_spin", "same_spin", "combined"):
        for requested in ("8", "16", "24", "32", "48", "64"):
            edges = guided_graph.get("edge_sets", {}).get(family, {}).get(requested, [])
            if len(edges) != int(requested):
                errors.append(f"guided-support graph {family} J{requested} edge count is invalid")
    for label, artifact in guided_screens.items():
        if artifact.get("status") != EXPECTED_GUIDED_SCREEN_STATUS:
            errors.append(f"guided-support screen {label} has an unexpected status")
        if artifact.get("guided_support_sha256") != EXPECTED_OPTIMIZED_DAVIDSON_SHA:
            errors.append(f"guided-support screen {label} is not hash-linked to the public support")
        if artifact.get("graph_sha256") != sha256(guided_graph_path):
            errors.append(f"guided-support screen {label} is not hash-linked to its graph")
        if any(artifact.get(key) != 0 for key in ("provider_calls", "new_emulator_hqc", "new_physical_hqc")):
            errors.append(f"guided-support screen {label} reports quantum/provider activity")
        if "never appended" not in artifact.get("proposal_policy", ""):
            errors.append(f"guided-support screen {label} does not prohibit support injection")
        for row in artifact.get("results", []):
            sector = row.get("sector_metrics", {})
            if sector.get("bits_per_shot") != 40 or sector.get("particle_sector_validity") != 1.0:
                errors.append(f"guided-support screen {label} has invalid sector metrics")
            fraction = row.get("guided_support_weight_fraction")
            if not isinstance(fraction, (int, float)) or not 0.0 <= float(fraction) <= 1.0:
                errors.append(f"guided-support screen {label} has invalid guided-support weight")
    if guided_screens.get("main", {}).get("shots_per_candidate") != 1000 or len(guided_screens.get("main", {}).get("results", [])) != 1:
        errors.append("guided-support main screen must contain one 1,000-shot candidate")
    if guided_runtime.get("status") != "LOCAL_ZERO_HQC_LARGE_MEASURED_SUPPORT_RECOVERY_RUNTIME_LIMIT" or guided_runtime.get("completed_variants") != 0:
        errors.append("large measured-support recovery runtime diagnostic is missing or inconsistent")
    if measured_ordering.get("status") != "LOCAL_ZERO_HQC_MEASURED_SUPPORT_RECOVERY_ORDERING_DIAGNOSTIC" or measured_ordering.get("target_size") != 500:
        errors.append("measured-support recovery-order diagnostic is missing or invalid")
    ordering_results = measured_ordering.get("results", [])
    if len(ordering_results) != 3 or any(row.get("returned_basis_size") != 500 or row.get("status") != "RECOVERED" for row in ordering_results):
        errors.append("measured-support recovery-order diagnostic lacks three complete K=500 rows")
    if any(measured_ordering.get(key) != 0 for key in ("new_emulator_hqc", "new_physical_hqc", "provider_calls")):
        errors.append("measured-support recovery-order diagnostic reports quantum/provider activity")
    frequency_row = next((row for row in ordering_results if row.get("ordering") == "frequency_top_k"), {})
    if frequency_row.get("energy_Eh") != -116.30948786955302:
        errors.append("measured-support recovery-order frequency endpoint changed unexpectedly")
    if fast_recovery.get("status") != "LOCAL_ZERO_HQC_LARGE_MEASURED_SUPPORT_RECOVERY_SCREEN" or len(fast_recovery.get("runs", [])) != 1:
        errors.append("bounded measured-support recovery screen is missing or invalid")
    else:
        fast_row = fast_recovery["runs"][0]
        if fast_row.get("returned_basis_size") != 500 or fast_row.get("final_energy_Eh") != -116.35539948697607 or not isinstance(fast_row.get("final_residual_norm"), (int, float)):
            errors.append("bounded measured-support recovery screen final solve is invalid")
    if any(fast_recovery.get(key) != 0 for key in ("new_emulator_hqc", "new_physical_hqc", "provider_calls")):
        errors.append("bounded measured-support recovery screen reports quantum/provider activity")
    if architecture_runtime.get("status") != "LOCAL_ZERO_HQC_CROSS_SPIN_ARCHITECTURE_RUNTIME_LIMIT" or architecture_runtime.get("completed_candidates") != 0 or architecture_runtime.get("raw_sample_archive_written") is not False:
        errors.append("dense cross-spin architecture runtime diagnostic is missing or inconsistent")
    if any(sampler_2k.get(key) != 0 for key in ("provider_calls", "new_emulator_hqc", "new_physical_hqc")):
        errors.append("2,000-shot canonical sampler artifact reports quantum/provider activity")
    sampler_2k_results = sampler_2k.get("results", [])
    if len(sampler_2k_results) != 1:
        errors.append("2,000-shot canonical sampler artifact must contain one candidate")
    elif sampler_2k_results[0].get("sector_metrics", {}).get("particle_sector_validity") != 1.0:
        errors.append("2,000-shot canonical sampler is not fully particle-sector valid")
    recovery_2k_runs = recovery_2k.get("runs", [])
    if recovery_2k.get("status") != "LOCAL_ZERO_HQC_STRUCTURED_RECOVERY_SCREEN" or len(recovery_2k_runs) != 1:
        errors.append("2,000-shot structured recovery artifact is missing or invalid")
    elif recovery_2k_runs[0].get("terminal_energy_Eh") != -116.35861771083624:
        errors.append("2,000-shot structured recovery endpoint does not match the recorded result")
    for label, expected in sampler_followups.items():
        path = expected["path"]
        artifact = read_json(path, errors)
        if artifact.get("status") != "LOCAL_ZERO_HQC_CORRELATED_SAMPLER_SCREEN" or artifact.get("shots_per_candidate") != 1000:
            errors.append(f"canonical follow-up sampler {label} is missing or invalid")
        if any(artifact.get(key) != 0 for key in ("provider_calls", "new_emulator_hqc", "new_physical_hqc")):
            errors.append(f"canonical follow-up sampler {label} reports quantum/provider activity")
        archive_ref = artifact.get("raw_sample_archive")
        archive = ROOT / Path(archive_ref) if isinstance(archive_ref, str) and archive_ref else None
        if archive is None or not archive.is_file() or archive.stat().st_size == 0:
            errors.append(f"canonical follow-up sampler {label} lacks a nonempty raw sample archive")
        rows = artifact.get("results", [])
        if len(rows) != 1:
            errors.append(f"canonical follow-up sampler {label} must contain one candidate")
        elif (
            rows[0].get("candidate", {}).get("candidate_id") != expected["candidate"]
            or rows[0].get("unique_valid_determinants") != expected["unique"]
            or rows[0].get("target_hits_unique") != expected["target_hits"]
            or rows[0].get("mixed_spin_valid_shots") != expected["mixed_spin"]
            or rows[0].get("captured_target_coefficient_mass_within_1000_proxy") != expected["target_mass"]
            or rows[0].get("fixed_budget_variational", {}).get("100", {}).get("energy_Eh") != expected["k100"]
            or rows[0].get("fixed_budget_variational", {}).get("500", {}).get("status") != "support_shortfall"
            or rows[0].get("sector_metrics", {}).get("shots") != 1000
            or rows[0].get("sector_metrics", {}).get("valid_particle_sector_shots") != 1000
            or rows[0].get("sector_metrics", {}).get("invalid_particle_sector_shots") != 0
            or rows[0].get("resource_metrics", {}).get("cross_spin_jastrow_interactions") != expected["cross_spin_edges"]
            or rows[0].get("resource_metrics", {}).get("same_spin_jastrow_interactions") != expected["same_spin_edges"]
            or rows[0].get("resource_metrics", {}).get("logical_two_qubit_interactions") != expected["logical_two_qubit"]
        ):
            errors.append(f"canonical follow-up sampler {label} metrics do not match the recorded result")

    for label, expected in recovery_followups.items():
        artifact = read_json(expected["path"], errors)
        if artifact.get("status") != "LOCAL_ZERO_HQC_STRUCTURED_RECOVERY_SCREEN":
            errors.append(f"canonical follow-up recovery {label} is missing or invalid")
        if any(artifact.get(key) != 0 for key in ("provider_calls", "new_emulator_hqc", "new_physical_hqc")):
            errors.append(f"canonical follow-up recovery {label} reports quantum/provider activity")
        if artifact.get("sample_source") != expected["sample"]:
            errors.append(f"canonical follow-up recovery {label} points to the wrong sample archive")
        sample_path = ROOT / expected["sample"]
        if not sample_path.is_file() or sample_path.stat().st_size == 0:
            errors.append(f"canonical follow-up recovery {label} lacks its sample archive")
        runs = artifact.get("runs", [])
        if len(runs) != 1:
            errors.append(f"canonical follow-up recovery {label} must contain one fixed-policy run")
        elif (
            runs[0].get("method") != "EN_TOP_B"
            or runs[0].get("target_size") != 500
            or runs[0].get("batch_size") != 100
            or runs[0].get("coefficient_core") != expected["core"]
            or runs[0].get("max_iterations") != 9
            or runs[0].get("status") != "RECOVERED"
            or runs[0].get("returned_basis_size") != 500
            or runs[0].get("terminal_energy_Eh") != expected["energy"]
            or runs[0].get("terminal_residual_norm") != expected["residual"]
        ):
            errors.append(f"canonical follow-up recovery {label} metrics do not match the recorded result")
        recorded_hash = artifact.get("output_sha256")
        if artifact.get("output_hash_scope") != "canonical JSON payload with output_sha256=null" or not isinstance(recorded_hash, str):
            errors.append(f"canonical follow-up recovery {label} lacks a scoped output hash")
        else:
            unhashed = dict(artifact)
            unhashed["output_sha256"] = None
            expected_hash = hashlib.sha256((json.dumps(unhashed, indent=2, sort_keys=True) + "\n").encode("utf-8")).hexdigest()
            if recorded_hash != expected_hash:
                errors.append(f"canonical follow-up recovery {label} output hash does not verify")

    sampler = ROOT / "chemistry/budget_sqd/correlated_sampler.py"
    if not sampler.exists() or sampler.stat().st_size == 0:
        errors.append("correlated sampler implementation is missing")
    protocol = ROOT / "docs/BUDGET_SQD_2FE2S_B5_MASTER_PROTOCOL.md"
    support_report = ROOT / "docs/BUDGET_SQD_2FE2S_B5_TARGET_SUPPORT_GAP_REPORT.md"
    for path in (protocol, support_report):
        if not path.exists() or path.stat().st_size < 500:
            errors.append(f"missing or undersized B5 document: {path.relative_to(ROOT)}")

    report = {
        "schema_version": 1,
        "status": "PASS" if not errors else "FAIL",
        "integrity_validated": not errors,
        "execution_authorized": bool(gate.get("emulator_execution_allowed") or gate.get("physical_execution_allowed")) and not errors,
        "errors": errors,
        "warnings": [
            "A PASS here means the B5 package is internally consistent; it does not certify a QAT crossing.",
            f"Emulator and physical execution remain disabled while global_state.state is {state.get('state')}.",
        ],
        "state": state.get("state"),
        "provider_calls": int(gate.get("provider_calls_phase_b5", 0)),
        "emulator_hqc": int(gate.get("emulator_hqc_spent_phase_b5", 0)),
        "physical_hqc": int(gate.get("physical_hqc_spent_phase_b5", 0)),
    }
    out = ROOT / "results/qat_phase_b5_2fe2s/validation/b5_validation.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
