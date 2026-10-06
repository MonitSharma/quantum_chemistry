"""Numerical guards for the corrected spin-resolved feasibility workflow."""
import numpy as np
import pytest

pyscf=pytest.importorskip('pyscf')
from pyscf import ao2mo,fci,gto,scf
from pyscf.fci import cistring,selected_ci

def test_penalty_is_not_reported_as_physical_energy():
    mol=gto.M(atom='H 0 0 0; H 0 0 .74',basis='sto-3g',verbose=0)
    mf=scf.RHF(mol).run()
    h1=mf.mo_coeff.T@mf.get_hcore()@mf.mo_coeff
    eri=ao2mo.kernel(mol,mf.mo_coeff)
    strings=cistring.make_strings(range(2),1)
    ci=selected_ci._as_SCIvector(np.array([[0.,1.],[-1.,0.]])/np.sqrt(2),(strings,strings))
    h2=fci.direct_spin1.absorb_h1e(h1,eri,2,(1,1),.5)
    base=selected_ci.SelectedCI()
    penalized=fci.addons.fix_spin_(selected_ci.SelectedCI(),shift=.5,ss=0)
    physical_hc=selected_ci.contract_2e(h2,ci,2,(1,1))
    penalty_hc=penalized.contract_2e(h2,ci,2,(1,1))
    s2=base.spin_square(ci,2,(1,1))[0]
    assert s2==pytest.approx(2.,abs=1e-12)
    assert np.vdot(ci,penalty_hc-physical_hc).real==pytest.approx(.5*s2,abs=1e-12)

def test_full_toy_support_converges_and_matches_fci():
    mol=gto.M(atom='H 0 0 0; H 0 0 .74',basis='sto-3g',verbose=0)
    mf=scf.RHF(mol).run()
    h1=mf.mo_coeff.T@mf.get_hcore()@mf.mo_coeff;eri=ao2mo.kernel(mol,mf.mo_coeff)
    strings=cistring.make_strings(range(2),1)
    solver=fci.addons.fix_spin_(selected_ci.SelectedCI(),shift=.5,ss=0)
    _,ci=selected_ci.kernel_fixed_space(solver,h1,eri,2,(1,1),(strings,strings),
        tol=1e-10,tol_residual=1e-8,max_cycle=500,max_space=48,verbose=0)
    h2=fci.direct_spin1.absorb_h1e(h1,eri,2,(1,1),.5)
    hc=selected_ci.contract_2e(h2,ci,2,(1,1));energy=float(np.vdot(ci,hc).real)
    expected=fci.direct_spin1.kernel(h1,eri,2,(1,1),verbose=0)[0]
    assert solver.converged
    assert energy==pytest.approx(expected,abs=1e-9)
    assert np.linalg.norm(hc-energy*ci)<1e-7
    assert abs(solver.spin_square(ci,2,(1,1))[0])<1e-10
