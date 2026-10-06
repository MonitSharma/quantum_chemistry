"""Free Helios-1SC costing of explicit 20q spin-sampler scaffolds.

Angles are deterministic, unfitted structure probes: these are NOT validated
chemistry finalists. No execute/submit API is imported or called. Actual
trained programs must be requoted because native angle costs can differ.
"""
from __future__ import annotations
import argparse, hashlib, json, math, sys, time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))

def save(path,data):
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(data,indent=2)+'\n');tmp.replace(path)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',default='results/2fe2s_zero_hqc_gate_20261001/costing')
    args=ap.parse_args();out=Path(args.out).resolve();out.mkdir(parents=True,exist_ok=True)
    from qiskit import QuantumCircuit,transpile
    from qiskit.circuit.library import XXPlusYYGate
    from qiskit.quantum_info import Operator
    from chemistry.sqd.lucj_to_guppy import _guppy_lines_from_qiskit
    from chemistry.budget_sqd.compile_helios_metrics import _compile_guppy,_package_bytes
    import qnexus as qnx
    report={'status':'running','purpose':'UNFITTED_STRUCTURE_COST_PROBE',
            'warning':'These fixed-angle scaffolds are not trained/validated finalists. Requote actual fitted angles and all references before any paid execution.',
            'syntax_checker':'Helios-1SC','cost_target':'Helios-1','paid_jobs':0,'hqc_spent':0,
            'shots_are_per_spin_circuit':True,'candidates':[]}
    path=out/'cost_report.json';save(path,report)
    project=qnx.projects.get_or_create(name='2fe2s-spin-sqd-zero-hqc-20261001')
    for depth in [1,2,3]:
        qc=QuantumCircuit(20)
        for i in range(15):qc.x(i)
        mixers=phases=0
        for layer in range(depth):
            # Change matchings and include a wrap edge; not disjoint repeated pairs.
            for parity in (layer%2,1-layer%2):
                for i in range(parity,19,2):
                    theta=0.17+0.013*((i+3*layer)%7)
                    qc.append(XXPlusYYGate(2*theta,0),[i,i+1]);mixers+=1
            qc.append(XXPlusYYGate(0.42+0.02*layer,0),[19,0]);mixers+=1
            for i in range(10):
                qc.rzz(0.11+0.009*((i+layer)%5),i,i+10);phases+=1
        basis=['rz','ry','rx','cx','x','h']
        compiled=transpile(qc,basis_gates=basis,optimization_level=1)
        # Check the nontrivial mixer decomposition on two qubits (global phase allowed).
        small=QuantumCircuit(2);small.append(XXPlusYYGate(0.34,0),[0,1])
        check=transpile(small,basis_gates=basis,optimization_level=1)
        if not Operator(small).equiv(Operator(check)):raise RuntimeError('mixer decomposition failed')
        source,nq=_guppy_lines_from_qiskit(compiled)
        source_path=out/f'spin20_blocks{depth}.py'
        row={'blocks':depth,'qubits':nq,'initial_electrons':15,'mixers':mixers,
             'density_phases':phases,'pre_native_cx':compiled.count_ops().get('cx',0),
             'source_sha256':hashlib.sha256(source.encode()).hexdigest(),'quotes':[]}
        print(f'compiling blocks={depth} cx={row["pre_native_cx"]}',flush=True)
        try:
            package=_compile_guppy(source,source_path);raw,encoding=_package_bytes(package)
            row['hugr_sha256']=hashlib.sha256(raw).hexdigest();row['serialization']=encoding
            ref=qnx.hugr.upload(hugr_package=package,name=f'2fe2s-spin20-blocks{depth}-unfitted',project=project)
            row['program_ref']=str(getattr(ref,'id',''))
            shots=[10,100,1000,4096]
            quotes=qnx.hugr.cost_confidence(programs=[ref]*len(shots),n_shots=shots,
                                          project=project,system_name='Helios-1')
            for count,(cost,confidence) in zip(shots,quotes):
                row['quotes'].append({'shots_per_spin_circuit':count,'max_predicted_hqc':float(cost),
                                      'confidence_percent':float(confidence),'two_spin_program_cost_hqc':2*float(cost)})
            first,last=row['quotes'][0],row['quotes'][-1]
            slope=(last['max_predicted_hqc']-first['max_predicted_hqc'])/(4096-10)
            overhead=first['max_predicted_hqc']-10*slope
            row['interpolated_hqc_per_spin_shot']=slope;row['interpolated_job_overhead_hqc']=overhead
            row['approx_shots_per_spin_with_750_hqc_three_replicates']=max(0,math.floor((750/6-overhead)/slope))
            row['status']='QUOTED_UNFITTED_SCAFFOLD'
        except Exception as exc:row.update(status='UNAVAILABLE',error=f'{type(exc).__name__}: {exc}')
        report['candidates'].append(row);save(path,report);print(json.dumps(row),flush=True)
    report['status']='complete';report['completed_unix']=time.time();save(path,report)

if __name__=='__main__':main()
