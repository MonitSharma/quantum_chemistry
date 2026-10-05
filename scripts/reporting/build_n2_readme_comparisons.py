"""Curated N2 README figures: external QAT references and project evidence.

No chemistry calculation, interpolation, fitting, or change to reference data.
"""
from pathlib import Path
import csv
import hashlib
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np

ROOT=Path(__file__).resolve().parents[2]
STATE=ROOT/'results/project_state/CANONICAL_STATUS.json'
REFERENCES=ROOT/'benchmarks/reference_results/N2_QAT_REFERENCE.json'
OUT=ROOT/'research/n2/figures/readme'
BLUE,TEAL,AMBER,GRAY='#245bd2','#147d70','#c97821','#98a3b2'
INK,MUTED='#202e43','#596779'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.labelsize':11,
    'axes.titlesize':13,'text.color':INK,'axes.labelcolor':INK,'xtick.color':MUTED,
    'ytick.color':MUTED,'axes.spines.top':False,'axes.spines.right':False,
    'axes.edgecolor':'#c6ced8','axes.facecolor':'white','figure.facecolor':'white',
    'savefig.facecolor':'white','pdf.fonttype':42,'svg.fonttype':'none',
    'svg.hashsalt':'n2-readme-benchmark-comparison-v1'})


def read_data():
    geometries=json.loads(STATE.read_text(encoding='utf-8'))['systems']['n2']['geometries']
    references=json.loads(REFERENCES.read_text(encoding='utf-8'))['geometries']
    rows=[]
    for key,g in geometries.items():
        record=g['our_best_variational']
        for field,source in [('external_hci','HCI_energy'),('external_hivqe','HI_VQE_energy')]:
            if g[field]['energy_eh']!=references[key][source]:
                raise ValueError(f'Reference ledger mismatch: {key} {field}')
        energy=record['energy_eh']
        current=bool(record.get('mps_available') and record.get('replay_energy_match'))
        if current and abs(energy-record['independent_replay_energy_eh'])>1e-8:
            raise ValueError(f'Current anchor replay mismatch: {key}')
        hci=g['external_hci']['energy_eh'];hi=g['external_hivqe']['energy_eh']
        rows.append(dict(r=g['geometry_angstrom'],hci=hci,hivqe=hi,ours=energy,
            current=current,bond=record.get('bond_dimension'),gate=record.get('retained_stability_gate_pass'),
            delta_hci=(energy-hci)*1e6,delta_hivqe=(energy-hi)*1e6,hivqe_delta_hci=(hi-hci)*1e6,
            hci_source=g['external_hci']['source'],hivqe_source=g['external_hivqe']['source']))
    return sorted(rows,key=lambda x:x['r'])


def export(fig,name):
    for extension in ['svg','png','pdf']:
        path=OUT/(name+'.'+extension)
        metadata={'Date':None} if extension=='svg' else ({'CreationDate':None,'ModDate':None} if extension=='pdf' else {})
        fig.savefig(path,dpi=300,bbox_inches='tight',metadata=metadata)
        if extension=='svg':
            text=path.read_text(encoding='utf-8')
            path.write_text('\n'.join(line.rstrip() for line in text.splitlines())+'\n',encoding='utf-8',newline='\n')
    plt.close(fig)


def anchors(rows):
    current=[x for x in rows if x['current']]
    fig,axes=plt.subplots(1,len(current),figsize=(12.8,6.2))
    fig.subplots_adjust(left=.14,right=.96,bottom=.38,top=.78,wspace=.70)
    fig.text(.055,.945,'Where our current N₂ results stand',fontsize=22,fontweight='bold')
    fig.text(.055,.885,'QAT reference energies and independently replayed project DMRG states',fontsize=12,color=MUTED)
    for ax,row in zip(np.atleast_1d(axes),current):
        values=[row['hivqe_delta_hci'],0,row['delta_hci']]
        ax.axvspan(-40,0,color='#f1f6ff',zorder=0)
        ax.axvline(0,color=TEAL,lw=1.4,ls='--',zorder=1)
        for y,v,color,marker in zip([2,1,0],values,[AMBER,TEAL,BLUE],['s','o','D']):
            ax.plot([0,v],[y,y],color=color,lw=3,alpha=.55,zorder=2)
            ax.scatter(v,y,color=color,marker=marker,s=75,zorder=3)
            ax.annotate('0 · reference' if y==1 else f'{v:+.3f}',(v,y),
                xytext=(12,0),textcoords='offset points',va='center',fontsize=11,fontweight='bold',color=color,
                bbox=dict(facecolor='white',edgecolor='none',pad=1.5))
        ax.set(xlim=(-40,350),ylim=(-.55,2.55),yticks=[2,1,0],yticklabels=['QAT HI-VQE','QAT HCI','Our DMRG'],
            xlabel='Energy minus QAT HCI (µHa)')
        ax.set_title(f"{row['r']:.2f} Å  |  DMRG M{row['bond']}",loc='left',pad=18,fontweight='bold')
        ax.spines['left'].set_visible(False);ax.tick_params(axis='y',length=0,pad=10)
        ax.set_xticks([0,100,200,300]);ax.grid(axis='x',alpha=.12)
        ax.text(0,-.42,f"{abs(row['delta_hci']):.3f} µHa {'below' if row['delta_hci']<0 else 'above'} HCI",
            transform=ax.transAxes,fontsize=13,color=BLUE,fontweight='bold')
        ax.text(0,-.54,f"{abs(row['delta_hivqe']):.3f} µHa below HI-VQE",transform=ax.transAxes,fontsize=11,color=MUTED)
        gate='passed' if row['gate'] else 'failed'
        ax.text(0,-.69,f'Independent replay matched · fixed-M gate {gate}',transform=ax.transAxes,fontsize=9.5,color=MUTED)
    fig.text(.055,.035,'Lower energy is better. QAT references are finite-method benchmarks; project replay does not establish exactness or QAT acceptance.',fontsize=9,color=MUTED)
    export(fig,'current_anchors')


def overview(rows):
    r=np.array([x['r'] for x in rows]);hci=np.array([x['hci'] for x in rows])
    hi=np.array([x['hivqe'] for x in rows]);ours=np.array([x['ours'] for x in rows])
    current=np.array([x['current'] for x in rows])
    fig,axes=plt.subplots(1,2,figsize=(12.8,7),gridspec_kw={'width_ratios':[1,1.16]})
    fig.subplots_adjust(left=.08,right=.97,top=.77,bottom=.30,wspace=.30)
    fig.text(.055,.945,'N₂ across the bond coordinate',fontsize=22,fontweight='bold')
    fig.text(.055,.885,'The energy curve gives the chemical context; the benchmark gaps reveal the differences.',fontsize=12,color=MUTED)
    ax=axes[0]
    ax.plot(r,hci,'o-',color=TEAL,lw=2,ms=4,zorder=2)
    ax.plot(r,hi,'s--',color=AMBER,lw=1.5,ms=3,zorder=3)
    ax.scatter(r[~current],ours[~current],s=45,facecolors='white',edgecolors=GRAY,lw=1.6,zorder=4)
    ax.scatter(r[current],ours[current],s=80,color=BLUE,marker='D',zorder=5)
    ax.set(xlabel='N–N bond length (Å)',ylabel='Energy (Eh)',xlim=(.73,3.08))
    ax.set_title('The full dissociation curve',loc='left',fontweight='bold',pad=16)
    ax.ticklabel_format(axis='y',style='plain',useOffset=False)
    ax.set_xticks([.8,1.1,1.5,2.,2.5,3.]);ax.grid(alpha=.12)
    ax.text(0,-.23,'HCI and HI-VQE nearly overlap at this scale.',transform=ax.transAxes,fontsize=10,color=MUTED)
    ax=axes[1];y=np.arange(len(rows))
    for i in np.where(current)[0]:ax.axhspan(i-.38,i+.38,color='#f1f6ff',zorder=0)
    ax.axvline(0,color=TEAL,lw=1.6,zorder=1)
    ax.scatter(np.zeros(len(rows)),y,s=25,color=TEAL,zorder=2)
    ax.scatter([x['hivqe_delta_hci'] for x in rows],y,s=40,marker='s',color=AMBER,zorder=3)
    ax.scatter(np.array([x['delta_hci'] for x in rows])[~current],y[~current],s=45,facecolors='white',edgecolors=GRAY,lw=1.6,zorder=4)
    for i in np.where(current)[0]:
        d=rows[i]['delta_hci'];ax.plot([0,d],[i,i],color=BLUE,lw=2,zorder=4)
        ax.scatter(d,i,s=75,marker='D',color=BLUE,zorder=5)
        ax.annotate(f'{d:+.3f}',(d,i),xytext=(20,0),textcoords='offset points',va='center',color=BLUE,fontweight='bold',fontsize=10,
            bbox=dict(facecolor='#f1f6ff',edgecolor='none',pad=1.5))
    ax.set(xlabel='Energy minus geometry-matched HCI (µHa)',ylabel='Bond length (Å)',
        yticks=y,yticklabels=[f'{x:.2f}' for x in r],xlim=(-30,310),ylim=(8.55,-.55))
    ax.set_title('Where each result sits relative to HCI',loc='left',fontweight='bold',pad=16)
    ax.spines['left'].set_visible(False);ax.tick_params(axis='y',length=0)
    ax.set_xticks([0,100,200,300]);ax.grid(axis='x',alpha=.12)
    ax.text(0,-.23,'Blue rows: current replayed anchors. Gray: historical records.',transform=ax.transAxes,fontsize=10,color=MUTED)
    handles=[Line2D([0],[0],color=TEAL,marker='o',lw=2,label='QAT HCI reference'),
        Line2D([0],[0],color=AMBER,marker='s',lw=1.5,ls='--',label='QAT HI-VQE reference'),
        Line2D([0],[0],color=BLUE,marker='D',lw=0,label='Our independently replayed DMRG'),
        Line2D([0],[0],color=GRAY,marker='o',mfc='white',lw=0,label='Historical project record')]
    fig.legend(handles=handles,loc='lower center',bbox_to_anchor=(.5,.075),ncol=2,frameon=False,fontsize=10,columnspacing=3)
    fig.text(.055,.025,'Seven historical checkpoint tensor sets are unavailable. They are shown for context and are not newly validated.',fontsize=9,color=MUTED)
    export(fig,'benchmark_landscape')


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    rows=read_data();anchors(rows);overview(rows)
    with (OUT/'comparison_data.csv').open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');writer.writeheader();writer.writerows(rows)
    inputs=[STATE,REFERENCES,Path(__file__).resolve()]
    manifest=dict(generator='scripts/reporting/build_n2_readme_comparisons.py',
        input_hash_convention='UTF-8 text with universal newlines normalized to LF',
        inputs={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_text(encoding='utf-8').encode()).hexdigest() for p in inputs},
        outputs={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(OUT.iterdir()) if p.suffix in ['.svg','.png','.pdf','.csv']},
        units=dict(energy='Eh',difference='microhartree'),lower_is_better=True,
        external_methods=['QAT HCI','QAT HI-VQE'],project_method='DMRG',
        current_project_anchors=[x['r'] for x in rows if x['current']],
        project_QAT_acceptance='not established',exact_ground_state_certified=False)
    (OUT/'figure_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8',newline='\n')
    print('Generated two README comparisons; canonical/QAT ledgers agree at all nine geometries.')


if __name__=='__main__':main()
