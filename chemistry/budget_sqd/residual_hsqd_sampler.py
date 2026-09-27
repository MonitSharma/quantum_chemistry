"""Offline sparse RC-HSQD-v1 proposer and matched stochastic controls.

Only aggregate ResidualFeatureArtifact data enter topology/angles.  Spin sectors
are simulated independently in their fixed-particle-number sparse basis.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict
import hashlib, json, time
from collections import Counter
from typing import Sequence
import numpy as np
from .residual_features import ResidualFeatureArtifact
from .residual_move_scores import edge_score
from .half_space import SpinString
from .half_space_decoder import SpinSampleStream
from .local_sampling import _apply_givens

@dataclass(frozen=True)
class ReferenceManifest:
    seed: int
    core_hash: str
    policy: str
    alpha: tuple[int, ...]
    beta: tuple[int, ...]
    manifest_hash: str

def make_reference_manifest(core: Sequence, *, samples: int, seed: int, norb: int) -> ReferenceManifest:
    if samples < 0 or not core: raise ValueError("nonempty core and nonnegative samples required")
    ss=np.random.SeedSequence(seed); a,b=ss.spawn(2)
    def refs(spin, rng):
        vals=tuple(dict.fromkeys(getattr(d,spin) for d in core))
        return tuple(int(vals[int(rng.integers(len(vals)))]) for _ in range(samples))
    aa=refs("alpha",np.random.default_rng(a)); bb=refs("beta",np.random.default_rng(b))
    from .determinants import hash_determinant_set
    ch=hash_determinant_set(core); policy="uniform_unique_core_spin_strings_with_replacement_v1"
    payload={"seed":seed,"core_hash":ch,"policy":policy,"alpha":aa,"beta":bb,"norb":norb}
    h=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(",",":" )).encode()).hexdigest()
    return ReferenceManifest(seed,ch,policy,aa,bb,h)

@dataclass(frozen=True)
class EdgeGate:
    source: int
    target: int
    score: float
    probability: float
    theta: float
@dataclass(frozen=True)
class ResidualHSQDCircuitSpec:
    spin: str
    reference_bits: int
    feature_hash: str
    layer_count: int
    layers: tuple[tuple[EdgeGate,...],...]
    gate_convention: str
    source_config_hash: str
    norb: int
    status: str="ready"
    @property
    def gate_count(self): return sum(map(len,self.layers))
    def to_dict(self): return {**asdict(self),"gate_count":self.gate_count}

def _candidates(features,ref,spin):
    return sorted(((edge_score(features,ref,spin,i,j),i,j) for i in range(features.norb)
        if ref>>i&1 for j in range(features.norb) if not ref>>j&1),key=lambda x:(-x[0],x[1],x[2]))

def build_rc_spec(features: ResidualFeatureArtifact, reference_bits: int, spin: str, *, layers: int=2) -> ResidualHSQDCircuitSpec:
    if not isinstance(features,ResidualFeatureArtifact): raise TypeError("features must be aggregate ResidualFeatureArtifact")
    if spin not in {"alpha","beta"}: raise ValueError("spin must be alpha or beta")
    n=features.norb; ne=features.nelec[0 if spin=="alpha" else 1]; SpinString(reference_bits).validate(n,ne)
    candidates=_candidates(features,reference_bits,spin); chosen=[]; used=set()
    # At most floor(min(N, n-N)) disjoint occupied-virtual mixers per layer.
    for _ in range(layers):
        layer=[]
        for score,i,j in candidates:
            if i not in used and j not in used:
                used|={i,j}; layer.append((score,i,j))
                if len(layer)>=min(ne,n-ne): break
        chosen.append(layer); used=set()
    wmax=max((w for layer in chosen for w,_,_ in layer),default=0.0)
    status="ready" if wmax>0 else "no_mixing"
    result=[]
    for layer in chosen:
        gates=[]
        for w,i,j in layer:
            p=0.0 if wmax<=0 else 0.5*w/wmax
            gates.append(EdgeGate(i,j,w,p,float(2*np.arcsin(np.sqrt(p)))))
        result.append(tuple(gates))
    config={"version":"RC-HSQD-v1","spin":spin,"reference":reference_bits,"feature_hash":features.feature_hash,
            "layers":layers,"edges":[[asdict(g) for g in lay] for lay in result],"phase":"real_givens"}
    h=hashlib.sha256(json.dumps(config,sort_keys=True,separators=(",",":" )).encode()).hexdigest()
    return ResidualHSQDCircuitSpec(spin,reference_bits,features.feature_hash,layers,tuple(result),"real_givens_q0q1_matrix_c_s",h,n,status)

def build_feature_blind_spec(features, reference_bits, spin, *, gate_counts, seed):
    n=features.norb; ne=features.nelec[0 if spin=="alpha" else 1]; SpinString(reference_bits).validate(n,ne)
    rng=np.random.default_rng(seed); occ=[i for i in range(n) if reference_bits>>i&1]; vir=[i for i in range(n) if not reference_bits>>i&1]; layers=[]
    for count in gate_counts:
        edges=[(i,j) for i in occ for j in vir]; rng.shuffle(edges); used=set(); lay=[]
        for i,j in edges:
            if i not in used and j not in used:
                used|={i,j}; p=.25; lay.append(EdgeGate(i,j,0.,p,float(2*np.arcsin(np.sqrt(p)))))
                if len(lay)==count: break
        layers.append(tuple(lay))
    cfg={"version":"ordinary-half-space-v1","spin":spin,"reference":reference_bits,"seed":seed,"layers":[[asdict(g) for g in l] for l in layers]}
    h=hashlib.sha256(json.dumps(cfg,sort_keys=True,separators=(",",":" )).encode()).hexdigest()
    return ResidualHSQDCircuitSpec(spin,reference_bits,features.feature_hash,len(layers),tuple(layers),"real_givens_q0q1_matrix_c_s",h,n,"ready" if any(layers) else "no_mixing")

def sparse_state(spec: ResidualHSQDCircuitSpec):
    n=spec.reference_bits; state={n:1.+0j}
    for layer in spec.layers:
        for g in layer: state=_apply_givens(state,g.source,g.target,g.theta)
    norm=sum(abs(v)**2 for v in state.values())
    if not np.isclose(norm,1,atol=1e-11): raise RuntimeError(f"sparse state norm {norm}")
    return state

def build_qiskit_circuit(spec: ResidualHSQDCircuitSpec):
    try: from qiskit import QuantumCircuit
    except ImportError as e: raise RuntimeError("Qiskit unavailable") from e
    qc=QuantumCircuit(spec.norb)
    for p in range(spec.norb):
        if spec.reference_bits>>p&1: qc.x(p)
    for layer in spec.layers:
        for g in layer:
            # XXPlusYYGate(theta, pi/2) has the real rotation block matching _apply_givens.
            from qiskit.circuit.library import XXPlusYYGate
            qc.append(XXPlusYYGate(g.theta,np.pi/2),[g.source,g.target])
    return qc

def _sample_spec(spec, shots, seed):
    state=sparse_state(spec); keys=np.asarray(list(state),dtype=np.uint32); probs=np.asarray([abs(state[int(k)])**2 for k in keys]); probs/=probs.sum()
    return tuple(int(x) for x in np.random.default_rng(seed).choice(keys,size=shots,p=probs))

def propose_rc_hsqd(features, manifest: ReferenceManifest, *, seed: int):
    start=time.perf_counter(); streams=[]; specmap={}; gate_counts=[]; supports=[]
    for spin,refs in (("alpha",manifest.alpha),("beta",manifest.beta)):
        rows=[]; byref={r:[i for i,x in enumerate(refs) if x==r] for r in dict.fromkeys(refs)}
        for k,(ref,indices) in enumerate(byref.items()):
            spec=build_rc_spec(features,ref,spin); specmap[f"{spin}:{ref}"]=spec.to_dict()
            gate_counts.append(spec.gate_count)
            supports.append(len(sparse_state(spec)))
            draws=_sample_spec(spec,len(indices),seed+ (0 if spin=="alpha" else 1_000_003)+k)
            for idx,val in zip(indices,draws): rows.append((idx,val))
        rows.sort(); streams.append(SpinSampleStream(spin,tuple(v for _,v in rows),seed,"coherent_rc_hsqd_v1",(("reference_manifest_hash",manifest.manifest_hash),)))
    return streams[0],streams[1],{"specs":specmap,"runtime_seconds":time.perf_counter()-start,
        "reference_circuit_count":len(specmap),"total_spin_sector_shots":len(manifest.alpha)+len(manifest.beta),
        "unique_alpha":len(set(streams[0].samples)),"unique_beta":len(set(streams[1].samples)),
        "gates_max":max(gate_counts,default=0),"gates_mean":float(np.mean(gate_counts)) if gate_counts else 0.,
        "support_max":max(supports,default=0),"support_mean":float(np.mean(supports)) if supports else 0.}

def propose_dephased(features, manifest: ReferenceManifest, *, seed: int):
    outs=[]
    for spin,refs in (("alpha",manifest.alpha),("beta",manifest.beta)):
        rows=[]; byref={r:[i for i,x in enumerate(refs) if x==r] for r in dict.fromkeys(refs)}
        for k,(ref,indices) in enumerate(byref.items()):
            spec=build_rc_spec(features,ref,spin); rng=np.random.default_rng(seed+(7_000_001 if spin=="beta" else 4_000_001)+k)
            for idx in indices:
                bits=ref
                for layer in spec.layers:
                    for g in layer:
                        a,b=(bits>>g.source)&1,(bits>>g.target)&1
                        if a!=b and rng.random()<g.probability: bits^=(1<<g.source)|(1<<g.target)
                rows.append((idx,bits))
        rows.sort(); outs.append(SpinSampleStream(spin,tuple(v for _,v in rows),seed,"matched_feature_dephased_givens_v1",(("reference_manifest_hash",manifest.manifest_hash),)))
    return outs[0],outs[1]

def propose_feature_blind(features,manifest,*,seed):
    outs=[]
    for spin,refs in (("alpha",manifest.alpha),("beta",manifest.beta)):
        rows=[]; groups={r:[i for i,x in enumerate(refs) if x==r] for r in dict.fromkeys(refs)}
        for k,(ref,indices) in enumerate(groups.items()):
            rc=build_rc_spec(features,ref,spin); blind=build_feature_blind_spec(features,ref,spin,gate_counts=[len(x) for x in rc.layers],seed=seed+k+(10000 if spin=="beta" else 0))
            draws=_sample_spec(blind,len(indices),seed+k+(20000 if spin=="beta" else 0)); rows += list(zip(indices,draws))
        rows.sort(); outs.append(SpinSampleStream(spin,tuple(v for _,v in rows),seed,"ordinary_half_space_v1",(("reference_manifest_hash",manifest.manifest_hash),)))
    return outs[0],outs[1]
