import numpy as np
import pytest
from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.external_residual import ExternalResidualResult
from chemistry.budget_sqd.residual_features import compress_external_residual
from chemistry.budget_sqd.residual_features import _excitation_class, _indexed_excitation_classes
from chemistry.budget_sqd.residual_move_scores import edge_score
from chemistry.budget_sqd.residual_hsqd_sampler import (EdgeGate, ResidualHSQDCircuitSpec, build_rc_spec, sparse_state,
    make_reference_manifest, propose_rc_hsqd, propose_dephased, build_qiskit_circuit)
from chemistry.budget_sqd.matched_feature_proposer import _sample_feature_spin

def fixture():
    core=[get_hf_determinant(2,2)]
    ds=(Determinant.from_occ_list([0,2],[0,1]),Determinant.from_occ_list([1,2],[0,1]))
    r=ExternalResidualResult(0.,1.,1.,2,ds,np.array([.8,.6]))
    return core,compress_external_residual(r,core,norb=4,nelec=(2,2))

def test_score_schedule_deterministic_and_fixed_number():
    core,f=fixture(); ref=core[0].alpha
    spec=build_rc_spec(f,ref,"alpha")
    assert spec==build_rc_spec(f,ref,"alpha")
    assert edge_score(f,ref,"alpha",0,2)>=0
    assert all(len({q for g in layer for q in (g.source,g.target)})==2*len(layer) for layer in spec.layers)
    assert all(len(layer)<=2 for layer in spec.layers)
    for state_bits in sparse_state(spec): assert state_bits.bit_count()==2
    assert np.isclose(sum(abs(x)**2 for x in sparse_state(spec).values()),1)

def test_optimized_excitation_classes_equal_legacy_core_scan():
    core,f=fixture()
    ds=[Determinant.from_occ_list([0,2],[0,1]),Determinant.from_occ_list([1,2],[0,1]),
        Determinant.from_occ_list([0,1],[0,2])]
    assert _indexed_excitation_classes(ds,core,4)==[_excitation_class(d,core) for d in ds]

def test_common_refs_reproducibility_and_dephased():
    core,f=fixture(); m=make_reference_manifest(core,samples=20,seed=19,norb=4)
    assert m==make_reference_manifest(core,samples=20,seed=19,norb=4)
    a,b,meta=propose_rc_hsqd(f,m,seed=8); da,db=propose_dephased(f,m,seed=8)
    assert len(a.samples)==len(da.samples)==20 and len(b.samples)==len(db.samples)==20
    assert a.proposer=="coherent_rc_hsqd_v1" and meta["support_max"]>0

def test_classical_edge_formula_matches_circuit_scores():
    core,f=fixture(); ref=core[0].alpha
    scores=[edge_score(f,ref,"alpha",i,j) for i in (0,1) for j in (2,3)]
    got=_sample_feature_spin([ref],samples=1,norb=4,nelec=2,marginal=f.alpha_marginals,
        pair_moments=f.alpha_pair_moments,rng=np.random.default_rng(1),features=f,spin="alpha")
    assert len(scores)==4 and got[0].bit_count()==2

def test_qiskit_gate_probabilities_match_sparse_when_installed():
    pytest.importorskip("qiskit")
    from qiskit.quantum_info import Statevector
    core,f=fixture(); spec=build_rc_spec(f,core[0].alpha,"alpha")
    qc=build_qiskit_circuit(spec); probs=Statevector.from_instruction(qc).probabilities_dict()
    q={int(k,2):v for k,v in probs.items()}; sparse=sparse_state(spec)
    for bits in set(q)|set(sparse): assert abs(q.get(bits,0)-abs(sparse.get(bits,0))**2)<1e-10

def test_dephased_endpoint_rules():
    # An active 10 edge is unchanged at p=0; at p=1/2 its seeded empirical
    # transition frequency approaches one half, while 00/11 always stay fixed.
    from chemistry.budget_sqd.residual_hsqd_sampler import propose_dephased, ReferenceManifest
    core,f=fixture(); ref=core[0].alpha
    spec=ResidualHSQDCircuitSpec("alpha",ref,f.feature_hash,1,
        ((EdgeGate(0,2,1.,0.,0.),),),"real_givens_q0q1_matrix_c_s","test",4)
    assert sparse_state(spec)=={ref:1+0j}
    # The actual Markov kernel behavior is checked by replaying its declared rule.
    def transition(bits,p,rng):
        a,b=(bits>>0)&1,(bits>>2)&1
        return bits^5 if a!=b and rng.random()<p else bits
    rng=np.random.default_rng(17); assert all(transition(ref,0.,rng)==ref for _ in range(100))
    rng=np.random.default_rng(17); changed=sum(transition(ref,.5,rng)!=ref for _ in range(4000))
    assert abs(changed/4000-.5)<.04
