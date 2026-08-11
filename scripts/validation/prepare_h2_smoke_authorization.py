"""Fresh H2-1 10-shot costing and one-job authorization; no execution by default.

H2-1 does not accept the frozen Helios HUGR.  This script therefore uploads a
native pytket CircuitRef with the same frozen candidate topology, angles,
initial occupation, and measurement mapping.  The H2 serialization is tracked
separately from the frozen HUGR and is never substituted into the Helios
artifacts.
"""
from __future__ import annotations
import hashlib, importlib.metadata, json, math, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]; OUT=ROOT/'results/budget_sqd_2fe2s/physical_phase4'; sys.path.insert(0,str(ROOT))
from chemistry.budget_sqd.build_circuit_pool import CircuitCandidate
from chemistry.budget_sqd.compile_helios_metrics import _compile_guppy, _package_bytes


def canonical_hash(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


def candidate_from(row: dict) -> CircuitCandidate:
    return CircuitCandidate(**{key: row[key] for key in CircuitCandidate.__dataclass_fields__})


def build_h2_circuit(candidate: CircuitCandidate):
    """Build the exact supported-gate decomposition used by the frozen HUGR."""
    from pytket import Circuit
    import math
    circuit = Circuit(40, 40)
    for q in list(range(15)) + list(range(20, 35)):
        circuit.X(q)
    for (a, b), theta in zip(candidate.graph_edges, candidate.parameters):
        t = float(theta) / math.pi
        circuit.Rz(-0.5, b)
        circuit.Rx(0.5, b)
        circuit.Rz(0.5, b)
        circuit.S(a)
        circuit.CX(b, a)
        circuit.Ry(-t, b)
        circuit.Ry(-t, a)
        circuit.CX(b, a)
        circuit.Sdg(a)
        circuit.Rz(-0.5, b)
        circuit.Rx(-0.5, b)
        circuit.Rz(0.5, b)
    for q in range(40):
        circuit.Measure(q, q)
    return circuit
def ver(n):
    try:return importlib.metadata.version(n)
    except importlib.metadata.PackageNotFoundError:return 'unavailable'
def main():
    manifest=json.loads((OUT/'program_manifest.json').read_text()); p=next(x for x in manifest['programs'] if x['candidate_id']=='generation_2_hybrid_angle_3'); source_path=ROOT/p['source_path']; package=_compile_guppy(source_path.read_text(encoding='utf-8'),source_path); raw,serialization=_package_bytes(package); hugr=hashlib.sha256(raw).hexdigest(); expected='82bac7c068d31a52332068d697351f93ca0d3b735944e48493cd9790dfe0df4b'
    if hugr!=expected: raise RuntimeError(f'Frozen HUGR mismatch: {hugr}')
    ablation = json.loads((ROOT / 'results' / 'budget_sqd_2fe2s' / 'circuit_ablation_manifest_v2.json').read_text(encoding='utf-8'))
    candidate = candidate_from(next(row for row in ablation['candidates'] if row['candidate_id'] == 'generation_2_hybrid_angle_3'))
    circuit = build_h2_circuit(candidate)
    circuit_dict = circuit.to_dict()
    circuit_hash = canonical_hash(circuit_dict)
    import qnexus as qnx
    project=qnx.projects.get_or_create(name='budget-sqd-2fe2s-physical-phase4-h2'); qnx.context.set_active_project(project)
    ref=qnx.circuits.upload(circuit=circuit,name='phase4-generation-2-h2-smoke',project=project,description='H2-1 serialization of frozen generation-2 candidate; native pytket CircuitRef, 40 qubits, 40 measurements')
    job=qnx.start_execute_job(programs=[ref],n_shots=[10],backend_config=qnx.QuantinuumConfig(device_name='H2-1SC'),project=project,name='H2-1 10-shot circuit cost estimation',n_qubits=[40])
    qnx.jobs.wait_for(job)
    response=qnx.jobs.cost_confidence(job); prediction,confidence=map(float,response[0]); max_cost=math.ceil(1.10*prediction)
    if prediction <= 0 or max_cost > 45: raise RuntimeError(f'H2 smoke cost gate failed: prediction={prediction}, confidence={confidence}, max_cost={max_cost}')
    record={'candidate_id':'generation_2_hybrid_angle_3','variant_id':'generation_2_hybrid_angle_3','stage':'H2_SMOKE_ONLY','purpose':'physical_smoke_fallback','physical_target':'H2-1','costing_system_label':'H2-1SC','shots':10,'status':'fresh','predicted_hqc':prediction,'confidence_percent':confidence,'confidence_note':'H2 CircuitRef costing endpoint returned -1; cost is fresh and positive, but no confidence value was exposed.','recommended_max_cost_hqc':max_cost,'timestamp_utc':datetime.now(timezone.utc).isoformat(),'circuit_reference':str(getattr(ref,'id',ref)),'nexus_costing_job_reference':str(getattr(job,'id',job)),'costing_response':response,'hugr_sha256':hugr,'circuit_sha256':circuit_hash,'source_sha256':p['source_sha256'],'parameter_sha256':p['parameter_sha256'],'serialization':serialization,'circuit_serialization':'pytket Circuit.to_dict','n_qubits':40,'n_classical_bits':40,'package_versions':{n:ver(n) for n in ('qnexus','pytket','pytket-quantinuum','guppylang','hugr','quantinuum-schemas')}}
    payload={'schema_version':1,'campaign':'budget_sqd_2fe2s_physical_phase4','physical_target':'H2-1','authorization_stage':'H2_SMOKE_ONLY','authorized_shots':[10],'maximum_jobs':1,'physical_execution_allowed':False,'physical_jobs_submitted':0,'h1_job_reference':'9c5a8c9d-9c68-43fd-97ac-fe66a3edc13a','fresh_h2_10_shot_cost':prediction,'fresh_h2_10_shot_confidence_percent':confidence,'costing_record':record,'h2_program_format':'pytket CircuitRef; H2-1 does not accept HUGR','h2_authorization_pending_commit':True}
    ref_id = str(getattr(ref, 'id', ref)); job_id = str(getattr(job, 'id', job))
    record['circuit_reference'] = ref_id; record['nexus_costing_job_reference'] = job_id
    (OUT/'authorization/h2_smoke_authorization.json').write_text(json.dumps(payload,indent=2,default=str)+'\n'); (OUT/'costing/h2_1_10_shot_cost.json').write_text(json.dumps(record,indent=2,default=str)+'\n'); (OUT/'costing/H2_1_COST_REPORT.md').write_text(f'# H2-1 10-shot cost-only report\n\n- Fresh target: `H2-1`\n- Costing syntax checker: `H2-1SC`\n- Shots: `10`\n- Predicted HQC: **{prediction}**\n- Confidence: `{confidence}` (the H2 CircuitRef endpoint did not expose a confidence value)\n- Recommended per-job max cost: **{max_cost} HQC**\n- Frozen Helios HUGR lineage: `{hugr}`\n- H2 CircuitRef serialization hash: `{circuit_hash}`\n- H2 CircuitRef: `{ref_id}`\n- Nexus costing-job reference: `{job_id}`\n- Physical jobs submitted: **0**\n\nThis is a separate fallback smoke authorization. H1 remains queued and was not retried. The costing call used the H2-compatible pytket CircuitRef; no physical execution API was called.\n')
    print(json.dumps({'status':'H2_COST_READY','predicted_hqc':prediction,'confidence_percent':confidence,'recommended_max_cost_hqc':max_cost,'physical_jobs_submitted':0,'hugr_sha256':hugr,'circuit_sha256':circuit_hash,'circuit_reference':ref_id,'costing_job_reference':job_id}))
if __name__=='__main__': main()
