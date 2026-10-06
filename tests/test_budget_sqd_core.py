import numpy as np
import pytest
from itertools import combinations
from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant, hash_determinant_set
from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
from chemistry.budget_sqd.external_residual import evaluate_external_residual
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix
from chemistry.budget_sqd.build_circuit_pool import build_circuit_pool, _is_connected_spatial, build_qiskit_circuit, verify_number_preserving_gate
from chemistry.budget_sqd.compile_helios_metrics import preflight
from chemistry.budget_sqd.augmentation_benchmark import augment, select_novel, evaluate_strict_augmentation
from chemistry.budget_sqd.local_sampling import sample_candidate
from chemistry.budget_sqd.local_sampling import _apply_givens
from chemistry.budget_sqd.sample_schema import analyze_samples, validate_sample_stream
from chemistry.budget_sqd.s_core import FrozenSCorePolicy
from chemistry.budget_sqd.hardware_safety import check_submission_safety
from chemistry.budget_sqd.matched_proposal_baselines import generate_dmrg_topk_proposals, generate_dmrg_sampled_proposals

def test_conventions_and_hash_are_stable():
    d=Determinant.from_occ_list([0,3],[1,2]); assert Determinant.from_bool_array(d.to_bool_array(5))==d; assert Determinant.from_sqd_convention(d.to_sqd_convention(5))==d
    assert hash_determinant_set([d])==hash_determinant_set([d]); assert d.excitation_rank(d)==0

def test_randomized_convention_roundtrips():
    rng=np.random.default_rng(123)
    for _ in range(100):
        a=int(rng.integers(0,1<<8)); b=int(rng.integers(0,1<<8)); d=Determinant(a,b)
        assert Determinant.from_bool_array(d.to_bool_array(8))==d
        assert Determinant.from_sqd_convention(d.to_sqd_convention(8))==d
        ao,bo=d.to_occ_list(8); assert Determinant.from_occ_list(ao,bo)==d

def test_convention_validation_and_particle_conserving_excitation_rank():
    d0 = Determinant.from_occ_list([0, 2], [1, 3])
    d1 = Determinant.from_occ_list([1, 2], [1, 3])
    assert d0.excitation_rank(d1) == 1
    assert d0.to_bool_array(4).tolist() == [True, False, True, False, False, True, False, True]
    assert d0.to_sqd_convention(4).tolist() == [True, False, True, False, False, True, False, True]
    with pytest.raises(ValueError, match="duplicate"):
        Determinant.from_occ_list([0, 0], [1])
    with pytest.raises(ValueError, match="non-negative"):
        Determinant.from_occ_list([-1], [1])
    with pytest.raises(ValueError, match="matching"):
        d0.excitation_rank(Determinant.from_occ_list([0], [1, 3]))
    with pytest.raises(ValueError, match="positive"):
        d0.to_bool_array(0)

def test_exact_joint_rejects_duplicates_and_monotonicity():
    h=np.diag([-1.,-.5,.5,1.]); eri=np.zeros((4,4,4,4)); d0=get_hf_determinant(2,2); d1=Determinant.from_occ_list([0,2],[0,1])
    with pytest.raises(ValueError): solve_exact_joint_subspace([d0,d0],h,eri,0.,(2,2))
    one=solve_exact_joint_subspace([d0],h,eri,0.,(2,2)); two=solve_exact_joint_subspace([d0,d1],h,eri,0.,(2,2)); e0=one.variational_energy; e1=two.variational_energy; assert e1<=e0+1e-10; assert one.effective_eigensolver_tolerance == one.residual_acceptance_tolerance
    assert one.residual_norm == 0.0 and one.nonzero_count >= 1 and one.peak_python_allocated_bytes >= 0
    assert one.peak_rss_bytes >= 0 and one.peak_rss_sampling_interval_ms == 5.0
    with pytest.raises(ValueError, match="finite positive"):
        solve_exact_joint_subspace([d0],h,eri,0.,(2,2),tolerance=0.0)

def test_external_residual_matches_complete_space_reference():
    """External residual equals the omitted components of the full Hc-Ec vector."""
    norb = 4
    nelec = (2, 2)
    h1e = np.array([
        [-1.0, 0.12, 0.08, 0.0],
        [0.12, -0.7, 0.0, 0.05],
        [0.08, 0.0, 0.4, 0.11],
        [0.0, 0.05, 0.11, 0.9],
    ])
    eri = np.zeros((norb, norb, norb, norb))
    eri[0, 0, 1, 1] = eri[1, 1, 0, 0] = 0.2
    ecore = 0.03
    selected = [get_hf_determinant(*nelec)]
    selected_result = solve_exact_joint_subspace(selected, h1e, eri, ecore, nelec)

    all_dets = [
        Determinant.from_occ_list(alpha, beta)
        for alpha in combinations(range(norb), nelec[0])
        for beta in combinations(range(norb), nelec[1])
    ]
    full_matrix = build_hamiltonian_matrix(all_dets, norb, h1e, eri, ecore, nelec)
    selected_index = all_dets.index(selected[0])
    full_state = np.zeros(len(all_dets))
    full_state[selected_index] = 1.0
    direct_full_residual = float(np.linalg.norm(full_matrix @ full_state - selected_result.variational_energy * full_state))

    result = evaluate_external_residual(
        selected,
        [1.0],
        selected_result.variational_energy,
        h1e,
        eri,
        ecore,
        nelec,
        projected_residual_norm=selected_result.residual_norm or 0.0,
    )
    assert result.external_candidate_count > 0
    assert np.isclose(result.full_residual_norm, direct_full_residual, atol=1e-12)
    assert np.isclose(result.external_residual_norm, direct_full_residual, atol=1e-12)

def test_external_residual_rejects_invalid_inputs():
    d = get_hf_determinant(2, 2)
    h1e = np.eye(4)
    eri = np.zeros((4, 4, 4, 4))
    with pytest.raises(ValueError, match="coefficient length"):
        evaluate_external_residual([d], [], 0.0, h1e, eri, 0.0, (2, 2))
    with pytest.raises(ValueError, match="projected_residual_norm"):
        evaluate_external_residual([d], [1.0], 0.0, h1e, eri, 0.0, (2, 2), -1.0)

def test_pool_and_preflight():
    pool=build_circuit_pool(); assert len(pool)==8 and all(len(c.graph_edges)==c.two_qubit_gates_before_compilation for c in pool)
    assert all(_is_connected_spatial(c.spatial_graph_edges) for c in pool)
    assert all(len(c.spatial_graph_edges) >= 19 for c in pool)
    assert all(a < 20 and b < 20 or a >= 20 and b >= 20 for c in pool for a,b in c.graph_edges)
    assert [c.source_hash for c in pool] == [c.source_hash for c in build_circuit_pool()]
    p=preflight(); assert p["submitted_jobs"]==0 and p["gate"] == "PASS"
    assert len(p["candidates"]) == 8
    assert all(row["status"] == "compiled" for row in p["candidates"])
    assert all(set(row["shots"]) == {"10", "100", "200"} for row in p["candidates"])

def test_executable_pool_gate_and_hf_preparation_conservation():
    assert verify_number_preserving_gate()
    candidates = build_circuit_pool()
    assert len(candidates) == 8
    for candidate in candidates:
        circuit = build_qiskit_circuit(candidate, measure=False)
        assert circuit.num_qubits == 40 and circuit.num_clbits == 0
        assert sum(1 for instruction in circuit.data if instruction.operation.name == "x") == 30
        assert sum(1 for instruction in circuit.data if instruction.operation.name == "xx_plus_yy") == candidate.two_qubit_gates_before_compilation

def test_nexus_cost_artifact_is_exact_and_fail_closed():
    import json
    with open("results/budget_sqd_2fe2s/helios_syntax_checker_costs.json", encoding="utf-8") as handle:
        payload = json.load(handle)
    assert payload["gate"] == "PASS" and payload["submitted_jobs"] == 0
    assert payload["executed_targets"] == [] and len(payload["candidates"]) == 8
    for row in payload["candidates"]:
        assert row["exact_xxplusyy_check"]["status"] == "pass"
        assert row["particle_number_sector_check"]["status"] == "pass"
        assert row["particle_number_sector_check"]["preserved_sectors"] == ["N_alpha", "N_beta"]
        assert all(row["shots"][str(shots)]["status"] == "ok" for shots in (10, 100, 200))

def test_local_sampling_is_sector_preserving_and_reproducible():
    c=build_circuit_pool()[0]; s=sample_candidate(c, 20, seed=7); a=analyze_samples(s)
    assert a["particle_valid_rate"] == 1.0 and a["sample_count"] == 20
    assert sample_candidate(c, 20, seed=7)["raw_data_hash"] == s["raw_data_hash"]
    assert validate_sample_stream(s)
    s["samples"][0][0] ^= 1
    with pytest.raises(ValueError, match="hash"):
        validate_sample_stream(s)

def test_sample_analysis_reports_support_overlap_and_rank_metrics():
    c=build_circuit_pool()[0]; s=sample_candidate(c, 20, seed=7)
    hf=get_hf_determinant(15,15)
    analysis=analyze_samples(s, classical_sets={"hf":[hf]})
    assert analysis["spin_sector_valid_rate"] == 1.0
    assert analysis["target_spin_sector"] == {"N_alpha":15,"N_beta":15}
    assert sum(analysis["excitation_rank_distribution"].values()) == 20
    assert analysis["support_growth"][-1]["unique_valid"] == analysis["unique_valid_joint_determinants"]
    assert "hf" in analysis["overlap_vs_classical"]
    assert analysis["marginal_energy_gain"] is None

def test_s_core_policy_is_frozen_and_ablations_cannot_select_primary():
    policy=FrozenSCorePolicy()
    assert policy.to_dict()["primary_iterations"] == 1
    assert policy.to_dict()["ablation_iterations"] == [3]
    with pytest.raises(ValueError, match="exactly one"):
        FrozenSCorePolicy(primary_iterations=2).validate()
    with pytest.raises(ValueError, match="greater than one"):
        FrozenSCorePolicy(ablation_iterations=(1,)).validate()

def test_local_givens_mixes_occupied_virtual_pair():
    state = _apply_givens({1: 1.0 + 0.0j}, 0, 1, 0.4)
    assert len(state) == 2 and abs(state[2]) > 1e-12

def test_augmentation_exact_cardinality():
    a=[get_hf_determinant(2,2)]; c=[Determinant.from_occ_list([0,2],[0,1]),Determinant.from_occ_list([0,1],[0,2])]
    assert len(augment(a,c,2))==2

def test_primary_augmentation_reports_support_shortfall_without_fallback():
    a=[get_hf_determinant(2,2)]
    candidate=Determinant.from_occ_list([0,2],[0,1])
    selection=select_novel(a,[candidate],2,proposal_source="test",mode="strict")
    assert selection.status == "support_shortfall"
    assert selection.available_novel == 1 and selection.returned_r == 1
    with pytest.raises(ValueError, match="shortfall"):
        augment(a,[candidate],2)
    diagnostic=select_novel(a,[candidate],2,proposal_source="test",mode="diagnostic_with_fallback",fallback=[Determinant.from_occ_list([0,1],[0,2])])
    assert diagnostic.status == "diagnostic_with_fallback" and diagnostic.fallback_used

def test_block2_csf_artifact_proposal_adapters():
    kwargs = dict(norb=20, nelec=(15, 15), h1e=np.zeros((20, 20)), eri=np.zeros((20, 20, 20, 20)), ecore=0.0, k_max=20, bond_dimension=32)
    topk = generate_dmrg_topk_proposals(**kwargs)
    sampled = generate_dmrg_sampled_proposals(**kwargs, num_samples=200, seed=7)
    hf = get_hf_determinant(15, 15)
    assert topk.returned_k == 20 and topk.reference_included and topk.items[0].determinant == hf
    assert sampled.returned_k == 20 and sampled.reference_included and sampled.items[0].determinant == hf
    assert not topk.converged and any("measured CSF" in w for w in topk.warnings)
    assert len(topk.determinant_hash) == 64 and "numpy" in topk.software_versions
    assert topk.determinants[0] == hf and topk.score_definition == "dmrg_abs_csf_coefficient"

def test_shci_missing_backend_is_structured(monkeypatch):
    from chemistry.budget_sqd import matched_proposal_baselines as baselines
    monkeypatch.setattr(baselines.importlib.util, "find_spec", lambda name: None)
    result=baselines.generate_shci_proposals(4,(2,2),np.zeros((4,4)),np.zeros((4,4,4,4)),0.0,5,1e-4)
    assert result.status == "backend_unavailable" and result.returned_k == 0

def test_cudaq_gpu_sample_artifact_schema():
    import json
    with open("results/budget_sqd_2fe2s/cuda_environment.json", encoding="utf-8") as handle:
        cuda_environment = json.load(handle)
    assert cuda_environment["pip_check"] == "pass"
    with open("results/budget_sqd_2fe2s/cudaq_environment.json", encoding="utf-8") as handle:
        environment = json.load(handle)
    assert environment["smoke"] == "pass" and environment["target"] == "nvidia"
    assert environment["package_versions"]["cudaq"] == "0.15.0"
    with open("results/budget_sqd_2fe2s/cudaq_local_sampling.json", encoding="utf-8") as handle:
        payload = json.load(handle)
    assert payload["submission"] is False and len(payload["records"]) == 8
    for record in payload["records"]:
        assert record["backend_type"] == "local_gpu" and record["shots"] == 10
        assert validate_sample_stream(record["sample_stream"])
        assert record["analysis"]["particle_valid_rate"] == 1.0

def test_classical_statistics_and_overlap_artifacts():
    import json
    with open("results/budget_sqd_2fe2s/classical_ek_statistics.json", encoding="utf-8") as handle:
        statistics = json.load(handle)
    with open("results/budget_sqd_2fe2s/determinant_overlap.json", encoding="utf-8") as handle:
        overlap = json.load(handle)
    assert statistics and "100" in overlap
    methods = overlap["100"]["methods"]
    matrix = overlap["100"]["jaccard"]
    assert len(methods) >= 6 and len(matrix) == len(methods)
    assert all(len(row) == len(methods) for row in matrix)
    assert all(abs(matrix[i][i] - 1.0) < 1e-12 for i in range(len(methods)))

def test_curve_resource_metadata_is_structural_and_provenance_labelled():
    import csv
    with open("results/budget_sqd_2fe2s/classical_ek_curves.csv", newline="", encoding="utf-8") as handle:
        rows=list(csv.DictReader(handle))
    assert len(rows) == 322
    assert all(int(row["structural_nonzero_count"]) >= int(row["K"]) for row in rows)
    assert {row["resource_metadata_source"] for row in rows} == {"frozen_proposal_structural_connectivity_refresh"}
    assert all("nonzero_count" not in row or row["nonzero_count"] == "" for row in rows)

def test_ccsd_diagnostic_is_not_promoted():
    import json
    with open("results/budget_sqd_2fe2s/ccsd_diagnostic.json", encoding="utf-8") as handle:
        diagnostic = json.load(handle)
    assert diagnostic["requested_K"] == 2000
    assert diagnostic["returned_K"] == 2000
    assert diagnostic["converged"] is False
    assert any("did not converge" in warning for warning in diagnostic["warnings"])

def test_completion_audit_has_explicit_boundaries():
    import json
    with open("results/budget_sqd_2fe2s/completion_audit.json", encoding="utf-8") as handle:
        audit = json.load(handle)
    requirements = {item["id"]: item for item in audit["requirements"]}
    assert requirements["exact_joint_solver"]["status"] == "complete"
    assert requirements["helios_compile_cost"]["status"] == "complete"
    assert requirements["hardware_safety"]["status"] == "complete_with_submission_blocked"

def test_result_package_validation_artifact():
    import json
    with open("results/budget_sqd_2fe2s/result_package_validation.json", encoding="utf-8") as handle:
        result = json.load(handle)
    assert result["status"] == "pass"
    assert result["checked"]["curve_rows"] == 322
    assert result["checked"]["circuit_candidates"] == 8
    with open("results/budget_sqd_2fe2s/completion_status.json", encoding="utf-8") as handle:
        status = json.load(handle)
    assert status["validation_branch"] == "codex/budget-sqd-2fe2s-final-validation"
    assert status["immutable_pilot_commit"] == "08f136ca5a38e0a07897fbffcd6cd8270dcd64c0"

def test_canonical_orbital_provenance_hashes():
    import json
    with open("results/budget_sqd_2fe2s/system_manifest.json", encoding="utf-8") as handle:
        manifest = json.load(handle)
    orbital = manifest["orbital_basis"]
    assert orbital["mo_coeff_sha256"] == "9a92207b335b65a46729fac3bee0fb363a5489e1251fb59cdabd52bd87c3c019"
    assert orbital["ordering_sha256"] == "bc5e474c66113c1b6bd0c58f01f4f4142bf3ed7cd6f2032a34f27831d723085f"
    assert manifest["software"]["packages"]["pyscf"] != "unavailable"
    assert manifest["software"]["packages"]["cudaq"] != "unavailable"
    assert manifest["reference"]["source"] == "canonical NPZ field e_tracker_hci"
    assert manifest["reference"]["energy_Eh"] == -116.605425
    assert "not exact FCI" in manifest["reference"]["label"]
    assert "independently unconstrained" in manifest["reference"]["convergence_status"]

def test_hardware_safety_requires_explicit_approval(tmp_path):
    valid_hash = "a" * 64
    with pytest.raises(RuntimeError, match="approval"):
        check_submission_safety(submit=True,target="Helios-1",protocol_hash=valid_hash,system_hash=valid_hash,circuit_hash=valid_hash,predicted_hqc=1,campaign_hqc=1,max_job_hqc=1000,pending_manifest=tmp_path/"pending.json",approval_file=tmp_path/"missing")
    with pytest.raises(RuntimeError, match="safety gate"):
        check_submission_safety(submit=True,target="Helios-1",protocol_hash="p",system_hash=valid_hash,circuit_hash=valid_hash,predicted_hqc=1,campaign_hqc=1,max_job_hqc=1000,pending_manifest=tmp_path/"pending.json",approval_file=tmp_path/"missing")
    limited = check_submission_safety(submit=False,target=None,protocol_hash=valid_hash,system_hash=valid_hash,circuit_hash=valid_hash,predicted_hqc=6,campaign_hqc=6,max_job_hqc=1000,campaign_cap_hqc=5,pending_manifest=tmp_path/"pending.json",approval_file=tmp_path/"missing")
    assert limited["checks"]["campaign_hqc_within_cap"] is False
    dry=check_submission_safety(submit=False,target=None,protocol_hash="",system_hash="",circuit_hash="",predicted_hqc=1,campaign_hqc=1,max_job_hqc=1000,pending_manifest=tmp_path/"pending.json",approval_file=tmp_path/"missing")
    assert dry["submit"] is False

def test_historical_helios_helpers_are_fail_closed():
    import subprocess, sys
    for script in (
        "scripts/validation/run_helios_1e_campaign.py",
        "scripts/validation/run_helios_1e_finalists.py",
        "scripts/validation/run_helios_1e_replication.py",
    ):
        result = subprocess.run([sys.executable, script, "--execute"], capture_output=True, text=True)
        assert result.returncode != 0
        assert "submission disabled" in (result.stdout + result.stderr)

def test_phase2_authorization_and_budget_gates():
    from chemistry.budget_sqd.phase2_protocol import load_authorization, validate_cost, job_identity
    auth = load_authorization()
    assert auth["target"] == "Helios-1E" and auth["physical_execution_allowed"] is False
    assert len(job_identity("candidate", "replication", 100, "independent-01")) == 64
    with pytest.raises(RuntimeError, match="confidence"):
        validate_cost(10.0, 94.9, 0.0)
    with pytest.raises(RuntimeError, match="per-job"):
        validate_cost(150.01, 95.0, 0.0)
    with pytest.raises(RuntimeError, match="2500"):
        validate_cost(1.0, 95.0, 2500.0)

def test_fixed_budget_selection_enforces_exact_anchor_and_cardinality():
    from chemistry.budget_sqd.determinants import Determinant
    from chemistry.budget_sqd.fixed_budget import build_fixed_budget_augmentation
    anchor = [Determinant(i, i) for i in range(10)]
    proposals = [anchor[0], Determinant(20, 20), Determinant(21, 21), Determinant(22, 22)]
    result = build_fixed_budget_augmentation(K=5, r=2, anchor_ordering=anchor, proposal_ordering=proposals)
    assert result.status == "ok"
    assert result.anchor_size == 3 and result.returned_r == 2
    assert result.final_cardinality == 5 and len(set(result.final)) == 5
    assert result.fallback_used is False and result.support_source_is_explicit is True

def test_fixed_budget_support_shortfall_is_explicit():
    from chemistry.budget_sqd.determinants import Determinant
    from chemistry.budget_sqd.fixed_budget import build_fixed_budget_augmentation
    result = build_fixed_budget_augmentation(K=5, r=2, anchor_ordering=[Determinant(i, i) for i in range(3)], proposal_ordering=[])
    assert result.status == "support_shortfall" and result.returned_r == 0

def test_quantum_frequency_ordering_uses_first_seen_ties_not_lexical_order():
    import numpy as np
    from chemistry.budget_sqd.determinants import Determinant
    from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
    first = Determinant(3, 3).to_bool_array(3)
    second = Determinant(5, 5).to_bool_array(3)
    samples = np.asarray([second, first, second, first], dtype=bool)
    ordering, metadata = rank_quantum_samples(samples, nelec=(2, 2))
    assert ordering == [Determinant(5, 5), Determinant(3, 3)]
    assert metadata["frequency_ordering"].startswith("frequency_descending")

def test_fixed_budget_row_rejects_expanded_space_and_missing_comparator():
    from chemistry.budget_sqd.fixed_budget import validate_fixed_budget_row
    row = {"K": 100, "r": 10, "anchor_size": 99, "returned_r": 10, "final_cardinality": 109,
           "unique_final_determinants": 109, "fallback_used": False, "support_source_is_explicit": True}
    with pytest.raises(ValueError, match="final_cardinality"):
        validate_fixed_budget_row(row)

def test_local_promotion_and_emulator_boundaries_are_explicit():
    import json
    with open("results/budget_sqd_2fe2s/local_screening_results.json", encoding="utf-8") as handle:
        screening=json.load(handle)
    assert len([row for row in screening["promotion_gates"] if row["passed"]]) >= 2
    with open("results/budget_sqd_2fe2s/emulator_budget_ledger.json", encoding="utf-8") as handle:
        ledger=json.load(handle)
    assert ledger["target"] == "Helios-1E" and ledger["cumulative_predicted_hqc"] <= 250
    with open("results/budget_sqd_2fe2s/emulator_replication.json", encoding="utf-8") as handle:
        replication=json.load(handle)
    assert replication["identical_hugr"] is True and replication["retuning"] is False

def test_phase3_authorization_and_package_gates():
    from chemistry.budget_sqd.phase3_protocol import load_authorization, validate_cost
    auth = load_authorization()
    assert auth["target"] == "Helios-1E" and auth["physical_execution_allowed"] is False
    with pytest.raises(RuntimeError, match="confidence"):
        validate_cost(10.0, 94.9, 0.0)
    with pytest.raises(RuntimeError, match="1250"):
        validate_cost(10.0, 95.0, 1245.0)
    import json
    with open("results/budget_sqd_2fe2s/phase3_result_package_validation.json", encoding="utf-8") as handle:
        assert json.load(handle)["status"] == "pass"

def test_claim_ledger_and_outcome_are_qualified():
    claim = open("results/budget_sqd_2fe2s/CLAIM_LEDGER.md", encoding="utf-8").read()
    report = open("results/budget_sqd_2fe2s/FINAL_REPORT.md", encoding="utf-8").read()
    assert "superseded_by_fixed_budget_reanalysis" in claim
    assert "unsupported" in claim
    assert "REPRODUCIBLE_CANDIDATE_SPECIFIC_SUPPORT_WITHOUT_CHEMISTRY_DESIGN_ATTRIBUTION" in report
