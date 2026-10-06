"""Reproduce October N2 evidence figures; no chemistry calculations or fitting.

PNG (300 dpi), vector PDF/SVG, tabular data, and SHA256 provenance manifest.
Only the two October anchors have available replayed checkpoints.
"""
from pathlib import Path
import csv
import hashlib
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
C = ROOT/'results/n2_phase2/production/followup_20261002'
OUT = ROOT/'research/n2/figures/followup_20261005'
BLUE, ORANGE, TEAL = '#285b8a', '#c36b28', '#228377'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.titlesize':12,
    'axes.labelsize':10,'axes.spines.top':False,'axes.spines.right':False,
    'figure.facecolor':'white','axes.facecolor':'white','savefig.facecolor':'white',
    'pdf.fonttype':42,'ps.fonttype':42,'svg.fonttype':'none','svg.hashsalt':'n2-followup-20261005'})
inputs = set()


def read(p):
    inputs.add(p)
    return json.loads(p.read_text(encoding='utf-8'))


def save(fig, name, caption):
    fig.get_layout_engine().set(rect=(0,.055,1,.945))
    fig.text(.01,.012,caption,fontsize=8,color='#526071')
    for suffix in ['png','pdf','svg']:
        path=OUT/(name+'.'+suffix)
        metadata={'CreationDate':None,'ModDate':None} if suffix=='pdf' else ({'Date':None} if suffix=='svg' else {})
        fig.savefig(path,dpi=300,bbox_inches='tight',metadata=metadata)
        if suffix=='svg':
            path.write_text('\n'.join(line.rstrip() for line in path.read_text(encoding='utf-8').splitlines())+'\n',encoding='utf-8',newline='\n')
    plt.close(fig)


def decorate(axes):
    for ax in np.asarray(axes).reshape(-1):
        ax.grid(alpha=.18)
        ax.ticklabel_format(style='plain',axis='y',useOffset=False) if ax.get_yscale()=='linear' else None


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    summaries=[]
    rows=[]
    for label,job in [('0.90 Å · M3000','0p90_M3000'),('3.00 Å · M2500','3p00_M2500_continuation')]:
        summary=read(C/job/'FINAL_SUMMARY.json');summaries.append(summary)
        sweeps=[read(p) for p in sorted((C/job).glob('SWEEP_[0-9][0-9][0-9].json'))]
        rows.extend(dict(geometry=label,**{k:s[k] for k in ['sweep','retained_energy_eh',
            'optimizer_ritz_energy_eh','discarded_weight','noise','norm_squared','dmrg_seconds']}) for s in sweeps)
        fig,axes=plt.subplots(2,2,figsize=(11.5,8),layout='constrained')
        x=np.array([s['sweep'] for s in sweeps]);base=summary['energy_eh']
        retained=np.array([s['retained_energy_eh'] for s in sweeps])
        ritz=np.array([s['optimizer_ritz_energy_eh'] for s in sweeps])
        direction=np.array([s['direction_before']['center']==0 for s in sweeps])
        ax=axes[0,0]
        ax.plot(x,(retained-base)*1e6,color=BLUE,alpha=.4)
        for mask,marker,text,color in [(direction,'o','Forward',BLUE),(~direction,'s','Backward',ORANGE)]:
            ax.scatter(x[mask],(retained[mask]-base)*1e6,marker=marker,label=text,color=color,zorder=3)
        ax.set(title='A  Retained energies by sweep direction',xlabel='Sweep',ylabel='Energy above replayed best (µHa)')
        ax.legend(frameon=False)
        ax=axes[0,1]
        ax.plot(x,(ritz-base)*1e6,'d--',color=TEAL,label='Optimizer Ritz')
        ax.plot(x,(retained-base)*1e6,'o-',color=BLUE,label='Retained expectation')
        ax.set(title='B  Ritz and retained energies are distinct',xlabel='Sweep',ylabel='Energy relative to replayed best (µHa)')
        ax.legend(frameon=False)
        ax=axes[1,0]
        ax.semilogy(x,[s['discarded_weight'] for s in sweeps],'o-',color=BLUE,label='Discarded weight')
        noisy=[s for s in sweeps if s['noise']>0]
        if noisy: ax.semilogy([s['sweep'] for s in noisy],[s['noise'] for s in noisy],'s--',color=ORANGE,label='Noise')
        ax.set(title='C  Truncation and noise schedule',xlabel='Sweep',ylabel='Dimensionless weight')
        ax.legend(frameon=False)
        ax=axes[1,1]
        zero=[s for s in sweeps if s['noise']==0]
        rolling=[(max(t['retained_energy_eh'] for t in zero[i-3:i+1])-min(t['retained_energy_eh'] for t in zero[i-3:i+1]))*1e6 for i in range(3,len(zero))]
        ax.plot([s['sweep'] for s in zero[3:]],rolling,'o-',color=BLUE,label='Last four zero-noise sweeps')
        ax.axhline(.1,color=ORANGE,ls='--',label='Unchanged gate: 0.100 µHa')
        ax.set(title='D  Retained-state stability gate',xlabel='Sweep',ylabel='Four-sweep energy spread (µHa)')
        ax.legend(frameon=False,fontsize=8)
        decorate(axes)
        fig.suptitle(f'N₂ CAS(14e,28o) — {label}',fontsize=16,fontweight='bold')
        save(fig,job+'_convergence',f"Independent replay: {base:.14f} Eh. Fixed-M gate {'PASS' if summary['retained_stability_gate_pass'] else 'FAIL'}; no exact-ground-state certificate.")
    with (OUT/'sweep_data.csv').open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');writer.writeheader();writer.writerows(rows)
    state=read(ROOT/'results/project_state/CANONICAL_STATUS.json')['systems']['n2']
    geom=list(state['geometries'].values())
    r=[g['geometry_angstrom'] for g in geom]
    hci=np.array([g['external_hci']['energy_eh'] for g in geom])
    mps=np.array([g['our_best_variational']['energy_eh'] for g in geom])
    hivqe=np.array([g['external_hivqe']['energy_eh'] for g in geom])
    verified=np.array([g['our_best_variational'].get('mps_available',False) for g in geom])
    fig,axes=plt.subplots(1,2,figsize=(12,5.2),layout='constrained')
    ax=axes[0];ax.plot(r,hci,'-',color=TEAL,label='Recorded geometry-matched HCI')
    ax.plot(r,hivqe,'--',color=ORANGE,label='Recorded HI-VQE')
    ax.scatter(np.array(r)[~verified],mps[~verified],facecolors='none',edgecolors=BLUE,marker='o',label='Historical MPS; tensors missing')
    ax.scatter(np.array(r)[verified],mps[verified],color=BLUE,marker='D',label='October replayed anchors')
    ax.set(title='A  Geometry-matched energies',xlabel='Bond length (Å)',ylabel='Energy (Eh)');ax.legend(frameon=False,fontsize=8)
    ax=axes[1];ax.axhline(0,color=TEAL,label='HCI reference')
    ax.plot(r,(hivqe-hci)*1e6,'s--',color=ORANGE,label='HI-VQE minus HCI')
    ax.scatter(np.array(r)[~verified],((mps-hci)*1e6)[~verified],facecolors='none',edgecolors=BLUE,label='Historical MPS minus HCI')
    ax.scatter(np.array(r)[verified],((mps-hci)*1e6)[verified],color=BLUE,marker='D',label='Replayed MPS minus HCI')
    for i in np.where(verified)[0]:ax.annotate(f'{(mps[i]-hci[i])*1e6:+.3f}',(r[i],(mps[i]-hci[i])*1e6),xytext=(4,9),textcoords='offset points',fontsize=8)
    ax.set(title='B  Small differences resolved',xlabel='Bond length (Å)',ylabel='Signed difference from HCI (µHa)');ax.legend(frameon=False,fontsize=8)
    decorate(axes);fig.suptitle('N₂ dissociation — current anchors and historical records',fontsize=15,fontweight='bold')
    save(fig,'geometry_evidence','HCI is a finite-method reference, not an exact-energy certificate. Seven historical MPS records cannot currently be independently replayed.')
    fig,axes=plt.subplots(2,2,figsize=(11.5,8),layout='constrained')
    baseline=read(ROOT/'results/n2_phase2/production/refinement_20261001/PLAN.json')
    ax=axes[0,0];energies=np.array([baseline['jobs']['0p90']['source_energy_eh'],summaries[0]['source_energy_eh'],summaries[0]['energy_eh']])
    ax.plot([2000,2500,3000],(energies-energies[-1])*1e6,'o-',color=BLUE)
    ax.annotate('M2500 → M3000: 3.501 µHa', (2500,3.50072594),xytext=(2050,6.5),fontsize=9)
    ax.set(title='A  0.90 Å representation sensitivity',xlabel='Bond dimension M',ylabel='Energy above M3000 (µHa)')
    cal=read(C/'SWEEP_THREAD_CALIBRATION.json');ax=axes[0,1]
    secs=np.array(cal['measurements'])
    ax.bar(['18','36'],secs/60,color=[BLUE,TEAL],width=.5)
    for i,v in enumerate(secs):ax.text(i,v/60+1,f'{v/60:.2f} min',ha='center')
    ax.set(title=f"B  3.00 Å M2500: {cal['speedup_36_vs_18']:.3f}× speedup",xlabel='Threads (one sweep per setting)',ylabel='DMRG sweep time (min)');ax.set_ylim(0,max(secs/60)*1.2)
    ax=axes[1,0];peaks=[];caps=[190,180]
    for job in ['0p90_M3000','3p00_M2500_continuation']:
        peaks.append(read(C/(job+'_STATUS.json'))['peak_sampled_rss_gib'])
    positions=np.arange(2)
    ax.bar(positions-.18,peaks,.36,color=BLUE,label='Observed process-tree RSS')
    ax.bar(positions+.18,caps,.36,color=ORANGE,label='Enforced cap')
    ax.set(xticks=positions,xticklabels=['0.90 Å M3000','3.00 Å M2500'],ylabel='Memory (GiB)',title='C  Measured memory and enforced budgets');ax.legend(frameon=False,fontsize=8)
    ax=axes[1,1];bond=np.array([3000,3500,4000]);forecast=peaks[0]*(bond/3000)**2*1.15
    ax.plot(bond,forecast,'o--',color=ORANGE,label='M² planning estimate +15% margin')
    ax.scatter([3000],[peaks[0]],color=BLUE,label='Measured M3000')
    ax.axhline(220,ls=':',color=TEAL,label='Proposed two-node cap: 220 GiB')
    ax.set(title='D  0.90 Å larger-M budget assessment',xlabel='Bond dimension M',ylabel='Memory (GiB)');ax.legend(frameon=False,fontsize=8)
    decorate(axes);fig.suptitle('N₂ follow-up — bond dimension and resource decisions',fontsize=16,fontweight='bold')
    save(fig,'representation_resources','Memory forecasts are planning assumptions, not measurements. Thread timing has one trial per setting; no M3000 scaling or speedup claim.')
    inputs.add(Path(__file__).resolve())
    manifest=dict(generator='scripts/reporting/build_n2_followup_figures.py',matplotlib_version=matplotlib.__version__,
        input_hash_convention='SHA256 of UTF-8 text with universal newlines normalized to LF; independent of Git checkout CRLF conversion',
        inputs={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_text(encoding='utf-8').encode('utf-8')).hexdigest() for p in sorted(inputs)},
        outputs={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(OUT.iterdir()) if p.suffix in ['.csv','.svg','.pdf','.png']},
        energy_units='Eh',differences='microhartree',exact_ground_state_certified=False)
    (OUT/'figure_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':main()
