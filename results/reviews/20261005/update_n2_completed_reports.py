"""Promote completed retained-state evidence without promoting exactness claims."""
from pathlib import Path
import json
import re
import sys
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from scripts.reporting.build_system_pages import block
from scripts.reporting.build_portfolio_tables import portfolio,system_page
from scripts.certification.generate_readme import BEGIN,END,generated_block

def read(p):return json.loads(p.read_text(encoding='utf-8'))
def write(p,text):p.write_text(text,encoding='utf-8')

path=ROOT/'results/project_state/CANONICAL_STATUS.json'
data=read(path);n=data['systems']['n2']
C=ROOT/'results/n2_phase2/production/followup_20261002'
for key,job in [('0.90A','0p90_M3000'),('3.00A','3p00_M2500_continuation')]:
    summary=read(C/job/'FINAL_SUMMARY.json')
    record=n['geometries'][key]['our_best_variational']
    best=read(C/job/f"SWEEP_{summary['best_sweep']:03d}.json")
    record.update(energy_eh=summary['energy_eh'],bond_dimension=best['bond_dimension'],
        discarded_weight=best['discarded_weight'],
        method=f"DMRG M{best['bond_dimension']}; independent retained-state replay; retained gate {'passed' if summary['retained_stability_gate_pass'] else 'failed'}",
        optimization_converged=summary['retained_stability_gate_pass'] and summary['ritz_solver_gate_pass'],
        representation_converged=False,certified=False,
        result_path=str((C/job/'FINAL_SUMMARY.json').relative_to(ROOT)).replace('\\','/'),
        resource_record=str((C/(job+'_STATUS.json')).relative_to(ROOT)).replace('\\','/'),
        independent_replay_energy_eh=summary['energy_eh'],replay_energy_match=True,
        replay_report=str((C/job/'final_replay/REPLAY.json').relative_to(ROOT)).replace('\\','/'),
        retained_tail_spread_eh=summary['retained_tail_spread_eh'],retained_stability_gate_eh=1e-7,
        retained_stability_gate_pass=summary['retained_stability_gate_pass'])
n['our_best_exploratory'].update(energy_eh=n['geometries']['3.00A']['our_best_variational']['energy_eh'],
    method='DMRG M2500 at 3.00A; independently replayed continuation; retained stability gate failed',
    evidence='results/n2_phase2/production/followup_20261002/3p00_M2500_continuation/FINAL_SUMMARY.json',converged=False)
n['current_state']='followup_complete_3p00_directional_gate_failed'
n['current_blocker']='3.00A retained tail spread 0.310300 microHa exceeds the unchanged 0.100 microHa gate despite stable Ritz energies. At 0.90A the M2500-to-M3000 gain is 3.500726 microHa, so representation convergence is unestablished. Seven historical geometry tensor sets and historical FCIDUMP bytes remain unavailable.'
n['next_experiment']='Copied-checkpoint equivalent-canonical-form audit at 3.00A, four one-site zero-noise M2500 sweeps and independent replay. A distinct evidence gate may permit at most twelve M3000 sweeps; preserve the original failure. Defer larger-M 0.90A until a resource budget and accuracy target justify it.'
n['resources']['hpc']['summary']='October follow-up finished: 0.90A M3000 peak RSS 156.98 GiB; 3.00A M2500 peak RSS 127.20 GiB and failed retained stability gate. New 3.00A copied-state diagnostic uses 36 physical cores 36-71, NUMA2,3, BLAS1; polish cap180 GiB/8h, conditional M3000 cap220 GiB/24h. Source checkpoints are preserved.'
data['last_reviewed']='2026-10-05'
write(path,json.dumps(data,indent=2,ensure_ascii=False)+'\n')
status=ROOT/'research/n2/STATUS.md'
write(status,re.sub(r'<!-- CANONICAL-STATUS:BEGIN -->.*?<!-- CANONICAL-STATUS:END -->',block(n),status.read_text(encoding='utf-8'),count=1,flags=re.S))
write(ROOT/'generated/n2_results.md',system_page('n2',n))
write(ROOT/'generated/portfolio_summary.md',portfolio(data))
rootreadme=ROOT/'README.md'
write(rootreadme,re.sub(re.escape(BEGIN)+r'.*?'+re.escape(END),generated_block(data),rootreadme.read_text(encoding='utf-8'),count=1,flags=re.S))
report='''# N₂ completed follow-up and next experiment — 5 October 2026

The 2 October campaign finished on 3 October at 04:05 Singapore. The 0.90 Å lane completed; the 3.00 Å lane stopped at its retained-state stability gate. No 3.00 Å M3000 run was launched by that campaign.

| Geometry | Retained bond dimension | Independent energy (Eh) | Change from source (µHa) | Difference from recorded HCI (µHa) | Last-four zero-noise spread (µHa) | Gate ≤0.100 µHa |
|---|---:|---:|---:|---:|---:|---|
| 0.90 Å | 3000 | −109.06261017679297 | −3.500726 | −9.776793 | 0.089434 | Passed |
| 3.00 Å | 2500 | −108.96148285727604 | −0.011453 | +13.342724 | 0.310300 | **Failed** |

Both final states were independently replayed using the recorded live FCIDUMP and orbital ordering. Their norms agree with one to floating-point precision. Source checkpoint preservation was verified by SHA256. These are retained-state variational energies, not optimizer Ritz energies. A fixed-M stability pass is not representation convergence, a spectral enclosure, or an exact-ground-state certificate. HCI values are finite-method comparison references; a lower value does not prove exactness or a runtime advantage.

## Directional diagnosis at 3.00 Å

The last two forward energies differ by only +0.001232 µHa and the last two backward energies by +0.003886 µHa. Their forward/backward separation remains about 0.310 µHa. Stable same-direction tails motivate a gauge and truncation diagnosis, but do not establish its cause. The actual optimized directional checkpoints are different physical states; equivalent forms of one saved state must first be tested separately.

The new detached workflow hashes and copies the original BEST, evaluates its stored form and equivalent one-site forms at both end centers without optimization, checks normalized overlap fidelity and energy agreement (1e−8 Eh and 1e−8 fidelity tolerance), and independently replays each saved form in a fresh process. It then performs **four one-site zero-noise M2500 sweeps**, with Davidson squared-residual threshold 1e−10, retaining and independently replaying the best state. It requires the same last-four retained spread ≤1e−7 Eh and consecutive Ritz changes ≤1e−8 Eh before allowing a distinct bounded M3000 experiment. The original failed summary remains immutable. Failure in any audit stops escalation and preserves diagnostics.

The conditional M3000 experiment has at most twelve two-site sweeps, noise 1e−6, 1e−7, 1e−8 then zero, Davidson squared-residual threshold 1e−9, a final independent replay and unchanged retained-state gate. It is an experiment to assess representation sensitivity, not a convergence claim. Conversion from the polished one-site state to two-site form is checked for energy preservation before optimization.

## 0.90 Å decision and resources

The 3.500726 µHa M2500→M3000 change exceeds the 0.089434 µHa within-M3000 tail spread. Increasing M remains scientifically relevant, but the current evidence does not justify a convergence certificate or a reliable extrapolation. No higher-M 0.90 Å job is scheduled in this campaign. First specify the desired energy accuracy and check memory placement against measured usage.

Observed peak process-tree RSS was 156.98 GiB at 0.90 Å M3000 and 127.20 GiB at 3.00 Å M2500. M² scaling of the 0.90 Å peak with 15% planning margin gives about 245.7 GiB for M3500 and 320.9 GiB for M4000. These are planning estimates, not measurements; they exceed the proposed 220 GiB two-node cap. A later larger-M trial requires a separate resource plan, potentially using all four NUMA nodes serially, rather than assuming more threads solve the memory constraint.

At 3.00 Å M2500, one identical first sweep took 2710.12 seconds with 18 threads and 2195.50 seconds with 36 threads: 1.234× speedup. This has one sample per setting and cannot establish repeated timing statistics or M3000 scaling. The new workflow uses 36 physical cores (36–71), NUMA nodes 2,3, and one BLAS thread. Each stage rechecks occupancy, conservative NUMA memory, system memory, scheduler availability, active processes and disk space. Gauge workers have 3-hour caps, replays 2-hour caps, polish 8 hours/180 GiB, and conditional M3000 24 hours/220 GiB. Guards sample process-tree RSS every 15 seconds and preserve a 15 GiB system reserve. These are sampled safeguards, not instantaneous OS limits. Total staged work may exceed one night.

## Evidence limitations and reproducibility

Seven historical geometry tensor sets remain missing, so their historical energies are shown with open markers and are not newly validated. Historical 5c80… versus live ec6ce6… Hamiltonian equivalence remains unestablished because historical integral bytes are unavailable. Neither limitation is repaired by the new anchor calculations.

Per-job status files from the older controller could retain stale `running=true` snapshots after successful exit. Those files have been reconciled against final summaries; original snapshots are preserved under `status_reconciliation_20261005`. The controller now writes final exit status explicitly. Top-level completion and live process checks, rather than a stale snapshot alone, establish termination.

Figures are regenerated by `scripts/reporting/build_n2_followup_figures.py` from archived JSON and the canonical ledger, with 300 dpi PNG and vector PDF/SVG exports, sweep CSV and input/output SHA256 manifest. Absolute energies use no fitted corrections. Runtime comparisons use measured sweep time; memory forecasts are visibly marked assumptions.

![Detailed 0.90 Å convergence](../../../figures/followup_20261005/0p90_M3000_convergence.png)

![Detailed 3.00 Å convergence and failed gate](../../../figures/followup_20261005/3p00_M2500_continuation_convergence.png)

![Representation and resource evidence](../../../figures/followup_20261005/representation_resources.png)

Raw evidence: [0.90 Å final summary](../../../../results/n2_phase2/production/followup_20261002/0p90_M3000/FINAL_SUMMARY.json), [3.00 Å final summary](../../../../results/n2_phase2/production/followup_20261002/3p00_M2500_continuation/FINAL_SUMMARY.json). New workflow: [implementation](../../../../scripts/runners/n2_directional_diagnostic.py).
'''
# This review is the current account; earlier reviews remain historical.
write(ROOT/'research/n2/phase2/production/FOLLOWUP_20261005_REVIEW.md',report.replace('../../../figures/','../../figures/'))
readme=ROOT/'research/n2/README.md';text=readme.read_text(encoding='utf-8')
text=text.replace('-109.062606676067','-109.062610176793').replace('-108.961482845823','-108.961482857276')
text=text.replace('Retained state audited twice; stage interrupted','M2500 continuation replayed; retained stability gate failed')
text=text.replace('Updated 2026-10-02.','Updated 2026-10-05. [Completed follow-up and next experiment](phase2/production/FOLLOWUP_20261005_REVIEW.md).')
heading='## Historical curve figures' if '## Historical curve figures' in text else '## Current evidence figures'
begin=text.index(heading);end=text.index('## B. Benchmark definition',begin)
text=text[:begin]+'''## Current evidence figures

The two October anchors have independently replayed retained checkpoints. Seven other geometry records remain historical, with missing tensors; open markers distinguish them. HCI is a recorded comparison reference, not exact ground truth. The detailed figures show retained versus Ritz energies, sweep direction, truncation, unchanged stability gates, bond-dimension sensitivity and measured resource use. [Source data and figure manifest](figures/followup_20261005/figure_manifest.json); [review and limitations](phase2/production/FOLLOWUP_20261005_REVIEW.md).

![Geometry-resolved N₂ evidence](figures/followup_20261005/geometry_evidence.png)

![3.00 Å directional convergence and failed gate](figures/followup_20261005/3p00_M2500_continuation_convergence.png)

![0.90 Å convergence](figures/followup_20261005/0p90_M3000_convergence.png)

![Bond-dimension sensitivity and resource budgets](figures/followup_20261005/representation_resources.png)

The historical `5c80...` versus live `ec6ce6...` 3.00 Å FCIDUMP equivalence remains unresolved. No geometry is certified as an exact ground state.

'''+text[end:];write(readme,text)
for name in ['research/n2/RESULTS.md','research/n2/GEOMETRIES.md','research/n2/phase2/production/README.md','docs/status/N2_STATUS.md']:
    p=ROOT/name;text=p.read_text(encoding='utf-8');title,rest=text.split('\n',1)
    if 'Completed follow-up: 2026-10-05' not in text:
        text=title+'\n\nCompleted follow-up: 2026-10-05. Current replayed energies are −109.06261017679297 Eh (0.90 Å, M3000) and −108.96148285727604 Eh (3.00 Å, M2500). The 3.00 Å retained stability gate failed; no automatic M3000 escalation occurred. See the current review at `research/n2/phase2/production/FOLLOWUP_20261005_REVIEW.md` and canonical ledger. Earlier dated sections below remain historical.\n'+rest
    write(p,text)
p=C/'README.md';text=p.read_text(encoding='utf-8')
text=text.replace('Status: launched with nohup','Completed 2026-10-03 04:05 Singapore: 0.90 Å M3000 finished; 3.00 Å stopped at the failed retained gate. Historical launch record: launched with nohup')
write(p,text)
