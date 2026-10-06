"""Bounded, zero-provider-call parameter scan; NOT circuit training or promotion.

Screens initialized circuits by small unpenalized selected-space energy, with
independent spin and physical-residual reporting. No exact-CAS state is input.
"""
import copy, hashlib, json, sys, time
from pathlib import Path
import numpy as np
from qiskit import transpile
from qiskit_aer import AerSimulator
from pyscf import fci, lib
from pyscf.fci import selected_ci
from pyscf.tools import fcidump
from prepare_helios_joint_sampler import circuit

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'results/2fe2s_helios_preparation_20261002'

def main():
    lib.num_threads(4)
    manifest = json.loads((OUT/'circuits/joint_sampler_preparation.json').read_text())
    fc = ROOT/'results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump'
    assert hashlib.sha256(fc.read_bytes()).hexdigest() == manifest['hamiltonian_lf_sha256']
    data = fcidump.read(str(fc), verbose=False)
    h2 = fci.direct_spin1.absorb_h1e(data['H1'], data['H2'], 20, (15,15), .5)
    result = dict(status='running', hqc_spent=0, provider_calls=0, paid_jobs=0,
                  purpose='BOUNDED_INITIALIZATION_SCAN_NOT_TRAINING_OR_PROMOTION', points=[], verification=[])
    def save(): (OUT/'initialization_scan.json').write_text(json.dumps(result, indent=2)+'\n')
    def sample(row, rotation_scale, phase_scale, cap, seed, shots):
        p = copy.deepcopy(row['parameters'])
        for key in p:
            scale = rotation_scale if key == 'rotations' else phase_scale
            p[key] = [[i,j,angle*scale] for i,j,angle in p[key]]
        qc = circuit(20,15,p,row['layers']); qc.measure_all()
        tqc = transpile(qc,basis_gates=['u','cx'],optimization_level=1)
        sim = AerSimulator(method='matrix_product_state',max_parallel_threads=4,
            max_parallel_experiments=1,matrix_product_state_max_bond_dimension=cap,
            matrix_product_state_truncation_threshold=1e-12,
            mps_sample_measure_algorithm='mps_apply_measure')
        start=time.perf_counter(); sampled=sim.run(tqc,shots=shots,seed_simulator=seed).result()
        assert sampled.success
        counts=sampled.get_counts(); pairs=[]
        for key in counts:
            key=key.replace(' ',''); a=int(key[20:],2); b=int(key[:20],2)
            assert a.bit_count()==15 and b.bit_count()==15
            pairs.append((a,b))
        strings=np.unique([s for pair in pairs for s in pair]+[(1<<15)-1])
        point=dict(candidate=row['candidate'],rotation_scale=rotation_scale,phase_scale=phase_scale,
            bond_cap=cap,seed=seed,shots=shots,unique_joint_pairs=len(pairs),half_strings=len(strings),
            product_dimension=len(strings)**2,sampling_seconds=time.perf_counter()-start,
            counts=counts,invalid_sector_shots=0)
        if len(strings)<=40:
            solver=selected_ci.SelectedCI()
            _,ci=selected_ci.kernel_fixed_space(solver,data['H1'],data['H2'],20,(15,15),
                (strings,strings),tol=1e-10,tol_residual=1e-8,max_cycle=200,max_space=32,
                ecore=data['ECORE'],verbose=0)
            hc=selected_ci.contract_2e(h2,ci,20,(15,15)); norm=float(np.vdot(ci,ci).real)
            ray=float(np.vdot(ci,hc).real/norm+data['ECORE'])
            res=float(np.linalg.norm(hc-(ray-data['ECORE'])*ci)/np.sqrt(norm))
            s2=float(solver.spin_square(ci,20,(15,15))[0]/norm)
            point.update(physical_energy_eh=ray,physical_projected_residual_eh=res,spin_square=s2,
                solver_converged=bool(solver.converged),numerical_singlet_pass=bool(solver.converged and res<1e-7 and abs(s2)<1e-6))
        else: point['solve_status']='SKIPPED_OVER_40_HALF_STRING_CAP'
        print(point['candidate'],rotation_scale,phase_scale,cap,len(pairs),point.get('physical_energy_eh'),flush=True)
        return point
    save()
    for row in manifest['candidates']:
        for rotation in [1,3,6]:
            for phase in [1,4,10]:
                result['points'].append(sample(row,rotation,phase,64,20261002,512));save()
    eligible=[p for p in result['points'] if p.get('numerical_singlet_pass') and p['unique_joint_pairs']>1]
    if eligible:
        winner=min(eligible,key=lambda p:p['physical_energy_eh'])
        result['screening_winner']={k:winner[k] for k in ['candidate','rotation_scale','phase_scale','physical_energy_eh']}
        row=next(r for r in manifest['candidates'] if r['candidate']==winner['candidate'])
        for seed in [20261003,20261004,20261005]:
            result['verification'].append(sample(row,winner['rotation_scale'],winner['phase_scale'],128,seed,2048));save()
    result['status']='complete'
    result['training_completed']=False
    result['hardware_promotion']=False
    result['limitations']='Small sampled-space screening, fixed resource caps, three verification seeds, no matched-support control; not a fitted variational state or five-seed promotion panel. Physical residual is projected, not full CAS.'
    save()

if __name__=='__main__': main()
