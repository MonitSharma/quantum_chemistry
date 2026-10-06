"""Zero-HQC independent projected H/S2 audit and saved-state replay."""
import argparse, hashlib, json, time
from pathlib import Path
import numpy as np
from pyscf import ao2mo, fci, lib
from pyscf.fci import cistring, selected_ci, spin_op
from pyscf.tools import fcidump

ROOT=Path(__file__).resolve().parents[2]
FC_SHA='bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7'

def physical_s2(ci,strings,norb,nelec):
    """P S2 P via diagonal occupations and explicit opposite-spin exchange.

    Uses fermionic single-excitation signs, independent of selected-CI's
    intermediate creation/destruction link tables. Supports real coefficients.
    """
    strings=np.asarray(strings,dtype=np.int64)
    index={int(s):i for i,s in enumerate(strings)}
    doubles=np.bitwise_count(strings[:,None]&strings[None,:])
    result=((sum(nelec)/2)+(nelec[0]-nelec[1])**2/4-doubles)*np.asarray(ci)
    def move(p,q):
        source=[];target=[];sign=[]
        mask=((1<<max(p,q))-1)^((1<<(min(p,q)+1))-1)
        for i,s in enumerate(strings):
            s=int(s)
            if s&(1<<q) and not s&(1<<p):
                t=s^(1<<p)^(1<<q)
                if t in index:
                    source.append(i);target.append(index[t]);sign.append(-1 if (s&mask).bit_count()%2 else 1)
        return np.array(source,dtype=int),np.array(target,dtype=int),np.array(sign)
    for p in range(norb):
        for q in range(norb):
            if p==q:continue
            ia,ta,sa=move(p,q);ib,tb,sb=move(q,p)
            if len(ia) and len(ib):
                result[np.ix_(ta,tb)]-=sa[:,None]*sb[None,:]*np.asarray(ci)[np.ix_(ia,ib)]
    return result

def matrix(action,size):
    eye=np.eye(size)
    return np.column_stack([np.asarray(action(eye[:,i].copy())).ravel() for i in range(size)])

def fixtures():
    norb=4;nelec=(2,2);strings=cistring.make_strings(range(norb),2)
    rng=np.random.default_rng(20261002)
    h1=rng.normal(size=(norb,norb));h1=(h1+h1.T)/2
    factors=rng.normal(size=(3,norb,norb));factors=(factors+factors.transpose(0,2,1))/2
    eri=np.einsum('apq,ars->pqrs',factors,factors)*.1
    h2=fci.direct_spin1.absorb_h1e(h1,eri,norb,nelec,.5)
    size=len(strings)**2
    full_h=matrix(lambda x:fci.direct_spin1.contract_2e(h2,x,norb,nelec),size)
    full_s=matrix(lambda x:spin_op.contract_ss(x,norb,nelec),size)
    checks=[]
    for label,half in [('complete',strings),('incomplete',strings[[0,1,4,5]])]:
        indices=np.array([int(np.where(strings==s)[0][0]) for s in half])
        ix=(indices[:,None]*len(strings)+indices[None,:]).ravel()
        def sci(x):return selected_ci._as_SCIvector(x.reshape(len(half),len(half)),(half,half))
        h=matrix(lambda x:selected_ci.contract_2e(h2,sci(x),norb,nelec),len(ix))
        s=matrix(lambda x:selected_ci.contract_ss(sci(x),norb,nelec),len(ix))
        independent=matrix(lambda x:physical_s2(sci(x),half,norb,nelec),len(ix))
        projected=full_s[np.ix_(ix,ix)]
        eig,c=np.linalg.eigh(h+.5*s);c=c[:,0]
        e=float(c@h@c);physical_res=float(np.linalg.norm(h@c-e*c))
        checks.append(dict(fixture=label,dimension=len(ix),
            h_parity_max=float(abs(h-full_h[np.ix_(ix,ix)]).max()),
            independent_s2_parity_max=float(abs(independent-projected).max()),
            selected_ci_s2_parity_max=float(abs(s-projected).max()),
            h_hermiticity=float(abs(h-h.T).max()),s2_hermiticity=float(abs(independent-independent.T).max()),
            projected_spin_commutator_norm=float(np.linalg.norm(h@projected-projected@h)),
            penalized_residual=float(np.linalg.norm((h+.5*s)@c-eig[0]*c)),
            physical_residual=physical_res,selected_ci_s2=float(c@s@c),true_s2=float(c@projected@c)))
    assert all(c['h_parity_max']<1e-10 and c['independent_s2_parity_max']<1e-10 for c in checks),checks
    # Complete full support: independent singlet-sector solve and physical replay.
    se,u=np.linalg.eigh(full_s);singlets=u[:,abs(se)<1e-10]
    e,v=np.linalg.eigh(singlets.T@full_h@singlets);c=singlets@v[:,0]
    assert np.linalg.norm(full_h@c-e[0]*c)<1e-10
    assert abs(c@full_s@c)<1e-10
    return dict(passed=True,checks=checks,complete_singlet_energy=float(e[0]),
                complete_singlet_residual=float(np.linalg.norm(full_h@c-e[0]*c)))

def replay(threads):
    lib.num_threads(threads)
    fc=ROOT/'results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump'
    assert hashlib.sha256(fc.read_bytes()).hexdigest()==FC_SHA
    data=fcidump.read(str(fc),verbose=False)
    h2=fci.direct_spin1.absorb_h1e(data['H1'],data['H2'],20,(15,15),.5)
    name=ROOT/'results/2fe2s_zero_hqc_gate_20261002/recovery/ci_20261003_590_iter2.npz'
    source_hash=hashlib.sha256(name.read_bytes()).hexdigest()
    with np.load(name) as z:ci=np.array(z['coefficients']);strings=np.array(z['strings'])
    c=selected_ci._as_SCIvector(ci,(strings,strings));norm=float(np.vdot(c,c).real)
    print('replaying physical H',flush=True)
    hc=selected_ci.contract_2e(h2,c,20,(15,15))
    e=float(np.vdot(c,hc).real/norm+data['ECORE'])
    print('independent spin exchange action',flush=True)
    true_ss=physical_s2(c,strings,20,(15,15))
    library_ss=selected_ci.contract_ss(c,20,(15,15))
    physical_res=float(np.linalg.norm(hc-(e-data['ECORE'])*c)/np.sqrt(norm))
    intended=hc+.5*true_ss
    pe=float(np.vdot(c,intended).real/norm+data['ECORE'])
    result=dict(source=str(name.relative_to(ROOT)),sha256=source_hash,source_unchanged=source_hash==hashlib.sha256(name.read_bytes()).hexdigest(),
        norm=norm,physical_energy_eh=e,physical_projected_residual_eh=physical_res,
        independently_evaluated_spin_square=float(np.vdot(c,true_ss).real/norm),
        selected_ci_spin_square=float(np.vdot(c,library_ss).real/norm),
        spin_action_difference_norm=float(np.linalg.norm(true_ss-library_ss)/np.sqrt(norm)),
        intended_penalized_energy_eh=pe,
        intended_penalized_residual_eh=float(np.linalg.norm(intended-(pe-data['ECORE'])*c)/np.sqrt(norm)))
    reference=json.loads((ROOT/'results/2fe2s_zero_hqc_gate_20261002/recovery/recovery_result.json').read_text())
    recorded=reference['points'][-1]['stages'][-1]
    result['energy_replay_abs_difference']=abs(e-recorded['energy_eh'])
    assert result['energy_replay_abs_difference']<1e-8 and result['source_unchanged']
    return result

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);p.add_argument('--threads',type=int,default=4)
    p.add_argument('--fixtures-only',action='store_true');args=p.parse_args()
    lib.num_threads(args.threads);out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
    result=dict(status='running',hqc_spent=0,provider_calls=0,fixtures=fixtures())
    (out/'spin_backend_audit.json').write_text(json.dumps(result,indent=2)+'\n')
    if not args.fixtures_only:result['saved_state_replay']=replay(args.threads)
    result['status']='complete'
    (out/'spin_backend_audit.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2),flush=True)
if __name__=='__main__':main()
