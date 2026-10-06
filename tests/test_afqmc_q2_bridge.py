import json
from pathlib import Path
import h5py
import numpy as np
import pytest
from chemistry.fulqrum_bridge.bridge import load_frozen_problem
from chemistry.afqmc_bridge.hamiltonian import HAMILTONIAN_SHA256, factorize_pyscf_eri, make_ipie_hamiltonian
from chemistry.afqmc_bridge.trials import make_particle_hole_trial, make_wfn, occupations, support_hash
from chemistry.afqmc_bridge.analysis import parse_ipie_estimates, blocking_summary, combine_seed_summaries
from chemistry.budget_sqd.determinants import Determinant

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"results/afqmc_q2_2fe2s"

@pytest.fixture(scope="module")
def problem():
    return load_frozen_problem(ROOT)

def _trial_data(family,k):
    return json.loads((OUT/"inputs"/f"trial_{family}_k{k}.json").read_text())

def test_frozen_hamiltonian_hash_and_sector(problem):
    assert problem.hamiltonian_sha256==HAMILTONIAN_SHA256
    assert (problem.norb,problem.nelec)==(20,(15,15))

def test_cholesky_reconstruction(problem):
    chol,info=factorize_pyscf_eri(problem.eri,1e-11)
    assert chol.shape==(400,info["nchol"])
    assert info["reconstruction_max_abs"]<2e-12
    assert info["reconstruction_frobenius"]<2e-12

def test_ipie_system_dimensions_and_core_energy(problem):
    system,ham,chol,info=make_ipie_hamiltonian(problem)
    assert (system.nup,system.ndown,ham.nbasis)==(15,15,20)
    assert ham.ecore==problem.ecore
    assert info["nchol"]==210

def test_determinant_to_alpha_beta_occupations():
    d=Determinant(alpha=0b0101,beta=0b1010)
    a,b=occupations(d,4)
    assert a.tolist()==[0,2]
    assert b.tolist()==[1,3]

def test_alpha_beta_particle_numbers(problem):
    d=Determinant((1<<15)-1,(1<<15)-1)
    a,b=occupations(d,problem.norb)
    assert (len(a),len(b))==problem.nelec

def test_multideterminant_coefficients_must_be_normalized():
    det=Determinant((1<<15)-1,(1<<15)-1)
    with pytest.raises(ValueError,match="norm"):
        make_wfn([det],[0.5],20,(15,15))

def test_parent_trial_support_hashes():
    for family,k in [("reoptimized_topK",1),("reoptimized_topK",10),("reoptimized_topK",100),("reoptimized_topK",1000),("truncated_parent",10),("truncated_parent",100),("truncated_parent",500),("truncated_parent",1000)]:
        data=_trial_data(family,k);dets=[Determinant(int(x["alpha"]),int(x["beta"])) for x in data["determinants"]]
        assert len(dets)==k and len(set(dets))==k
        assert support_hash(dets)==data["support_sha256"]

def test_actual_ipie_loaded_count_is_requested(problem):
    system,ham,_,_=make_ipie_hamiltonian(problem)
    for k in (1,10,100):
        d=_trial_data("reoptimized_topK",k);dets=[Determinant(int(x["alpha"]),int(x["beta"])) for x in d["determinants"]]
        trial,record=make_particle_hole_trial(dets,d["coefficients"],20,(15,15),k)
        assert trial.num_dets==k
        assert trial.num_dets_for_props==k
        assert record["ndets_density_mean_field"]==k
        assert record["num_det_chunks"]==1

def test_trial_energy_parity_gate_passed():
    r=json.loads((OUT/"validation/trial_parity.json").read_text())
    assert r["status"]=="PASS"
    assert len(r["entries"])==11
    assert max(x["absolute_difference_Eh"] for x in r["entries"])<1e-8
    assert all(x["actual_ndets"]==x["requested_ndets"] for x in r["entries"])

def test_deterministic_determinant_diagonal_energy_parity(problem):
    from chemistry.afqmc_bridge.trials import ipie_variational_energy
    from chemistry.budget_sqd.dynamic_sci import joint_matrix_element
    _,ham,_,_=make_ipie_hamiltonian(problem)
    system=__import__("ipie.systems.generic",fromlist=["Generic"]).Generic(problem.nelec)
    for i in (0,7,31,99,251,499,749,999):
        d=problem.core[i]
        e,_,_=ipie_variational_energy(system,ham,[d],[1.0],problem.norb)
        ref=joint_matrix_element(d,d,problem.norb,problem.h1e,problem.eri,problem.ecore)
        assert abs(e-ref)<1e-8

def test_k1_ipie_energy_matches_trusted(problem):
    from chemistry.afqmc_bridge.trials import ipie_variational_energy
    _,ham,_,_=make_ipie_hamiltonian(problem);d=_trial_data("reoptimized_topK",1)
    dets=[Determinant(int(x["alpha"]),int(x["beta"])) for x in d["determinants"]]
    e,_,_=ipie_variational_energy(__import__("ipie.systems.generic",fromlist=["Generic"]).Generic(problem.nelec),ham,dets,d["coefficients"],20)
    q=json.loads((OUT/"trial_quality.json").read_text())
    expected=next(x["E_var_Eh"] for x in q["trials"] if x["family"]=="reoptimized_topK" and x["K"]==1)
    assert abs(e-expected)<1e-8

def test_preparation_never_reads_phase_b_or_reference():
    src=(ROOT/"scripts/afqmc_q2/build_2fe2s_afqmc_inputs.py").read_text()
    assert "phase_B" not in src and "full_cas_vector" not in src
    assert "posthoc_delta_reference" not in src and "Eref" not in src

def test_preflight_seed_is_recorded_and_reproducible():
    files=list((OUT/"preflight_cost").rglob("completed.json"))
    assert len(files)>=2
    for f in files:
        r=json.loads(f.read_text())
        assert r["seed"] in (701,702,17001)
        assert r["requested_ndets"]==r["actual_ndets"]
        assert r["estimator_sha256"]

def test_ipie_hdf5_parser_uses_only_recorded_rows(tmp_path):
    p=tmp_path/"est.h5"
    with h5py.File(p,"w") as f:
        g=f.create_group("block_size_1");data=g.create_group("data");rows=np.zeros((1000,8),dtype=np.complex128)
        rows[:3,5]=[-1.0,-1.1,-1.2];data.create_dataset("000000000",data=rows)
        mb=g.create_group("max_block");mb.create_dataset("0",data=2)
        names=g.create_group("names");names.create_dataset("energy",data=np.bytes_("ENumer EDenom ETotal E1Body E2Body"))
        off=g.create_group("offset");off.create_dataset("energy",data=3)
    r=parse_ipie_estimates(p)
    assert r[0]["recorded_rows"]==3
    assert r[0]["energy_Eh"]==[-1.0,-1.1,-1.2]

def test_blocking_and_independent_seed_combination():
    x=np.sin(np.arange(100)*0.2)+np.arange(100)*1e-4
    s=blocking_summary(x,discard_blocks=10)
    assert s["n_samples"]==90 and s["n_blocks"]>=2 and np.isfinite(s["se_Eh"])
    c=combine_seed_summaries([s,s])
    assert c["n_seeds"]==2 and c["combined_se_Eh"]>=0

def test_smoke_run_and_restart_boundary_recorded():
    r=json.loads((OUT/"smoke/completed.json").read_text())
    assert r["status"]=="PASS" and r["all_numeric_estimators_finite"]
    assert r["recorded_estimator_rows"]==11
    assert "run-unit boundary" in r["native_restart_support"]

def test_walker_gate_does_not_default_to_1024_when_unstable_or_incomplete():
    from scripts.afqmc_q2.analyze_q2_preflight import walker_stability_decision
    incomplete=[{"K":1,"walkers_low":512,"walkers_high":1024,"consistent":True}]
    d=walker_stability_decision(incomplete)
    assert d["status"]=="NO_WALKER_COUNT_MEETS_NEIGHBOR_STABILITY"
    assert d["minimum_walker_count_meeting_neighbor_stability"] is None
    pairs=[(1,256,512),(100,256,512),(1,512,1024),(100,512,1024)]
    stable=[{"K":k,"walkers_low":lo,"walkers_high":hi,"consistent":True} for k,lo,hi in pairs]
    assert walker_stability_decision(stable)["minimum_walker_count_meeting_neighbor_stability"]==256
    stable[-1]["consistent"]=False
    d=walker_stability_decision(stable)
    assert d["status"]=="WALKER_STABLE"
    assert d["minimum_walker_count_meeting_neighbor_stability"]==256
    stable[0]["consistent"]=False
    stable[1]["consistent"]=False
    stable[-1]["consistent"]=True
    d=walker_stability_decision(stable)
    assert d["status"]=="WALKER_STABLE"
    assert d["minimum_walker_count_meeting_neighbor_stability"]==1024
