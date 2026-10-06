"""Reproduce closeout plots and summary from committed compact result JSON."""
import csv
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'results/2fe2s_zero_hqc_gate_20261002'
FIG = ROOT/'research/2fe2s/figures'
FIG.mkdir(exist_ok=True)
load = lambda p: json.loads((OUT/p).read_text(encoding='utf-8-sig'))
report = load('recovery/recovery_result.json')
pipeline = load('pipeline_status.json')
validation = load('production/sample_validation.json')
sz = load('diagnostic/sz.json')
assert pipeline['status'] == report['status'] == 'complete'
rows = [dict(seed=p['seed'], shots_per_spin=p['shots_per_spin'], **s)
        for p in report['points'] for s in p['stages']]
best = min(rows, key=lambda r:r['energy_eh'])
hf = min((r for r in rows if r['seed'] is None), key=lambda r:r['energy_eh'])
accepted = [r for r in rows if r['passes_energy_and_residual'] and r['passes_singlet_check']]
summary = dict(status='COMPLETE_NO_ACCEPTED_CROSSING', cases=len(report['points']),
               stages=len(rows), accepted_stages=len(accepted),
               solver_converged_stages=sum(r['solver_converged'] for r in rows),
               singlet_passed_stages=sum(r['passes_singlet_check'] for r in rows),
               sampling_passed=validation['passed'], best_raw=best, hf_best_raw=hf,
               raw_best_improvement_over_hf_mha=1000*(hf['energy_eh']-best['energy_eh']),
               elapsed_hours=(pipeline['finished_unix']-pipeline['started_unix'])/3600,
               hqc_spent=report['hqc_spent'],
               interpretation='Sampling validated; numerical/singlet gates failed. Not a quantum result or an algorithm-wide no-go.')
(OUT/'CLOSEOUT_SUMMARY.json').write_text(json.dumps(summary, indent=2)+'\n')
fields = ['seed','shots_per_spin','iteration','half_strings','product_dimension',
          'energy_eh','gap_to_hi_vqe_mha','projected_residual_eh',
          'penalized_solver_residual_eh','spin_square','solver_converged',
          'passes_energy_and_residual','passes_singlet_check']
with (OUT/'recovery_stages.csv').open('w',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore')
    writer.writeheader();writer.writerows(rows)

plt.rcParams.update({'font.size':10, 'axes.spines.top':False, 'axes.spines.right':False,
                     'svg.fonttype':'none', 'svg.hashsalt':'2fe2s-closeout-20261002'})
fig, axes = plt.subplots(1,3,figsize=(15,4.8),layout='constrained')
colors={228:'#4477aa',330:'#228833',590:'#aa3377'}
for point in report['points']:
    if point['seed'] is None:continue
    stages=point['stages']; n=point['shots_per_spin']
    axes[0].plot([s['iteration'] for s in stages],
                 [s['gap_to_hi_vqe_mha'] for s in stages],color=colors[n],alpha=.7,marker='o',lw=1)
for n,c in colors.items():axes[0].plot([],[],color=c,marker='o',label=f'{n} shots / spin')
axes[0].axhline(hf['gap_to_hi_vqe_mha'],color='black',ls='--',lw=1,label='HF-only best raw')
axes[0].axhline(0,color='gray',lw=1,label='Recorded HI-VQE')
axes[0].set(xlabel='Bounded recovery step',ylabel='Raw gap above HI-VQE (mEh)',
            title='Three seeds per shot budget',xticks=[0,1,2])
axes[0].legend(fontsize=8)
x=np.arange(1,len(rows)+1)
for key,label,color in [('projected_residual_eh','Physical projected H','#aa3377'),
                        ('penalized_solver_residual_eh','Penalized operator','#4477aa')]:
    values=np.array([r[key] for r in rows]);mask=values>0
    axes[1].semilogy(x[mask],values[mask],'.',label=label,color=color)
axes[1].axhline(1e-7,color='black',ls='--',label='Physical gate: 1e-7 Eh')
axes[1].set(xlabel='Stage (execution order)',ylabel='Residual (Eh)',
            title='Small penalty residual ≠ physical convergence')
axes[1].legend(fontsize=8)
s2=np.abs([r['spin_square'] for r in rows]);mask=s2>0
axes[2].semilogy(x[mask],s2[mask],'.',color='#aa3377')
axes[2].axhline(1e-5,color='black',ls='--',label='Singlet gate: 1e-5')
axes[2].set(xlabel='Stage (execution order)',ylabel=r'$|\langle S^2\rangle|$',
            title='Only one-determinant HF passed')
axes[2].legend(fontsize=8)
fig.suptitle('2Fe–2S zero-HQC closeout: raw diagnostics, no accepted crossing')
fig.savefig(FIG/'zero_hqc_recovery_closeout.png',dpi=180)
fig.savefig(FIG/'zero_hqc_recovery_closeout.svg',metadata={'Date':None})
plt.close(fig)

fig,axes=plt.subplots(1,2,figsize=(11,4.5),layout='constrained')
expected=np.array(validation['expected_canonical_occupations'])
error=np.array(validation['empirical_canonical_occupations'])-expected
tolerance=6*np.array(validation['standard_errors'])+.003
axes[0].fill_between(np.arange(20),-tolerance,tolerance,color='#4477aa',alpha=.18,
                     label='6 SE + 0.003 tolerance')
axes[0].plot(np.arange(20),error,'o-',color='#228833',label='24,576 production draws')
axes[0].axhline(0,color='black',lw=.7)
axes[0].set(xlabel='Canonical spatial orbital',ylabel='Sampled − reference occupation',
            title='Occupation check passed')
axes[0].legend(fontsize=8)
source=load('diagnostic/su2.json')['original']
names=['Converted SZ','Canonicalized SZ']
energy=[abs(sz[k]['energy_eh']-source['energy_eh']) for k in ['converted','canonicalized']]
axes[1].bar(names,energy,color=['#4477aa','#228833'])
axes[1].set(ylabel='Absolute energy difference from source (Eh)',
            title='Conversion preserved source energy')
axes[1].ticklabel_format(axis='y',style='sci',scilimits=(0,0))
fig.suptitle('Sampling checks passed; energy acceptance still failed')
fig.savefig(FIG/'zero_hqc_sampling_validation.png',dpi=180)
fig.savefig(FIG/'zero_hqc_sampling_validation.svg',metadata={'Date':None})
plt.close(fig)
for name in ['zero_hqc_recovery_closeout.svg','zero_hqc_sampling_validation.svg']:
    path=FIG/name
    path.write_text('\n'.join(line.rstrip() for line in path.read_text().splitlines())+'\n')
print(json.dumps(summary,indent=2))
