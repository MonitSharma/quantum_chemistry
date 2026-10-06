"""Build joint-spin Hamiltonian-initialized probes; free Helios-1SC costing.

No paid execution API. Parameters are initializations, not trained finalists.
Adjacent mixers have the correct local Jordan-Wigner fermionic form.
"""
import argparse, hashlib, inspect, json, math, sys, time
from pathlib import Path
import numpy as np
from qiskit import QuantumCircuit, transpile, qpy
from qiskit.circuit.library import XXPlusYYGate
from qiskit.quantum_info import Statevector, Operator

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
FC=ROOT/'results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump'
SHA='bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7'
BASIS=['rz','ry','rx','cx','x','h']

def integrals():
    assert hashlib.sha256(FC.read_bytes().replace(b'\r\n',b'\n')).hexdigest()==SHA
    h1=np.zeros((20,20));density=np.zeros((20,20))
    for line in FC.read_text().splitlines():
        parts=line.split()
        if len(parts)!=5:continue
        try:value=float(parts[0].replace('D','E'));i,j,k,l=map(int,parts[1:])
        except ValueError:continue
        if k==l==0 and i and j:h1[i-1,j-1]=h1[j-1,i-1]=value
        elif i==j and k==l and i and k:density[i-1,k-1]=density[k-1,i-1]=value
    return h1,density

def parameters(h1,density,occupied,rich=False):
    n=len(h1)
    # A deterministic connected chain, no unverified atom/orbital labels.
    edges=list(range(occupied-1,-1,-1))+list(range(occupied,n-1))
    scale=max(float(np.max(abs(h1-np.diag(np.diag(h1))))),1e-8)
    rotations=[(i,i+1,float(np.clip(.12+.3*abs(h1[i,i+1])/scale,.12,.42))) for i in edges]
    dscale=max(float(np.max(abs(density))),1e-8)
    onsite=[(i,i,float(.08+.22*abs(density[i,i])/dscale)) for i in range(n)]
    pairs=sorted([(abs(density[i,j]),i,j) for i in range(n) for j in range(i+1,n)],reverse=True)
    count=min(len(pairs),n if rich else max(1,n//4))
    cross=[]
    for score,i,j in pairs[:count]:
        angle=float(.08+.22*score/dscale)
        cross.extend([(i,j,angle),(j,i,angle)])
    same=[(i,i+1,float(.08+.22*abs(density[i,i+1])/dscale)) for i in range(n-1)] if rich else []
    return {'rotations':rotations,'opposite_spin_phases':onsite+cross,'same_spin_phases':same}

def circuit(n,occupied,params,layers=1,ablation=False):
    qc=QuantumCircuit(2*n)
    for spin in [0,1]:
        for i in range(occupied):qc.x(spin*n+i)
    for layer in range(layers):
        v=QuantumCircuit(2*n)
        for i,j,angle in params['rotations']:
            for spin in [0,1]:v.append(XXPlusYYGate(2*angle,math.pi/2),[spin*n+i,spin*n+j])
        qc.compose(v,inplace=True)
        if not ablation:
            for i,j,angle in params['opposite_spin_phases']:qc.cp(angle,i,n+j)
        for i,j,angle in params['same_spin_phases']:
            for spin in [0,1]:qc.cp(angle,spin*n+i,spin*n+j)
        qc.compose(v.inverse(),inplace=True)
    return qc

def fixture():
    rng=np.random.default_rng(7);h=rng.normal(size=(4,4));h=(h+h.T)/2
    density=np.ones((4,4));p=parameters(h,density,2,rich=True)
    c=circuit(4,2,p);prob=Statevector.from_instruction(c).probabilities()
    joints=prob.reshape(16,16).T # alpha index first, beta second
    a=joints.sum(axis=1);b=joints.sum(axis=0)
    mask=joints>1e-14
    mi=float(np.sum(joints[mask]*np.log(joints[mask]/(a[:,None]*b[None,:])[mask])))
    invalid=sum(float(prob[i]) for i in range(256) if (i&15).bit_count()!=2 or (i>>4).bit_count()!=2)
    check=transpile(c,basis_gates=BASIS,optimization_level=1)
    equivalence=Operator(c).equiv(Operator(check))
    assert invalid<1e-12 and equivalence and mi>1e-8
    return dict(passed=True,qubits=8,invalid_sector_probability=invalid,
                alpha_beta_mutual_information_nats=mi,transpilation_unitary_equivalence=equivalence,
                note='Small-system circuit test only; not a 40q energy or spin certificate.')

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',default='results/2fe2s_helios_preparation_20261002/circuits')
    ap.add_argument('--cost',action='store_true')
    ap.add_argument('--rotation-scale',type=float,default=1)
    ap.add_argument('--phase-scale',type=float,default=1)
    ap.add_argument('--candidates',default='ABC',choices=['A','B','C','ABC'])
    args=ap.parse_args()
    out=ROOT/args.out;out.mkdir(parents=True,exist_ok=True)
    from chemistry.sqd.lucj_to_guppy import _guppy_lines_from_qiskit
    from chemistry.budget_sqd.compile_helios_metrics import _compile_guppy,_package_bytes
    h1,density=integrals()
    report=dict(status='running',purpose='HAMILTONIAN_INITIALIZED_UNFITTED_JOINT_STRUCTURE_PROBES',
                hamiltonian_lf_sha256=SHA,hamiltonian_file_sha256=hashlib.sha256(FC.read_bytes()).hexdigest(),
                qubits=40,nelec=[15,15],hqc_spent=0,paid_jobs=0,
                training_completed=False,rotation_scale=args.rotation_scale,phase_scale=args.phase_scale,
                fixture=fixture(),candidates=[])
    def save():(out/'joint_sampler_preparation.json').write_text(json.dumps(report,indent=2)+'\n')
    save()
    qnx=project=None
    if args.cost:
        import qnexus as qnx
        implementation=inspect.getsource(qnx.hugr.cost_confidence)
        assert 'device_name=f"{system_name}SC"' in implementation
        report['costing_guard']=dict(target='Helios-1SC',api='hugr.cost_confidence',
            implementation_sha256=hashlib.sha256(implementation.encode()).hexdigest(),
            paid_execute_api_used=False)
        project=qnx.projects.get_or_create(name='2fe2s-joint-preparation-zero-hqc-20261002')
        report['visible_helios_devices']=sorted({getattr(d,'device_name',None) for d in qnx.devices.get_all()
            if 'Helios' in (getattr(d,'device_name',None) or '')})
    for label,rich,layers in [('A',False,1),('B',True,1),('C',False,2)]:
        if label not in args.candidates:continue
        p=parameters(h1,density,15,rich)
        for key in p:
            scale=args.rotation_scale if key=='rotations' else args.phase_scale
            p[key]=[(i,j,angle*scale) for i,j,angle in p[key]]
        qc=circuit(20,15,p,layers)
        tc=transpile(qc,basis_gates=BASIS,optimization_level=1)
        with (out/f'candidate_{label}.qpy').open('wb') as f:qpy.dump(qc,f)
        source,nq=_guppy_lines_from_qiskit(tc)
        package=_compile_guppy(source,out/f'candidate_{label}_guppy.py')
        raw,encoding=_package_bytes(package)
        row=dict(candidate=label,layers=layers,parameters=p,trained=False,
                 qubit_order='alpha 0..19, beta 20..39; qNN labels are explicit qubit indices',
                 initial_occupied=list(range(15))+list(range(20,35)),
                 pre_native_cx=int(tc.count_ops().get('cx',0)),guppy_sha256=hashlib.sha256(source.encode()).hexdigest(),
                 hugr_sha256=hashlib.sha256(raw).hexdigest(),qpy_sha256=hashlib.sha256((out/f'candidate_{label}.qpy').read_bytes()).hexdigest(),
                 total_spin_preservation='not certified; validate resulting selected-space state independently',quotes=[])
        report['candidates'].append(row);save()
        if args.cost:
            print('Free syntax-checker costing',label,row['pre_native_cx'],flush=True)
            ref=qnx.hugr.upload(hugr_package=package,name=f'joint40-{label}-unfitted',project=project)
            counts=[10,100,500]
            quotes=qnx.hugr.cost_confidence(programs=[ref]*len(counts),n_shots=counts,project=project,system_name='Helios-1')
            row['quotes']=[dict(shots=n,max_predicted_hqc=float(cost),confidence_percent=float(confidence))
                           for n,(cost,confidence) in zip(counts,quotes)]
            row['status']='FREE_SC_QUOTED_UNFITTED_PROBE';save()
    report['status']='complete';save();print(json.dumps(report,indent=2),flush=True)
if __name__=='__main__':main()
