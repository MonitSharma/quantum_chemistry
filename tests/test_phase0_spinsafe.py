"""Phase 0 fixtures: teacher packages, configuration completion, masked physical solver.

All on a six-orbital H6 ring (3 alpha, 3 beta; 400 determinants), small enough to build the
projected Hamiltonian densely and compare with the Davidson solver.
"""
import json

import numpy as np
import pytest

pyscf = pytest.importorskip("pyscf")
from pyscf import ao2mo, fci, gto, scf  # noqa: E402
from pyscf.fci import cistring, spin_op  # noqa: E402
from pyscf.tools import fcidump  # noqa: E402

from chemistry.spinsafe import completion  # noqa: E402
from chemistry.spinsafe.solver import MaskedHamiltonian, davidson, solve  # noqa: E402
from chemistry.spinsafe.workflow import Context, describe  # noqa: E402
from chemistry.teacher.hamiltonian import teacher_hamiltonian  # noqa: E402
from chemistry.teacher.package import load_teacher, sha256_file, write_manifest  # noqa: E402

NORB, NELEC = 6, (3, 3)


@pytest.fixture(scope="module")
def system(tmp_path_factory):
    d = tmp_path_factory.mktemp("h6")
    r = 1.6
    atoms = "; ".join(f"H {r * np.cos(2 * np.pi * k / 6):.6f} {r * np.sin(2 * np.pi * k / 6):.6f} 0" for k in range(6))
    mol = gto.M(atom=atoms, basis="sto-3g", verbose=0)
    mf = scf.RHF(mol).run()
    path = str(d / "h6.fcidump")
    fcidump.from_scf(mf, path)
    D = fcidump.read(path, verbose=0)
    h1, eri, ecore = D["H1"], ao2mo.restore(1, D["H2"], NORB), D["ECORE"]
    e_fci, ci = fci.direct_spin1.kernel(h1, eri, NORB, NELEC, ecore=ecore, tol=1e-12)
    A, B = completion.full_strings(NORB, NELEC)
    return dict(dir=d, fcidump=path, sha=sha256_file(path), h1=h1, eri=eri, ecore=ecore, e_fci=e_fci, ci=ci, A=A, B=B)


def dense_projected(h1, eri, mask, ecore=0.0, penalty=0.0):
    op = MaskedHamiltonian(h1, eri, NORB, NELEC, mask, ecore)
    I = np.eye(op.dim)
    H = np.column_stack([op.h(I[:, k]) for k in range(op.dim)])
    S = np.column_stack([op.ss(I[:, k]) for k in range(op.dim)])
    return op, H, S


def test_strings_sorted_and_full_space(system):
    assert np.all(np.diff(system["A"]) > 0)
    full = np.ones((20, 20), bool)
    op = MaskedHamiltonian(system["h1"], system["eri"], NORB, NELEC, full, system["ecore"])
    x, info = davidson(op, tol=1e-10)
    d = op.diagnostics(x)
    assert abs(d["energy_eh"] - system["e_fci"]) < 1e-9
    assert d["physical_residual_eh"] < 1e-9


def test_completion_closed_and_superset(system):
    rng = np.random.default_rng(1)
    m = rng.random((20, 20)) < 0.08
    cm, stats = completion.complete_mask(m, system["A"], system["B"])
    assert np.all(cm[m])
    assert completion.is_spin_closed(cm, system["A"], system["B"])
    d, o = completion.patterns_of_mask(m, system["A"], system["B"])
    assert completion.completed_size(o) == int(cm.sum())
    assert stats["n_patterns"] == len(d)


def test_completed_space_is_s2_invariant(system):
    rng = np.random.default_rng(2)
    m = rng.random((20, 20)) < 0.1
    cm, _ = completion.complete_mask(m, system["A"], system["B"])
    for mask, closed in ((cm, True), (m, completion.is_spin_closed(m, system["A"], system["B"]))):
        x = np.zeros(400)
        x[np.flatnonzero(mask.ravel())] = rng.normal(size=int(mask.sum()))
        y = spin_op.contract_ss(x.reshape(20, 20), NORB, NELEC).ravel()
        leak = np.linalg.norm(y[~mask.ravel()])
        assert (leak < 1e-12) == closed


def test_masked_davidson_matches_dense_singlet(system):
    ci = system["ci"]
    flat = np.argsort(-np.abs(ci).ravel())[:40]
    m = np.zeros(400, bool)
    m[flat] = True
    cm, _ = completion.complete_mask(m.reshape(20, 20), system["A"], system["B"])
    op, H, S = dense_projected(system["h1"], system["eri"], cm, system["ecore"])
    assert np.allclose(H @ S, S @ H, atol=1e-10)  # S^2-invariant space
    ws, vs = np.linalg.eigh((S + S.T) / 2)
    Q = vs[:, np.abs(ws) < 1e-8]  # singlet subspace of the completed space
    e_singlet = np.linalg.eigvalsh(Q.T @ H @ Q)[0] + system["ecore"]
    x, _, rec = solve(system["h1"], system["eri"], NORB, NELEC, cm, system["ecore"], spin_closed=True, penalty=0.5,
                      tol=1e-10)
    assert abs(rec["energy_eh"] - e_singlet) < 1e-9
    assert rec["physical_residual_eh"] < 1e-8 and abs(rec["s2"]) < 1e-9
    assert rec["energy_eh"] >= system["e_fci"] - 1e-10


def test_penalty_refused_on_open_mask(system):
    m = np.zeros((20, 20), bool)
    m[0, :5] = True
    if not completion.is_spin_closed(m, system["A"], system["B"]):
        with pytest.raises(ValueError):
            solve(system["h1"], system["eri"], NORB, NELEC, m, spin_closed=False, penalty=0.1)


def test_teacher_roundtrip_psci_format(system):
    ci = system["ci"]
    marg = (ci ** 2).sum(1)
    keep = np.sort(np.argsort(-marg)[:12])
    S = system["A"][keep]
    c = ci[np.ix_(keep, keep)]
    U = np.eye(NORB)
    src = str(system["dir"] / "natural_12.npz")
    np.savez(src, U=U, S=S, c=c, energy_eh=0.0, fcidump_sha256=system["sha"])
    full = np.zeros((20, 20))
    full[np.ix_(keep, keep)] = c / np.linalg.norm(c)
    e = fci.direct_spin1.energy(system["h1"], system["eri"], full, NORB, NELEC) + system["ecore"]
    s2 = spin_op.spin_square0(full, NORB, NELEC)[0]
    man = str(system["dir"] / "t.json")
    write_manifest(man, name="t", lane="oracle", source_format="psci_npz", source=src, fcidump=system["fcidump"],
                   fcidump_sha256=system["sha"], norb=NORB, nelec=NELEC, recorded=dict(energy_eh=e, s2=s2))
    T = load_teacher(man)
    h, g, ecore, _ = teacher_hamiltonian(T)
    ctx = Context(T, h, g, ecore)
    assert np.allclose(ctx.full, full)
    assert abs(ctx.weight(ctx.mask_support()) - 1) < 1e-12
    _, cm, rec = describe(ctx, "support")
    assert rec["completed_dimension"] >= rec["selected_dimension"] == 144
    m = ctx.mask("shots:500:3")
    assert m.sum() <= 144 and np.all(ctx.mask_support()[m])  # shots stay in the teacher support
    assert json.load(open(man))["encoding"]["qubit_order"].startswith("alpha p -> qubit p")


def test_detlist_operator_matches_pyscf(system):
    """Every matrix element of the CSR H and S^2 equals the PySCF full-grid operator, on random,
    completed and full masks (singles, same-spin and opposite-spin doubles, spin flips)."""
    from chemistry.spinsafe.solver import DetListHamiltonian, make_operator
    rng = np.random.default_rng(5)
    m = rng.random((20, 20)) < 0.15
    cm, _ = completion.complete_mask(m, system["A"], system["B"])
    for mask in (m, cm, np.ones((20, 20), bool)):
        full = MaskedHamiltonian(system["h1"], system["eri"], NORB, NELEC, mask, system["ecore"])
        det = DetListHamiltonian(system["h1"], system["eri"], NORB, NELEC, mask, system["ecore"])
        assert np.array_equal(full.idx, det.idx)
        I = np.eye(full.dim)
        Hf = np.column_stack([full.h(I[:, k]) for k in range(full.dim)])
        Hd = np.column_stack([det.h(I[:, k]) for k in range(full.dim)])
        Sf = np.column_stack([full.ss(I[:, k]) for k in range(full.dim)])
        Sd = np.column_stack([det.ss(I[:, k]) for k in range(full.dim)])
        assert np.abs(Hf - Hd).max() < 1e-11
        assert np.abs(Sf - Sd).max() < 1e-11
        assert np.allclose(full.hdiag, det.hdiag, atol=1e-11)
    assert make_operator(system["h1"], system["eri"], NORB, NELEC, cm).backend == "detlist"
    assert make_operator(system["h1"], system["eri"], NORB, NELEC, cm, max_bytes=10).backend == "full"
    _, _, rec = solve(system["h1"], system["eri"], NORB, NELEC, cm, system["ecore"], spin_closed=True, penalty=0.5,
                      tol=1e-10, backend="detlist")
    _, _, rec2 = solve(system["h1"], system["eri"], NORB, NELEC, cm, system["ecore"], spin_closed=True, penalty=0.5,
                       tol=1e-10, backend="full")
    assert abs(rec["energy_eh"] - rec2["energy_eh"]) < 1e-10 and rec["backend"] == "detlist"


def test_arm_a_expansion_reaches_fci_and_stays_spin_safe(system):
    from chemistry.spinsafe.expansion import FullSpace, expand
    fs = FullSpace(system["h1"], system["eri"], NORB, NELEC, system["ecore"])
    core = fs.hf_mask()
    assert core.sum() == 1
    steps, mask, x_last = expand(fs, core, [60, 400], growth=2.0, penalty=0.5, tol=1e-10)
    assert abs(np.linalg.norm(x_last) - 1) < 1e-10 and np.all(x_last[~mask.ravel()] == 0)
    sizes = [r["dimension"] for r in steps]
    assert all(b >= a for a, b in zip(sizes, sizes[1:]))
    for r in steps:
        assert abs(r["s2"]) < 1e-8 and r["physical_residual_eh"] < 1e-8
        assert r["pt2_en_eh"] <= 1e-12
    finals = [r for r in steps if "final_for_target" in r]
    assert finals[0]["dimension"] <= 60
    assert abs(finals[-1]["energy_eh"] - system["e_fci"]) < 1e-9 and abs(finals[-1]["pt2_en_eh"]) < 1e-12
    assert completion.is_spin_closed(mask, fs.A, fs.B)


def test_dmrg_core_patterns(system, tmp_path):
    """Exact-M DMRG on the fixture: energy equals FCI and the kept patterns are valid, complete-able cores."""
    pytest.importorskip("pyblock2")
    import subprocess
    import sys
    out = tmp_path / "dmrg"
    subprocess.run([sys.executable, "scripts/phase0/dmrg_core.py", system["fcidump"], "--bond-dims", "20",
                    "--core-dim", "400", "--cutoff", "1e-6", "--sweeps", "8", "--threads", "2", "--out", str(out)],
                   check=True)
    rec = json.load(open(out / "dmrg_core_M20.json"))
    assert abs(rec["dmrg_energy_eh"] - system["e_fci"]) < 1e-6
    Z = np.load(out / "dmrg_core_M20.npz")
    m = completion.mask_from_determinants(Z["alpha"], Z["beta"], system["A"], system["B"])
    cm, _ = completion.complete_mask(m, system["A"], system["B"])
    assert int(cm.sum()) == rec["completed_dimension"] <= 400
    # every FCI determinant with weight above the cutoff lies in a kept pattern
    big = np.abs(system["ci"]) > 1e-3
    assert np.all(cm[big])


def test_dmrg_natural_orbitals_match_fci(system, tmp_path):
    pytest.importorskip("pyblock2")
    import subprocess
    import sys
    out = tmp_path / "no"
    subprocess.run([sys.executable, "scripts/phase0/dmrg_natural_orbitals.py", system["fcidump"], "--bond-dims", "20",
                    "--threads", "2", "--out", str(out)], check=True)
    rec = json.load(open(out / "dmrg_no_M20.json"))
    assert abs(rec["dmrg_energy_eh"] - system["e_fci"]) < 1e-6 and abs(rec["pdm_trace"] - 6) < 1e-8
    rdm = fci.direct_spin1.make_rdm1(system["ci"], NORB, NELEC)
    assert np.allclose(np.sort(rec["occupations"])[::-1], np.sort(np.linalg.eigvalsh(rdm))[::-1], atol=1e-5)
    D = fcidump.read(str(out / "dmrg_no_M20.fcidump"), verbose=0)
    e, _ = fci.direct_spin1.kernel(D["H1"], ao2mo.restore(1, D["H2"], NORB), NORB, NELEC, ecore=D["ECORE"], tol=1e-12)
    assert abs(e - system["e_fci"]) < 1e-9
