import json,sys,time
from pathlib import Path
D=Path(sys.argv[1]); prod=json.loads((D/'production_result.json').read_text()); probe=json.loads((D/'probe_result.json').read_text())
replays=[json.loads((D/'replay_final.json').read_text()),json.loads((D/'replay_best.json').read_text())]
passed=all(r['passed'] for r in replays); cert={'status':'complete' if passed else 'failed','passed':passed,'tolerance_eh':1e-8,'checkpoints':{r['checkpoint']:r for r in replays},'verified_unix':time.time()}
(D/'replay_certification.json').write_text(json.dumps(cert,indent=2)+'\n')
if not passed: raise SystemExit('Replay certification failed')
fci=prod['full_cas_reference_eh']; vals=[(-116.6050357755166,7.621789898648956e-05),(-116.60554090347244,1.205597843504831e-05),(prod['best_direct_energy_eh'],prod['best_discarded_weight'])]
gaps=[e-fci for e,_ in vals]; improvement12=(vals[0][0]-vals[1][0]); improvement24=vals[1][0]-vals[2][0]
out={'status':'complete','optimization_status':prod['status'],'replay_certified':passed,'probe':probe,
 'm_ladder':[{'M':m,'energy_eh':e,'gap_eh':g,'gap_mEh':g*1000,'discarded_weight':dw} for m,(e,dw),g in zip((1000,2000,4000),vals,gaps)],
 'm1000_to_m2000_improvement_eh':improvement12,'m1000_to_m2000_improvement_mEh':improvement12*1000,
 'm2000_to_m4000_improvement_eh':improvement24,'m2000_to_m4000_improvement_mEh':improvement24*1000,
 'remaining_error_reduction_1000_to_2000_percent':(gaps[0]-gaps[1])/gaps[0]*100,
 'remaining_error_reduction_2000_to_4000_percent':(gaps[1]-gaps[2])/gaps[1]*100 if gaps[1] else None,
 'discarded_weight_reduction_1000_to_2000':vals[0][1]/vals[1][1],
 'discarded_weight_reduction_2000_to_4000':vals[1][1]/vals[2][1] if vals[2][1] else None,
 'further_escalation_recommendation':'stop_after_M4000_no_next_run', 'exact_ground_state_claim':False,
 'replay_certification':cert}
(D/'production_summary.json').write_text(json.dumps(out,indent=2)+'\n')
lines=['# 2Fe-2S M=4000 resource probe and production','',f"- M=4000 status: {prod['status']}; sweeps: {prod['sweeps_completed']}; cycle converged: {prod['cycle_converged']}.",f"- Probe DMRG time: {probe['dmrg_wall_time_s']:.1f} s; end-to-end: {probe['end_to_end_s']:.1f} s; peak RSS: {probe['peak_rss_gib']:.2f} GiB.",f"- Probe continuation gate: {probe['safe_to_continue']}; gates: {probe['gates']}.",f"- M=4000 best direct MPS energy: {prod['best_direct_energy_eh']:.12f} Eh at sweep {prod['best_sweep']}; final: {prod['final_direct_energy_eh']:.12f} Eh.",f"- Final Ritz: {prod['final_ritz_energy_eh']:.12f} Eh; best discarded weight: {prod['best_discarded_weight']:.6e}; peak RSS: {prod['peak_rss_gib']:.2f} GiB; elapsed: {prod['elapsed_s']/3600:.2f} h; late mean sweep: {prod['mean_late_sweep_time_s']:.1f} s.",f"- Replays: KET passed={replays[0]['passed']} delta={replays[0]['absolute_difference_eh']:.3e} norm={replays[0]['norm']:.15f}; KET_BEST passed={replays[1]['passed']} delta={replays[1]['absolute_difference_eh']:.3e} norm={replays[1]['norm']:.15f}.",'','## M ladder versus full CAS','']
for row in out['m_ladder']: lines.append(f"- M={row['M']}: {row['energy_eh']:.12f} Eh; gap {row['gap_eh']:.12e} Eh ({row['gap_mEh']:.6f} mEh); discarded weight {row['discarded_weight']:.6e}.")
lines += ['',f"- M=1000 to 2000 improvement: {improvement12*1000:.6f} mEh; remaining error reduced {out['remaining_error_reduction_1000_to_2000_percent']:.2f}%.",f"- M=2000 to 4000 improvement: {improvement24*1000:.6f} mEh; remaining error reduced {out['remaining_error_reduction_2000_to_4000_percent']:.2f}%.",f"- Discarded-weight reductions: M1000/M2000 {out['discarded_weight_reduction_1000_to_2000']:.2f}x; M2000/M4000 {out['discarded_weight_reduction_2000_to_4000']:.2f}x.",'','No M=6000 or M=8000 run was started. Extrapolation is not a certified energy.']
(D/'REPORT.md').write_text('\n'.join(lines)+'\n')
(D/'workflow_status.txt').write_text('workflow_state=complete\noptimization_status='+prod['status']+'\nreplay_status=complete\nfinished_unix='+str(time.time())+'\n')
