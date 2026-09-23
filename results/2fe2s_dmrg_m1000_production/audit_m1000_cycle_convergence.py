#!/usr/bin/env python3
"""Create a non-mutating two-sweep-cycle convergence audit from raw history."""
import hashlib, json, statistics
from pathlib import Path
D=Path(__file__).resolve().parent
history_path=D/'refinement_history.json'
result_path=D/'refinement_result.json'
h=json.loads(history_path.read_text()); r=json.loads(result_path.read_text())
sweeps=h['sweeps']; energies=[float(x['saved_mps_expectation_eh']) for x in sweeps]
tol=1e-8
cycles=[]
# A complete cycle is two consecutive endpoints. Compare each endpoint with the
# same parity endpoint from the prior cycle; even/odd are labels, not directions.
for n in range(4,len(energies)+1,2):
    a=abs(energies[n-1]-energies[n-3])
    b=abs(energies[n-2]-energies[n-4])
    cycles.append({'cycle_end_sweep':n,'cycle_sweeps':[n-1,n],
       'same_parity_delta_at_end_eh':a,'same_parity_delta_previous_endpoint_eh':b,
       'stable':a<=tol and b<=tol})
trailing=0
for c in reversed(cycles):
    if c['stable']: trailing+=1
    else: break
cycle_converged=trailing>=2
adjacent=[]
for i in range(1,len(energies)):
    adjacent.append({'from_sweep':i,'to_sweep':i+1,'delta_eh':energies[i]-energies[i-1],
                     'absolute_delta_eh':abs(energies[i]-energies[i-1])})
parity_changes=[abs(energies[i]-energies[i-2]) for i in range(2,len(energies))]
opposite=[abs(energies[i]-energies[i-1]) for i in range(1,len(energies))]
tail_count=min(10,len(opposite)); tail_opposite=opposite[-tail_count:]
fciref=-116.60560899122787
best=float(r['best_checkpoint_expectation_eh'])
audit={
 'source_history':'refinement_history.json','source_history_sha256':hashlib.sha256(history_path.read_bytes()).hexdigest(),
 'source_result':'refinement_result.json','source_result_sha256':hashlib.sha256(result_path.read_bytes()).hexdigest(),
 'raw_files_modified':False,'number_of_refinement_sweeps':len(energies),'cycle_tolerance_eh':tol,
 'original_adjacent_sweep_status':h.get('status','unknown'),
 'cycle_convergence_status':'cycle_converged' if cycle_converged else 'not_cycle_converged',
 'cycle_converged':cycle_converged,'required_consecutive_stable_cycles':2,
 'trailing_consecutive_stable_cycles':trailing,'cycles':cycles,'adjacent_sweep_changes':adjacent,
 'same_parity_changes':parity_changes,'latest_same_parity_changes_eh':{
    'E40_vs_E38':abs(energies[-1]-energies[-3]),'E39_vs_E37':abs(energies[-2]-energies[-4])},
 'opposite_endpoint_peak_to_peak_tail_mean_eh':statistics.mean(tail_opposite),
 'opposite_endpoint_half_amplitude_tail_mean_eh':statistics.mean(tail_opposite)/2,
 'opposite_endpoint_peak_to_peak_tail_max_eh':max(tail_opposite),
 'tail_adjacent_changes_eh':adjacent[-min(10,len(adjacent)):],
 'final_ritz_energy_eh':float(r['final_ritz_energy_eh']),
 'best_persisted_mps_energy_eh':best,'final_persisted_mps_energy_eh':float(r['final_checkpoint_expectation_eh']),
 'certified_full_cas_reference_eh':fciref,'best_minus_certified_full_cas_eh':best-fciref,
 'best_minus_certified_full_cas_mEh':(best-fciref)*1000,
 'final_discarded_weight':float(sweeps[-1]['discarded_weight']),
 'best_checkpoint_sweep':r['best_checkpoint_sweep'],
 'interpretation':'Cycle convergence is assessed only from direct persisted-MPS expectation energies. The raw adjacent-sweep status remains unchanged. Even/odd parity is reported without claiming a physical direction.'}
(D/'cycle_convergence_audit.json').write_text(json.dumps(audit,indent=2)+'\n')
lines=['# M=1000 two-sweep cycle convergence audit','',
 f"Raw adjacent-sweep status: **{audit['original_adjacent_sweep_status']}** (preserved unchanged).",
 f"Cycle convergence: **{audit['cycle_convergence_status']}**; {trailing} trailing stable complete cycles (2 required), tolerance {tol:.1e} Eh.",
 '', 'The raw history is immutable; this audit uses same-parity endpoint changes and does not relabel even/odd as forward/backward.','',
 '| Cycle end sweep | Δ same parity (E[n] vs E[n−2]) Eh | Δ other parity Eh | Stable |','|---:|---:|---:|:---:|']
for c in cycles[-8:]:
 lines.append(f"| {c['cycle_end_sweep']} | {c['same_parity_delta_at_end_eh']:.6e} | {c['same_parity_delta_previous_endpoint_eh']:.6e} | {'yes' if c['stable'] else 'no'} |")
lines += ['', '## Final adjacent changes','', '| To sweep | ΔE checkpoint Eh |','|---:|---:|']
for x in adjacent[-8:]: lines.append(f"| {x['to_sweep']} | {x['delta_eh']:+.6e} |")
lines += ['', '## Endpoint oscillation','',
 f"Mean peak-to-peak gap across the last {tail_count} adjacent endpoint pairs: {statistics.mean(tail_opposite):.6e} Eh.",
 f"Corresponding half-amplitude: {statistics.mean(tail_opposite)/2:.6e} Eh.",
 '', '## Energy and truncation record','',
 f"- Final Block2 Ritz energy: {r['final_ritz_energy_eh']:.12f} Eh",
 f"- Best persisted MPS expectation: {best:.12f} Eh (sweep {r['best_checkpoint_sweep']})",
 f"- Final persisted MPS expectation: {r['final_checkpoint_expectation_eh']:.12f} Eh",
 f"- Best MPS minus certified full-CAS reference: {best-fciref:.12f} Eh ({(best-fciref)*1000:.6f} mEh)",
 f"- Final discarded weight: {sweeps[-1]['discarded_weight']:.6e}",
 '', 'This audit classifies the M=1000 trajectory only; it does not claim the DMRG state is the exact ground state or replace the certified full-CAS result.',
 '']
(D/'cycle_convergence_audit.md').write_text('\n'.join(lines))
print(json.dumps({k:audit[k] for k in ('original_adjacent_sweep_status','cycle_convergence_status','trailing_consecutive_stable_cycles','latest_same_parity_changes_eh','opposite_endpoint_peak_to_peak_tail_mean_eh','best_persisted_mps_energy_eh','best_minus_certified_full_cas_mEh','final_discarded_weight')},indent=2))
