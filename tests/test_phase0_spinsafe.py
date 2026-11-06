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


def test_growth_schedule_and_skipping_oversized_pattern():
    from chemistry.spinsafe.expansion import schedule, grow
    from types import SimpleNamespace
    assert schedule(1, 10, 1.5) == [2, 3, 4, 6, 9, 10]
    for factor in (0, 1, -2, float("inf"), float("nan")):
        with pytest.raises(ValueError):
            schedule(1, 10, factor)
    fs = SimpleNamespace(patterns=lambda: (np.array([0, 1, 1, 1, 1, 1, 1, 2, 2]),
                                          np.array([1, 6, 2]), None))
    mask = np.array([True] + [False] * 8)
    new, rec = grow(fs, mask, np.array([0] + [10] * 6 + [5] * 2), 3)
    assert new.sum() == 3 and new[-2:].all()


def test_sparse_pairs_match_all_pyscf_matrix_elements(system):
    from chemistry.spinsafe.sparse import SparseHamiltonian, complete
    rng = np.random.default_rng(29)
    mask, _ = completion.complete_mask(rng.random((20, 20)) < 0.12, system["A"], system["B"])
    i, j = np.nonzero(mask)
    pairs = np.column_stack((system["A"][i], system["B"][j]))
    assert np.array_equal(complete(pairs[:, 0], pairs[:, 1], 6, (3, 3)), pairs)
    sparse = SparseHamiltonian(system["h1"], system["eri"], 6, (3, 3), pairs)
    ref = MaskedHamiltonian(system["h1"], system["eri"], 6, (3, 3), mask)
    for x in np.eye(len(pairs)):
        assert np.allclose(sparse.h(x), ref.h(x), atol=1e-11)
        assert np.allclose(sparse.ss(x), ref.ss(x), atol=1e-11)


def test_sparse_36_orbital_high_bits_match_small_system():
    from chemistry.spinsafe.sparse import SparseHamiltonian, complete
    h2 = np.array([[-1.1, 0.3], [0.3, -0.7]])
    g2 = np.zeros((2,) * 4)
    g2[0, 0, 0, 0], g2[1, 1, 1, 1] = 0.5, 0.4
    h, g = np.zeros((36, 36)), np.zeros((36,) * 4)
    h[np.ix_([0, 35], [0, 35])] = h2
    g[np.ix_([0, 35], [0, 35], [0, 35], [0, 35])] = g2
    pairs = complete(np.array([1, 1 << 35, 1]), np.array([1, 1 << 35, 1 << 35]), 36, (1, 1))
    sparse = SparseHamiltonian(h, g, 36, (1, 1), pairs)
    ref = MaskedHamiltonian(h2, g2, 2, (1, 1), np.ones((2, 2), bool))
    for x in np.eye(4):
        assert np.allclose(sparse.h(x), ref.h(x), atol=1e-12)
        assert np.allclose(sparse.ss(x), ref.ss(x), atol=1e-12)
    with pytest.raises(ValueError):
        completion.full_strings(36, (27, 27))
    with pytest.raises(MemoryError):
        completion.full_strings(28, (7, 7))


def test_sparse_teacher_roundtrip_and_no_grid(system, tmp_path, monkeypatch):
    from chemistry.teacher.package import embed_full
    idx = np.array([0, 3, 24, 399])
    path = tmp_path / "sparse.npz"
    np.savez(path, idx=idx, x=np.array([1.0, -2.0, 3.0, 4.0]), U=np.eye(6), norb=6,
             nelec=np.array([3, 3]), fcidump_sha256=system["sha"])
    man = tmp_path / "sparse.json"
    write_manifest(man, name="sparse", lane="deployable", source_format="masked_npz", source=str(path),
                   fcidump=system["fcidump"], fcidump_sha256=system["sha"], norb=6, nelec=(3, 3))
    teacher = load_teacher(man)
    assert np.allclose(embed_full(teacher).ravel()[idx], np.array([1, -2, 3, 4]) / np.sqrt(30))
    assert teacher.coefficient(teacher.alpha[1], teacher.beta[1]) < 0
    monkeypatch.setattr(cistring, "make_strings", lambda *a, **k: pytest.fail("full-grid enumeration"))
    teacher = load_teacher(man)
    a, b = teacher.sample(5000, 3)
    assert set(zip(a, b)) == set(zip(teacher.alpha, teacher.beta))
    assert abs(np.mean((a == teacher.alpha[-1]) & (b == teacher.beta[-1])) - 16 / 30) < 0.03


def test_validation_failure_exits_nonzero(system, tmp_path):
    import subprocess
    import sys
    src = tmp_path / "vector.npz"
    np.savez(src, S=system["A"], c=system["ci"], U=np.eye(6), fcidump_sha256=system["sha"])
    man = tmp_path / "bad.json"
    write_manifest(man, name="bad", lane="oracle", source_format="psci_npz", source=str(src),
                   fcidump=system["fcidump"], fcidump_sha256=system["sha"], norb=6, nelec=(3, 3),
                   recorded=dict(energy_eh=system["e_fci"] + 1, s2=0))
    result = subprocess.run([sys.executable, "scripts/phase0/validate_teacher.py", str(man), "--out", str(tmp_path)])
    assert result.returncode != 0
    assert json.load(open(tmp_path / "bad.validation.json"))["passed"] is False
    sparse = tmp_path / "bad_sparse.npz"
    np.savez(sparse, idx=np.arange(400), x=system["ci"].ravel(), energy_eh=system["e_fci"] + 1,
             U=np.eye(6), norb=6, nelec=[3, 3], fcidump_sha256=system["sha"])
    result = subprocess.run([sys.executable, "scripts/phase0/replay_masked_vector.py", str(man), str(sparse),
                             "--out", str(tmp_path)])
    assert result.returncode != 0
    assert json.load(open(tmp_path / "bad_sparse.replay.json"))["stage1_pass"] is False


def test_hamiltonian_only_arm_a_and_basis_rejection(system, tmp_path):
    import subprocess
    import sys
    from chemistry.teacher.basis import basis_identity
    man = tmp_path / "metadata.json"
    man.write_text(json.dumps(dict(fcidump=system["fcidump"], fcidump_sha256=system["sha"],
                                  norb=6, nelec=[3, 3], source="/nonexistent/oracle.npy")))
    result = subprocess.run([sys.executable, "scripts/phase0/arm_a_expansion.py", str(man), "--basis", "canonical",
                             "--core", "hf", "--targets", "400", "--out", str(tmp_path), "--penalty", "0.5"])
    assert result.returncode == 0
    assert json.load(open(tmp_path / "arm_a_canonical_hf.json"))["lane"] == "deployable"
    u = np.eye(6)[:, ::-1]
    bid = basis_identity(system["sha"], u, 6, (3, 3))
    core = tmp_path / "wrong_core.npz"
    np.savez(core, alpha=np.array([7]), beta=np.array([7]), fcidump_sha256=system["sha"],
             basis_identity_json=json.dumps(bid))
    result = subprocess.run([sys.executable, "scripts/phase0/arm_a_expansion.py", str(man), "--basis", "canonical",
                             "--core", "file:" + str(core), "--targets", "400", "--out", str(tmp_path)])
    assert result.returncode != 0


def test_block2_seed_controls_initial_state(tmp_path):
    block2 = pytest.importorskip("block2")
    from pyblock2.driver.core import DMRGDriver, SymmetryTypes
    coefficients = []
    for repeat in range(2):
        block2.Random.rand_seed(713)
        driver = DMRGDriver(scratch=str(tmp_path / str(repeat)), symm_type=SymmetryTypes.SU2,
                            n_threads=1, stack_mem=100_000_000)
        driver.initialize_system(n_sites=4, n_elec=4, spin=0)
        ket = driver.get_random_mps(tag="K", bond_dim=10, nroots=1)
        confs, coeff = driver.get_csf_coefficients(ket, cutoff=0, iprint=0)
        coefficients.append((np.asarray(confs), np.asarray(coeff)))
        driver.finalize()
    assert np.array_equal(coefficients[0][0], coefficients[1][0])
    assert np.allclose(coefficients[0][1], coefficients[1][1], atol=1e-14)


def test_fragment_product_spin_charge_and_matrix_parity(system):
    from chemistry.spinsafe.fragments import reconstruct
    from chemistry.spinsafe.sparse import SparseHamiltonian, complete
    # Noncontiguous fragments, odd local electron counts and charge fluctuations.
    a, b = np.array([7, 11, 13]), np.array([56, 52, 50])
    pairs, info = reconstruct(a, b, 6, (3, 3), [[0, 2, 4], [1, 3, 5]], 400)
    assert set(zip(a, b)).issubset(set(map(tuple, pairs)))
    assert np.array_equal(complete(pairs[:, 0], pairs[:, 1], 6, (3, 3)), pairs)
    mask = completion.mask_from_determinants(pairs[:, 0], pairs[:, 1], system["A"], system["B"])
    ref = MaskedHamiltonian(system["h1"], system["eri"], 6, (3, 3), mask)
    sparse = SparseHamiltonian(system["h1"], system["eri"], 6, (3, 3), pairs)
    for x in np.eye(len(pairs)):
        assert np.allclose(sparse.h(x), ref.h(x), atol=1e-11)
    refused, gate = reconstruct(a, b, 6, (3, 3), [[0, 2, 4], [1, 3, 5]], 1)
    assert refused is None and gate["sector_dimension"] == len(pairs)
    assert gate["status"] == "capacity_gate"


def test_ordinary_dmrg_retained_replay(system, tmp_path):
    pytest.importorskip("pyblock2")
    import subprocess
    import sys
    command = [sys.executable, "scripts/phase0/dmrg_reference.py", system["fcidump"],
               "--bond-dim", "20", "--threads", "2", "--out", str(tmp_path)]
    subprocess.run(command, check=True)
    subprocess.run(command + ["--replay"], check=True)
    result = json.load(open(tmp_path / "replay.json"))
    assert result["passed"] and abs(result["energy_eh"] - system["e_fci"]) < 1e-8


def test_lowshot_shared_samples_and_reconstruction_workers(system, tmp_path):
    from scripts.phase0.prepare_lowshot import prepare
    import subprocess
    import sys
    source = tmp_path / "source.npz"
    np.savez(source, idx=np.arange(400), x=system["ci"].ravel(), U=np.eye(6), norb=6, nelec=[3, 3],
             fcidump_sha256=system["sha"], energy_eh=system["e_fci"])
    record = tmp_path / "source.json"
    # Synthetic provenance tests orchestration; this fixture is not a production claim.
    record.write_text(json.dumps(dict(lane="deployable", steps=[dict(gate=dict(passed=True),
        energy_eh=system["e_fci"], s2=0)], final_vector=dict(path=str(source), sha256=sha256_file(source)))))
    metadata = tmp_path / "hamiltonian.json"
    metadata.write_text(json.dumps(dict(fcidump=system["fcidump"], fcidump_sha256=system["sha"], norb=6, nelec=[3, 3])))
    census = prepare(record, metadata, tmp_path / "prep", shots=(10, 30), seeds=(0,), cap=400)
    short, long = [np.load(row["sample"]) for row in census["cases"]]
    assert np.array_equal(short["alpha"], long["alpha"][:10])
    energies = {}
    for method in ("sampled", "fragment", "expand"):
        out = tmp_path / method
        subprocess.run([sys.executable, "scripts/phase0/reconstruction_case.py", "--teacher", census["teacher"],
                        "--sample", census["cases"][-1]["sample"], "--method", method,
                        "--fragments", json.dumps(census["partitions"]["halves"]),
                        "--max-determinants", "400", "--out", str(out)], check=True)
        result = json.load(open(out / "result.json"))
        assert result["gate"]["passed"]
        assert result["sample_sha256"] == census["cases"][-1]["sample_sha256"]
        energies[method] = result["solution"]["energy_eh"]
    assert energies["fragment"] <= energies["sampled"] + 1e-8
    assert abs(energies["expand"] - system["e_fci"]) < 1e-8
    campaign = tmp_path / "controller"
    command = [sys.executable, "scripts/phase0/run_lowshot_campaign.py", "--source-record", str(record),
               "--hamiltonian-metadata", str(metadata), "--out", str(campaign), "--census-only"]
    subprocess.run(command, check=True)
    status = json.load(open(campaign / "status.json"))
    assert status["status"] == "census_complete" and status["jobs"][0]["exit_code"] == 0
    subprocess.run(command, check=True)  # successful work is reused, samples are never redrawn
    assert len(json.load(open(campaign / "status.json"))["jobs"]) == 1
