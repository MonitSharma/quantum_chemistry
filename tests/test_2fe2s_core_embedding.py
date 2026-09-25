import numpy as np
from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.dynamic_sci import joint_matrix_element
from chemistry.embedding.core_hamiltonian import (
    classify_oracle_gate, embed_core_determinant, embedding_phase,
    en_importance, environment_transfer_candidates, frozen_environment_integrals,
    inverse_permutation, site_matrix_to_canonical, single_orbital_entropy,
    single_orbital_probabilities, variational_sanity,
)

def _symmetric_eri(n,seed=4):
    rng=np.random.default_rng(seed); pairs=[(p,q) for p in range(n) for q in range(p,n)]
    index={pair:i for i,pair in enumerate(pairs)}; v=rng.normal(scale=.02,size=(len(pairs),len(pairs)))
    v=(v+v.T)/2; g=np.zeros((n,n,n,n))
    def ix(p,q): return index[(min(p,q),max(p,q))]
    for p in range(n):
      for q in range(n):
       for r in range(n):
        for s in range(n): g[p,q,r,s]=v[ix(p,q),ix(r,s)]
    return g

def test_orbital_order_round_trip():
    p=[2,0,3,1]; a=np.arange(16).reshape(4,4); c=site_matrix_to_canonical(a,p)
    assert np.array_equal(c[np.ix_(p,p)],a)
    assert inverse_permutation(p)==[1,3,0,2]

def test_entropy_probabilities_and_limits():
    assert np.allclose(single_orbital_probabilities(0,0),(1,0,0,0))
    assert np.allclose(single_orbital_probabilities(2,1),(0,0,0,1))
    assert abs(single_orbital_entropy(0,0))<1e-14
    assert abs(single_orbital_entropy(2,1))<1e-14
    assert abs(single_orbital_entropy(1,0)-np.log(2))<1e-14
    assert abs(single_orbital_entropy(1,0.25)-np.log(4))<1e-14

def test_core_hamiltonian_diagonal_equivalence():
    n=4; rng=np.random.default_rng(13); h=rng.normal(scale=.1,size=(n,n)); h=(h+h.T)/2
    g=_symmetric_eri(n); core=[0,2]; env=[1]
    hc,gc,ec=frozen_environment_integrals(h,g,-.7,core,env)
    for a,b in [(1,1),(2,1),(1,2),(2,2)]:
        dc=Determinant(a,b); df=embed_core_determinant(dc,core,env,n)
        assert abs(joint_matrix_element(df,df,n,h,g,-.7)-joint_matrix_element(dc,dc,len(core),hc,gc,ec))<1e-12

def test_core_hamiltonian_off_diagonal_equivalence_with_embedding_phase():
    n=4; rng=np.random.default_rng(19); h=rng.normal(scale=.1,size=(n,n)); h=(h+h.T)/2
    g=_symmetric_eri(n,20); core=[0,2]; env=[1]
    hc,gc,ec=frozen_environment_integrals(h,g,-.2,core,env)
    pairs=[(Determinant(1,1),Determinant(2,1)),(Determinant(1,1),Determinant(2,2))]
    for ci,cj in pairs:
        fi=embed_core_determinant(ci,core,env,n); fj=embed_core_determinant(cj,core,env,n)
        full=joint_matrix_element(fi,fj,n,h,g,-.2)
        reduced=joint_matrix_element(ci,cj,len(core),hc,gc,ec)
        reduced*=embedding_phase(ci,core,env)*embedding_phase(cj,core,env)
        assert abs(full-reduced)<1e-12

def test_embedding_electron_counts():
    c=Determinant(1,2); f=embed_core_determinant(c,[0,3],[1],5)
    assert f.alpha.bit_count()==2 and f.beta.bit_count()==2
    assert f.alpha==(1<<0)|(1<<1) and f.beta==(1<<1)|(1<<3)

def test_ct1_ct2_counts_sector_and_deduplication():
    base=embed_core_determinant(Determinant(1,2),[0,1],[2],4) # frozen environment filled
    ct1=environment_transfer_candidates(base,[0,1],[2],4,1)
    ct2=environment_transfer_candidates(base,[0,1],[2],4,2)
    assert len(ct1)==2 and ct1<=ct2
    assert len(ct2)==3 and len(set(ct2))==len(ct2)
    assert all(d.alpha.bit_count()==2 and d.beta.bit_count()==2 for d in ct2)
    assert sum((d.alpha^base.alpha).bit_count()+(d.beta^base.beta).bit_count()==4 for d in ct2)==1

def test_deterministic_en_ranking_intruders_first():
    a,b=Determinant(1,1),Determinant(2,1)
    rows=[(b,.2,-1.0),(a,.1,0.5),(Determinant(4,1),.4,.7)]
    x=en_importance(.1,.5,0)
    assert abs(x-.02)<1e-14
    r1=en_importance(.2,-1,0)
    assert np.isinf(r1)
    ranked1=__import__("chemistry.embedding.core_hamiltonian",fromlist=["rank_en_candidates"]).rank_en_candidates(rows,0,2)
    ranked2=__import__("chemistry.embedding.core_hamiltonian",fromlist=["rank_en_candidates"]).rank_en_candidates(rows,0,2)
    assert ranked1==ranked2 and ranked1[0][0]==float("inf")

def test_variational_sanity_and_oracle_gate():
    assert variational_sanity(-1.0,-1.0)
    assert not variational_sanity(-1.000001,-1.0)
    row={"status":"COMPLETE","n_core":10,"K_total":20,"energy_eh":-116.605,
         "replay_passed":True,"hamiltonian_hash_ok":True,"sector_ok":True,"variational_ok":True}
    assert classify_oracle_gate([row],True,True)["gate"]=="GO"
    assert classify_oracle_gate([row],False,True)["gate"]=="NO_GO"
    assert classify_oracle_gate([],True,True)["gate"]=="NO_GO"


def test_sparse_selected_solver_matches_dense():
    from chemistry.budget_sqd.fixed_subspace_solver import solve_exact_joint_subspace
    n=4; rng=np.random.default_rng(71); h=rng.normal(scale=.1,size=(n,n)); h=(h+h.T)/2
    g=_symmetric_eri(n,72); basis=[Determinant(a,b) for a in (1,2) for b in (1,2)]
    dense=solve_exact_joint_subspace(basis,h,g,-.4,(1,1),tolerance=1e-9,dense_limit=20)
    sparse=solve_exact_joint_subspace(basis,h,g,-.4,(1,1),tolerance=1e-9,dense_limit=1)
    assert abs(dense.variational_energy-sparse.variational_energy)<1e-10
    assert sparse.residual_norm<1e-9 and sparse.converged
    from chemistry.budget_sqd.dynamic_sci import build_sparse_hamiltonian
    serial,_=build_sparse_hamiltonian(basis,n,h,g,-.4,(1,1),workers=1)
    parallel,_=build_sparse_hamiltonian(basis,n,h,g,-.4,(1,1),workers=2)
    assert np.allclose(serial.toarray(),parallel.toarray(),atol=1e-13)

def test_target_filtered_candidate_scoring_is_deterministic_parallel():
    from chemistry.budget_sqd.dynamic_sci import generate_candidate_partials, iter_connected_excitations
    from chemistry.budget_sqd.dynamic_sci import joint_matrix_element as h_element
    n=4; rng=np.random.default_rng(81); h=rng.normal(scale=.1,size=(n,n)); h=(h+h.T)/2
    g=_symmetric_eri(n,82); sources=[(0,Determinant(3,3),.7),(1,Determinant(5,3),-.2)]
    targets=set()
    for _,det,_ in sources:
        targets.update(ex.target for ex in iter_connected_excitations(det,n))
    serial,stats1=generate_candidate_partials(sources,n,h,g,-.3,workers=1,targets=targets)
    parallel,stats2=generate_candidate_partials(sources,n,h,g,-.3,workers=2,targets=targets)
    expected={}
    for _,det,c in sources:
        for ex in iter_connected_excitations(det,n):
            if ex.target in targets:
                expected[ex.target]=expected.get(ex.target,0.)+h_element(det,ex.target,n,h,g,-.3)*c
    assert {d:v[1] for d,v in serial.items()}==expected
    assert {d:v[1] for d,v in parallel.items()}==expected
    assert stats1["generated"]==stats2["generated"]
